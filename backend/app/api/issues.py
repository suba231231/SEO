from collections import Counter
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_owned_crawl_job, get_owned_issue, get_owned_site
from app.db import get_db
from app.models.crawl import CrawlJob
from app.models.issue import Issue
from app.models.project import Site
from app.schemas.issue import (
    AuditRunResponse,
    CrawlHistoryEntry,
    IssueResponse,
    IssueStatusUpdate,
)
from app.security.csrf import verify_csrf
from app.services.auditor import run_technical_audit

router = APIRouter(prefix="/api/v1", tags=["issues"])


@router.post(
    "/crawls/{crawl_id}/audit",
    response_model=AuditRunResponse,
    dependencies=[Depends(verify_csrf)],
)
async def trigger_audit(
    job: CrawlJob = Depends(get_owned_crawl_job),
    db: AsyncSession = Depends(get_db),
) -> AuditRunResponse:
    issues, health_score = await run_technical_audit(job.id, db)
    return AuditRunResponse(
        crawl_job_id=job.id,
        health_score=health_score,
        total_issues=len(issues),
        issues=[IssueResponse.model_validate(i) for i in issues],
    )


@router.get("/crawls/{crawl_id}/issues", response_model=list[IssueResponse])
async def list_crawl_issues(
    severity: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    priority_band: str | None = Query(default=None),
    sort_by: str = Query(default="priority_score"),
    job: CrawlJob = Depends(get_owned_crawl_job),
    db: AsyncSession = Depends(get_db),
) -> list[IssueResponse]:
    stmt = select(Issue).where(Issue.crawl_job_id == job.id)
    if severity:
        stmt = stmt.where(Issue.severity == severity.lower())
    if status_filter:
        stmt = stmt.where(Issue.status == status_filter.lower())
    if priority_band:
        stmt = stmt.where(Issue.priority_band == priority_band)

    if sort_by == "severity":
        stmt = stmt.order_by(Issue.severity.asc(), Issue.priority_score.desc())
    else:
        stmt = stmt.order_by(Issue.priority_score.desc())

    rows = (await db.execute(stmt)).scalars().all()
    return [IssueResponse.model_validate(r) for r in rows]


@router.patch(
    "/issues/{issue_id}",
    response_model=IssueResponse,
    dependencies=[Depends(verify_csrf)],
)
async def update_issue_status(
    payload: IssueStatusUpdate,
    issue: Issue = Depends(get_owned_issue),
    db: AsyncSession = Depends(get_db),
) -> IssueResponse:
    issue.status = payload.status
    await db.commit()
    await db.refresh(issue)
    return IssueResponse.model_validate(issue)


@router.get("/sites/{site_id}/history", response_model=list[CrawlHistoryEntry])
async def site_crawl_history(
    site: Site = Depends(get_owned_site),
    db: AsyncSession = Depends(get_db),
) -> list[CrawlHistoryEntry]:
    jobs = (
        await db.execute(
            select(CrawlJob)
            .where(CrawlJob.site_id == site.id)
            .order_by(CrawlJob.created_at.desc())
        )
    ).scalars().all()

    history: list[CrawlHistoryEntry] = []
    for j in jobs:
        issues = (
            await db.execute(select(Issue).where(Issue.crawl_job_id == j.id))
        ).scalars().all()
        band_counts = Counter(i.priority_band for i in issues)
        verified_fixed = sum(1 for i in issues if i.status == "verified_fixed")
        history.append(
            CrawlHistoryEntry(
                crawl_job_id=j.id,
                created_at=j.created_at,
                pages_crawled=j.pages_crawled,
                health_score=j.health_score,
                issue_counts_by_band=dict(band_counts),
                verified_fixed_count=verified_fixed,
            )
        )
    return history
