from collections import defaultdict
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_owned_project
from app.db import get_db
from app.models.crawl import CrawlJob
from app.models.gap import GapResult, Recommendation
from app.models.project import Project, Site
from app.schemas.gap import (
    GapAnalysisSummaryResponse,
    GapAnalyzeRequest,
    GapResultResponse,
    RecommendationResponse,
)
from app.security.csrf import verify_csrf
from app.services.gap_analysis import COVERAGE_DISCLAIMER, run_gap_analysis

router = APIRouter(prefix="/api/v1/projects/{project_id}/gaps", tags=["gaps"])


async def _verify_project_crawl(
    crawl_id, project_id, db: AsyncSession
) -> CrawlJob:
    job = (
        await db.execute(
            select(CrawlJob)
            .join(Site, CrawlJob.site_id == Site.id)
            .where(CrawlJob.id == crawl_id, Site.project_id == project_id)
        )
    ).scalar_one_or_none()
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crawl job not found in this project",
        )
    return job


@router.post(
    "/analyze",
    response_model=GapAnalysisSummaryResponse,
    dependencies=[Depends(verify_csrf)],
)
async def analyze_gaps(
    payload: GapAnalyzeRequest,
    project: Project = Depends(get_owned_project),
    db: AsyncSession = Depends(get_db),
) -> GapAnalysisSummaryResponse:
    await _verify_project_crawl(payload.target_crawl_id, project.id, db)
    await _verify_project_crawl(payload.competitor_crawl_id, project.id, db)

    gaps, recs = await run_gap_analysis(
        project.id,
        payload.target_crawl_id,
        payload.competitor_crawl_id,
        db,
        gap_threshold=payload.gap_threshold,
        extra_brand_terms=payload.brand_terms,
    )
    grouped: dict[str, list[GapResultResponse]] = defaultdict(list)
    for g in gaps:
        grouped[g.intent].append(GapResultResponse.model_validate(g))

    return GapAnalysisSummaryResponse(
        disclaimer=COVERAGE_DISCLAIMER,
        gap_threshold=payload.gap_threshold,
        gaps_by_intent=dict(grouped),
        recommendations=[RecommendationResponse.model_validate(r) for r in recs],
    )


@router.get("", response_model=GapAnalysisSummaryResponse)
async def get_gaps(
    project: Project = Depends(get_owned_project),
    db: AsyncSession = Depends(get_db),
) -> GapAnalysisSummaryResponse:
    gaps = (
        await db.execute(
            select(GapResult).where(GapResult.project_id == project.id)
        )
    ).scalars().all()
    recs = (
        await db.execute(
            select(Recommendation)
            .where(Recommendation.project_id == project.id)
            .order_by(Recommendation.priority_score.desc())
        )
    ).scalars().all()

    grouped: dict[str, list[GapResultResponse]] = defaultdict(list)
    for g in gaps:
        grouped[g.intent].append(GapResultResponse.model_validate(g))

    return GapAnalysisSummaryResponse(
        disclaimer=COVERAGE_DISCLAIMER,
        gap_threshold=0.15,
        gaps_by_intent=dict(grouped),
        recommendations=[RecommendationResponse.model_validate(r) for r in recs],
    )
