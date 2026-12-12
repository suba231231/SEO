from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_owned_project
from app.db import get_db
from app.llm.client import LLMClient
from app.models.crawl import CrawlJob, Page
from app.models.keyword import Cluster, Keyword
from app.models.project import Project, Site
from app.schemas.keyword import (
    ClusterResponse,
    KeywordClusterRequest,
    KeywordExtractRequest,
    KeywordResponse,
)
from app.security.csrf import verify_csrf
from app.services.embeddings import embed_texts
from app.services.keywords import (
    classify_intent,
    cluster_keywords,
    extract_keywords_from_pages,
    parse_keyword_csv,
)

router = APIRouter(prefix="/api/v1/projects/{project_id}", tags=["keywords"])


def _to_kw_response(kw: Keyword) -> KeywordResponse:
    return KeywordResponse(
        id=kw.id,
        project_id=kw.project_id,
        cluster_id=kw.cluster_id,
        phrase=kw.phrase,
        source=kw.source,
        intent=kw.intent,
        intent_confidence=kw.intent_confidence,
        intent_reason=kw.intent_reason,
        needs_review=kw.needs_review,
        impressions=kw.impressions,
        clicks=kw.clicks,
        impressions_display=str(kw.impressions) if kw.impressions is not None else "not available",
    )


