import uuid
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.deps import (
    get_client_ip,
    get_current_user,
    get_owned_crawl_job,
    get_owned_site,
    get_session_factory,
)
from app.config import Settings, get_settings
from app.db import get_db
from app.models.content import InternalLinkSuggestion
from app.models.crawl import CrawlJob, Page
from app.models.issue import Issue
from app.models.project import Project, Site
from app.models.user import User
from app.schemas.crawl import CrawlJobResponse, CrawlStartRequest, PageSummaryResponse
from app.security.csrf import verify_csrf
from app.services.audit import record_audit_log
from app.services.crawler import run_crawl_job

router = APIRouter(prefix="/api/v1", tags=["crawls"])


@router.post(
    "/sites/{site_id}/crawls",
    response_model=CrawlJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_csrf)],
)
async def start_crawl(
    payload: CrawlStartRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    site: Site = Depends(get_owned_site),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    session_factory: async_sessionmaker[AsyncSession] = Depends(get_session_factory),
) -> CrawlJobResponse:
    if site.site_role == "target" and not site.crawl_authorized:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Site crawl authorization is required",
        )

    active_count = (
        await db.execute(
            select(func.count(CrawlJob.id))
            .join(Site, CrawlJob.site_id == Site.id)
            .join(Project, Site.project_id == Project.id)
            .where(
                Project.owner_id == user.id,
                CrawlJob.status.in_(["queued", "running"]),
            )
        )
    ).scalar_one()
    if active_count >= 3:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Concurrent crawl job limit (3) reached",
        )

    job = CrawlJob(
        site_id=site.id,
        status="queued",
        max_pages=min(payload.max_pages, settings.crawler_max_pages),
        max_depth=min(payload.max_depth, settings.crawler_max_depth),
        rate_limit_rps=payload.rate_limit_rps,
        use_playwright=payload.use_playwright,
    )
    db.add(job)
    await db.flush()

    await record_audit_log(
        db,
        action="crawl.start",
        resource_type="crawl_job",
        user_id=user.id,
        resource_id=str(job.id),
        ip_address=get_client_ip(request),
        metadata={"site_id": str(site.id), "base_url": site.base_url},
    )
    await db.commit()
    await db.refresh(job)

    background_tasks.add_task(run_crawl_job, job.id, session_factory, settings)
    return CrawlJobResponse.model_validate(job)


@router.get("/sites/{site_id}/crawls", response_model=list[CrawlJobResponse])
async def list_site_crawls(
    site: Site = Depends(get_owned_site),
    db: AsyncSession = Depends(get_db),
) -> list[CrawlJobResponse]:
    rows = (
        await db.execute(
            select(CrawlJob)
            .where(CrawlJob.site_id == site.id)
            .order_by(CrawlJob.created_at.desc())
        )
    ).scalars().all()
    return [CrawlJobResponse.model_validate(r) for r in rows]


@router.get("/crawls/{crawl_id}", response_model=CrawlJobResponse)
async def get_crawl(
    job: CrawlJob = Depends(get_owned_crawl_job),
) -> CrawlJobResponse:
    return CrawlJobResponse.model_validate(job)


@router.post(
    "/crawls/{crawl_id}/cancel",
    response_model=CrawlJobResponse,
    dependencies=[Depends(verify_csrf)],
)
async def cancel_crawl(
    job: CrawlJob = Depends(get_owned_crawl_job),
    db: AsyncSession = Depends(get_db),
) -> CrawlJobResponse:
    if job.status in {"queued", "running"}:
        job.status = "cancelled"
        await db.commit()
        await db.refresh(job)
    return CrawlJobResponse.model_validate(job)


@router.get("/crawls/{crawl_id}/pages", response_model=list[PageSummaryResponse])
async def list_crawl_pages(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    job: CrawlJob = Depends(get_owned_crawl_job),
    db: AsyncSession = Depends(get_db),
) -> list[PageSummaryResponse]:
    rows = (
        await db.execute(
            select(Page)
            .where(Page.crawl_job_id == job.id)
            .order_by(Page.depth.asc(), Page.url.asc())
            .offset(offset)
            .limit(limit)
        )
    ).scalars().all()
    return [PageSummaryResponse.model_validate(r) for r in rows]


@router.delete(
    "/crawls/{crawl_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf)],
)
async def delete_crawl(
    request: Request,
    job: CrawlJob = Depends(get_owned_crawl_job),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await db.execute(delete(InternalLinkSuggestion).where(InternalLinkSuggestion.crawl_job_id == job.id))
    await db.execute(delete(Issue).where(Issue.crawl_job_id == job.id))
    crawl_id_str = str(job.id)
    await db.delete(job)
    await record_audit_log(
        db,
        action="crawl.delete",
        resource_type="crawl_job",
        user_id=user.id,
        resource_id=crawl_id_str,
        ip_address=get_client_ip(request),
    )
    await db.commit()
