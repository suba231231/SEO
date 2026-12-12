from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_owned_brief, get_owned_crawl_job, get_owned_project
from app.db import get_db
from app.llm.client import LLMClient
from app.models.content import Brief, InternalLinkSuggestion, QualityScore
from app.models.crawl import CrawlJob, Page
from app.models.gap import Recommendation
from app.models.project import Project, Site
from app.schemas.content import (
    BriefCreateRequest,
    BriefResponse,
    DraftRequest,
    InternalLinkSuggestionResponse,
    QualityScoreResponse,
)
from app.security.csrf import verify_csrf
from app.services.briefs import generate_internal_link_suggestions, generate_seo_brief
from app.services.content_gates import (
    compute_content_quality_score,
    generate_and_gate_draft,
)

router = APIRouter(prefix="/api/v1", tags=["briefs-and-linking"])


@router.post(
    "/projects/{project_id}/briefs",
    response_model=BriefResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def create_brief(
    payload: BriefCreateRequest,
    project: Project = Depends(get_owned_project),
    db: AsyncSession = Depends(get_db),
) -> BriefResponse:
    rec = None
    if payload.recommendation_id is not None:
        rec = (
            await db.execute(
                select(Recommendation).where(
                    Recommendation.id == payload.recommendation_id,
                    Recommendation.project_id == project.id,
                )
            )
        ).scalar_one_or_none()
        if rec is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Recommendation not found",
            )

    primary_kw = payload.primary_keyword or (
        rec.keywords[0] if rec and rec.keywords else None
    )
    if not primary_kw:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="primary_keyword or recommendation_id is required",
        )

    intent = rec.intent if rec else payload.intent
    brief_schema = await generate_seo_brief(
        project,
        primary_keyword=primary_kw,
        secondary_keywords=payload.secondary_keywords,
        intent=intent,
        goal=payload.goal,
        audience=payload.audience,
        recommendation=rec,
        llm_client=LLMClient(),
    )
    brief = Brief(
        project_id=project.id,
        recommendation_id=rec.id if rec else None,
        brief_json=brief_schema.model_dump(),
    )
    db.add(brief)
    await db.commit()
    await db.refresh(brief)
    return BriefResponse.model_validate(brief)


@router.get("/projects/{project_id}/briefs", response_model=list[BriefResponse])
async def list_briefs(
    project: Project = Depends(get_owned_project),
    db: AsyncSession = Depends(get_db),
) -> list[BriefResponse]:
    rows = (
        await db.execute(
            select(Brief)
            .where(Brief.project_id == project.id)
            .order_by(Brief.created_at.desc())
        )
    ).scalars().all()
    return [BriefResponse.model_validate(r) for r in rows]


@router.post(
    "/briefs/{brief_id}/draft",
    response_model=BriefResponse,
    dependencies=[Depends(verify_csrf)],
)
async def generate_or_evaluate_draft(
    payload: DraftRequest = DraftRequest(),
    brief: Brief = Depends(get_owned_brief),
    db: AsyncSession = Depends(get_db),
) -> BriefResponse:
    sites = (
        await db.execute(select(Site).where(Site.project_id == brief.project_id))
    ).scalars().all()
    target_site_ids = [s.id for s in sites if s.site_role == "target"]
    comp_site_ids = [s.id for s in sites if s.site_role == "competitor"]

    existing_texts = (
        (
            await db.execute(
                select(Page.main_text).where(
                    Page.site_id.in_(target_site_ids), Page.status_code == 200
                )
            )
        )
        .scalars()
        .all()
        if target_site_ids
        else []
    )
    comp_texts = (
        (
            await db.execute(
                select(Page.main_text).where(
                    Page.site_id.in_(comp_site_ids), Page.status_code == 200
                )
            )
        )
        .scalars()
        .all()
        if comp_site_ids
        else []
    )

    provided = (
        [s.model_dump() for s in payload.sections]
        if payload.sections is not None
        else None
    )
    result = await generate_and_gate_draft(
        brief.brief_json,
        list(existing_texts),
        list(comp_texts),
        LLMClient(),
        provided_sections=provided,
        auto_regenerate=payload.auto_regenerate,
    )

    brief.draft_sections = result["sections"]
    brief.draft_text = result["draft_text"]
    brief.gate_results = result["gate_results"]
    brief.regeneration_attempts = result["regeneration_attempts"]
    brief.needs_human_review = result["needs_human_review"]
    await db.commit()
    await db.refresh(brief)
    return BriefResponse.model_validate(brief)


@router.post(
    "/briefs/{brief_id}/score",
    response_model=QualityScoreResponse,
    dependencies=[Depends(verify_csrf)],
)
async def score_brief_draft(
    brief: Brief = Depends(get_owned_brief),
    db: AsyncSession = Depends(get_db),
) -> QualityScoreResponse:
    if not brief.draft_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Generate or submit a draft before scoring",
        )
    scored = compute_content_quality_score(brief.draft_text, brief.brief_json)
    qs = QualityScore(brief_id=brief.id, **scored)
    db.add(qs)
    await db.commit()
    await db.refresh(qs)
    return QualityScoreResponse.model_validate(qs)


@router.post(
    "/crawls/{crawl_id}/internal-links",
    response_model=list[InternalLinkSuggestionResponse],
    dependencies=[Depends(verify_csrf)],
)
async def create_internal_links(
    job: CrawlJob = Depends(get_owned_crawl_job),
    db: AsyncSession = Depends(get_db),
) -> list[InternalLinkSuggestionResponse]:
    rows = await generate_internal_link_suggestions(job.id, db)
    return [InternalLinkSuggestionResponse.model_validate(r) for r in rows]


@router.get(
    "/crawls/{crawl_id}/internal-links",
    response_model=list[InternalLinkSuggestionResponse],
)
async def list_internal_links(
    job: CrawlJob = Depends(get_owned_crawl_job),
    db: AsyncSession = Depends(get_db),
) -> list[InternalLinkSuggestionResponse]:
    rows = (
        await db.execute(
            select(InternalLinkSuggestion)
            .where(InternalLinkSuggestion.crawl_job_id == job.id)
            .order_by(InternalLinkSuggestion.relevance_score.desc())
        )
    ).scalars().all()
    return [InternalLinkSuggestionResponse.model_validate(r) for r in rows]
