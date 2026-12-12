import uuid
from datetime import datetime, timezone
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_client_ip, get_current_user, get_owned_project
from app.db import get_db
from app.models.project import DEFAULT_BUSINESS_VALUES, Project, Site
from app.models.user import User
from app.schemas.project import (
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
    SiteCreate,
    SiteResponse,
)
from app.security.csrf import verify_csrf
from app.services.audit import record_audit_log

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])


@router.get("", response_model=list[ProjectResponse])
async def list_projects(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ProjectResponse]:
    stmt = select(Project).options(selectinload(Project.sites))
    if user.role != "admin":
        stmt = stmt.where(Project.owner_id == user.id)
    stmt = stmt.order_by(Project.created_at.desc())
    result = await db.execute(stmt)
    return [ProjectResponse.model_validate(p) for p in result.scalars().all()]


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def create_project(
    payload: ProjectCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProjectResponse:
    project = Project(
        owner_id=user.id,
        name=payload.name.strip(),
        description=payload.description,
        business_value_defaults=payload.business_value_defaults
        or dict(DEFAULT_BUSINESS_VALUES),
    )
    db.add(project)
    await db.flush()

    await record_audit_log(
        db,
        action="project.create",
        resource_type="project",
        user_id=user.id,
        resource_id=str(project.id),
        ip_address=get_client_ip(request),
        metadata={"name": project.name},
    )
    await db.commit()

    result = await db.execute(
        select(Project)
        .options(selectinload(Project.sites))
        .where(Project.id == project.id)
    )
    return ProjectResponse.model_validate(result.scalar_one())


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project: Project = Depends(get_owned_project),
) -> ProjectResponse:
    return ProjectResponse.model_validate(project)


@router.patch(
    "/{project_id}",
    response_model=ProjectResponse,
    dependencies=[Depends(verify_csrf)],
)
async def update_project(
    payload: ProjectUpdate,
    project: Project = Depends(get_owned_project),
    db: AsyncSession = Depends(get_db),
) -> ProjectResponse:
    if payload.name is not None:
        project.name = payload.name.strip()
    if payload.description is not None:
        project.description = payload.description
    if payload.business_value_defaults is not None:
        project.business_value_defaults = payload.business_value_defaults

    await db.commit()
    await db.refresh(project)
    return ProjectResponse.model_validate(project)


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf)],
)
async def delete_project(
    request: Request,
    project: Project = Depends(get_owned_project),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    project_id_str = str(project.id)
    await db.delete(project)
    await record_audit_log(
        db,
        action="project.delete",
        resource_type="project",
        user_id=user.id,
        resource_id=project_id_str,
        ip_address=get_client_ip(request),
    )
    await db.commit()


@router.post(
    "/{project_id}/sites",
    response_model=SiteResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def add_site(
    payload: SiteCreate,
    request: Request,
    project: Project = Depends(get_owned_project),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SiteResponse:
    if payload.site_role == "target" and not payload.crawl_authorized:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You must confirm authorization before adding a target site to crawl",
        )

    parsed = urlparse(payload.base_url)
    domain = (parsed.hostname or "").lower()
    now = datetime.now(timezone.utc) if payload.crawl_authorized else None

    site = Site(
        project_id=project.id,
        base_url=payload.base_url,
        domain=domain,
        site_role=payload.site_role,
        crawl_authorized=payload.crawl_authorized,
        authorized_at=now,
    )
    db.add(site)
    await db.flush()

    await record_audit_log(
        db,
        action="site.create",
        resource_type="site",
        user_id=user.id,
        resource_id=str(site.id),
        ip_address=get_client_ip(request),
        metadata={"domain": domain, "site_role": payload.site_role},
    )
    await db.commit()
    await db.refresh(site)
    return SiteResponse.model_validate(site)


@router.delete(
    "/{project_id}/sites/{site_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf)],
)
async def delete_site(
    site_id: uuid.UUID,
    request: Request,
    project: Project = Depends(get_owned_project),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    result = await db.execute(
        select(Site).where(Site.id == site_id, Site.project_id == project.id)
    )
    site = result.scalar_one_or_none()
    if site is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Site not found",
        )
    await db.delete(site)
    await record_audit_log(
        db,
        action="site.delete",
        resource_type="site",
        user_id=user.id,
        resource_id=str(site_id),
        ip_address=get_client_ip(request),
    )
    await db.commit()
