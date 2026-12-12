from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, get_current_user, get_owned_project
from app.db import get_db
from app.models.crawl import CrawlJob
from app.models.gap import GapResult, Recommendation
from app.models.issue import Issue
from app.models.keyword import Keyword
from app.models.project import Project, Site
from app.models.user import User
from app.services.audit import record_audit_log
from app.services.reports import (
    export_project_csv,
    export_project_html,
    export_project_pdf,
)

router = APIRouter(prefix="/api/v1/projects/{project_id}/export", tags=["reports"])


async def _load_project_report_data(project: Project, db: AsyncSession):
    site_ids = [s.id for s in project.sites]
    issues: list[Issue] = []
    health_score: float | None = None
    if site_ids:
        issues = (
            await db.execute(
                select(Issue)
                .where(Issue.site_id.in_(site_ids))
                .order_by(Issue.priority_score.desc())
            )
        ).scalars().all()
        latest_job = (
            await db.execute(
                select(CrawlJob)
                .where(CrawlJob.site_id.in_(site_ids), CrawlJob.health_score.is_not(None))
                .order_by(CrawlJob.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if latest_job:
            health_score = latest_job.health_score

    keywords = (
        await db.execute(select(Keyword).where(Keyword.project_id == project.id))
    ).scalars().all()
    gaps = (
        await db.execute(select(GapResult).where(GapResult.project_id == project.id))
    ).scalars().all()
    recs = (
        await db.execute(
            select(Recommendation)
            .where(Recommendation.project_id == project.id)
            .order_by(Recommendation.priority_score.desc())
        )
    ).scalars().all()
    return issues, keywords, gaps, recs, health_score


@router.get("/csv")
async def export_csv(
    request: Request,
    project: Project = Depends(get_owned_project),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    issues, keywords, gaps, recs, _ = await _load_project_report_data(project, db)
    data = export_project_csv(project, issues, keywords, gaps, recs)
    await record_audit_log(
        db,
        action="report.export_csv",
        resource_type="project",
        user_id=user.id,
        resource_id=str(project.id),
        ip_address=get_client_ip(request),
    )
    await db.commit()
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="seo-report-{project.id}.csv"'},
    )


@router.get("/html")
async def export_html(
    request: Request,
    project: Project = Depends(get_owned_project),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    issues, keywords, gaps, recs, health_score = await _load_project_report_data(project, db)
    html_str = export_project_html(project, issues, keywords, gaps, recs, health_score)
    await record_audit_log(
        db,
        action="report.export_html",
        resource_type="project",
        user_id=user.id,
        resource_id=str(project.id),
        ip_address=get_client_ip(request),
    )
    await db.commit()
    return Response(
        content=html_str,
        media_type="text/html; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="seo-report-{project.id}.html"'},
    )


@router.get("/pdf")
async def export_pdf(
    request: Request,
    project: Project = Depends(get_owned_project),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    issues, keywords, gaps, recs, health_score = await _load_project_report_data(project, db)
    pdf_bytes = export_project_pdf(project, issues, keywords, gaps, recs, health_score)
    await record_audit_log(
        db,
        action="report.export_pdf",
        resource_type="project",
        user_id=user.id,
        resource_id=str(project.id),
        ip_address=get_client_ip(request),
    )
    await db.commit()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="seo-report-{project.id}.pdf"'},
    )