@router.post(
    "/keywords/extract",
    response_model=list[KeywordResponse],
    dependencies=[Depends(verify_csrf)],
)
async def extract_keywords(
    payload: KeywordExtractRequest,
    project: Project = Depends(get_owned_project),
    db: AsyncSession = Depends(get_db),
) -> list[KeywordResponse]:
    pages: list[Page] = []
    if payload.crawl_job_id is not None:
        pages = (
            await db.execute(
                select(Page).where(Page.crawl_job_id == payload.crawl_job_id)
            )
        ).scalars().all()
    else:
        site_ids = [s.id for s in project.sites if s.site_role == "target"]
        if site_ids:
            latest_job = (
                await db.execute(
                    select(CrawlJob)
                    .where(CrawlJob.site_id.in_(site_ids))
                    .order_by(CrawlJob.created_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if latest_job:
                pages = (
                    await db.execute(
                        select(Page).where(Page.crawl_job_id == latest_job.id)
                    )
                ).scalars().all()

    candidates = extract_keywords_from_pages(pages, payload.seed_keywords)
    existing_phrases = {
        row[0]
        for row in (
            await db.execute(
                select(Keyword.phrase).where(Keyword.project_id == project.id)
            )
        ).all()
    }

    llm = LLMClient()
    created: list[Keyword] = []
    new_phrases = [p for p, _ in candidates if p not in existing_phrases]
    embeddings = embed_texts(new_phrases) if new_phrases else []
    emb_map = dict(zip(new_phrases, embeddings))

    for phrase, source in candidates:
        if phrase in existing_phrases:
            continue
        intent, conf, reason, needs_review = await classify_intent(phrase, llm)
        kw = Keyword(
            project_id=project.id,
            phrase=phrase,
            source=source,
            intent=intent,
            intent_confidence=conf,
            intent_reason=reason,
            needs_review=needs_review,
            embedding=emb_map.get(phrase),
        )
        db.add(kw)
        created.append(kw)
        existing_phrases.add(phrase)

    await db.commit()
    for kw in created:
        await db.refresh(kw)
    return [_to_kw_response(kw) for kw in created]


@router.post(
    "/keywords/import-csv",
    response_model=list[KeywordResponse],
    dependencies=[Depends(verify_csrf)],
)
async def import_keywords_csv(
    file: UploadFile = File(...),
    project: Project = Depends(get_owned_project),
    db: AsyncSession = Depends(get_db),
) -> list[KeywordResponse]:
    raw = await file.read()
    if len(raw) > 2 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file exceeds 2 MB limit",
        )
    parsed_rows = parse_keyword_csv(raw)
    if not parsed_rows:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No valid keyword rows found in CSV",
        )

    existing_map = {
        kw.phrase: kw
        for kw in (
            await db.execute(select(Keyword).where(Keyword.project_id == project.id))
        )
        .scalars()
        .all()
    }

    llm = LLMClient()
    to_embed = [r["phrase"] for r in parsed_rows if r["phrase"] not in existing_map]
    emb_map = dict(zip(to_embed, embed_texts(to_embed))) if to_embed else {}

    out: list[Keyword] = []
    for row in parsed_rows:
        phrase = row["phrase"]
        if phrase in existing_map:
            kw = existing_map[phrase]
            if row["impressions"] is not None:
                kw.impressions = row["impressions"]
            if row["clicks"] is not None:
                kw.clicks = row["clicks"]
            out.append(kw)
        else:
            intent, conf, reason, needs_review = await classify_intent(phrase, llm)
            kw = Keyword(
                project_id=project.id,
                phrase=phrase,
                source="csv",
                intent=intent,
                intent_confidence=conf,
                intent_reason=reason,
                needs_review=needs_review,
                impressions=row["impressions"],
                clicks=row["clicks"],
                embedding=emb_map.get(phrase),
            )
            db.add(kw)
            out.append(kw)
            existing_map[phrase] = kw

    await db.commit()
    for kw in out:
        await db.refresh(kw)
    return [_to_kw_response(kw) for kw in out]


@router.post(
    "/keywords/cluster",
    response_model=list[ClusterResponse],
    dependencies=[Depends(verify_csrf)],
)
async def run_keyword_clustering(
    payload: KeywordClusterRequest = KeywordClusterRequest(),
    project: Project = Depends(get_owned_project),
    db: AsyncSession = Depends(get_db),
) -> list[ClusterResponse]:
    kws = (
        await db.execute(select(Keyword).where(Keyword.project_id == project.id))
    ).scalars().all()
    if not kws:
        return []

    # Compute missing embeddings only (cached embeddings)
    missing_idx = [i for i, k in enumerate(kws) if not k.embedding]
    if missing_idx:
        new_vecs = embed_texts([kws[i].phrase for i in missing_idx])
        for idx, vec in zip(missing_idx, new_vecs):
            kws[idx].embedding = vec

    phrases = [k.phrase for k in kws]
    embeddings = [k.embedding or [] for k in kws]
    result = cluster_keywords(
        phrases, embeddings, similarity_threshold=payload.similarity_threshold
    )

    # Clear old clusters for project
    for k in kws:
        k.cluster_id = None
    await db.flush()
    await db.execute(delete(Cluster).where(Cluster.project_id == project.id))

    responses: list[ClusterResponse] = []
    for c_data in result["clusters"]:
        cluster = Cluster(
            project_id=project.id,
            label=c_data["label"],
            representative_keyword=c_data["representative_keyword"],
            cohesion_score=c_data["cohesion_score"],
            is_outlier_bucket=False,
        )
        db.add(cluster)
        await db.flush()
        members = []
        for idx in c_data["member_indices"]:
            kws[idx].cluster_id = cluster.id
            members.append(kws[idx].phrase)
        responses.append(
            ClusterResponse(
                id=cluster.id,
                project_id=project.id,
                label=cluster.label,
                representative_keyword=cluster.representative_keyword,
                cohesion_score=cluster.cohesion_score,
                is_outlier_bucket=False,
                members=members,
            )
        )

    if result["outliers"]:
        outlier_cluster = Cluster(
            project_id=project.id,
            label="Outliers",
            representative_keyword=kws[result["outliers"][0]].phrase,
            cohesion_score=0.0,
            is_outlier_bucket=True,
        )
        db.add(outlier_cluster)
        await db.flush()
        members = []
        for idx in result["outliers"]:
            kws[idx].cluster_id = outlier_cluster.id
            members.append(kws[idx].phrase)
        responses.append(
            ClusterResponse(
                id=outlier_cluster.id,
                project_id=project.id,
                label="Outliers",
                representative_keyword=outlier_cluster.representative_keyword,
                cohesion_score=0.0,
                is_outlier_bucket=True,
                members=members,
            )
        )

    await db.commit()
    return responses


@router.get("/clusters", response_model=list[ClusterResponse])
async def list_clusters(
    project: Project = Depends(get_owned_project),
    db: AsyncSession = Depends(get_db),
) -> list[ClusterResponse]:
    clusters = (
        await db.execute(
            select(Cluster)
            .where(Cluster.project_id == project.id)
            .order_by(Cluster.is_outlier_bucket.asc(), Cluster.cohesion_score.desc())
        )
    ).scalars().all()
    kws = (
        await db.execute(select(Keyword).where(Keyword.project_id == project.id))
    ).scalars().all()
    by_cluster: dict = {}
    for k in kws:
        if k.cluster_id:
            by_cluster.setdefault(k.cluster_id, []).append(k.phrase)

    return [
        ClusterResponse(
            id=c.id,
            project_id=c.project_id,
            label=c.label,
            representative_keyword=c.representative_keyword,
            cohesion_score=c.cohesion_score,
            is_outlier_bucket=c.is_outlier_bucket,
            members=by_cluster.get(c.id, []),
        )
        for c in clusters
    ]


@router.get("/keywords", response_model=list[KeywordResponse])
async def list_keywords(
    project: Project = Depends(get_owned_project),
    db: AsyncSession = Depends(get_db),
) -> list[KeywordResponse]:
    rows = (
        await db.execute(
            select(Keyword)
            .where(Keyword.project_id == project.id)
            .order_by(Keyword.phrase.asc())
        )
    ).scalars().all()
    return [_to_kw_response(r) for r in rows]
