import uuid
from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel


class IssueResponse(BaseModel):
    id: uuid.UUID
    crawl_job_id: uuid.UUID
    site_id: uuid.UUID
    check_id: str
    title: str
    severity: str
    status: str
    affected_urls: list[str]
    evidence: dict[str, Any]
    why_it_matters: str
    how_to_fix: str
    priority_score: float
    priority_band: str
    factor_breakdown: dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class IssueStatusUpdate(BaseModel):
    status: Literal["open", "in_progress", "fixed", "ignored"]


class AuditRunResponse(BaseModel):
    crawl_job_id: uuid.UUID
    health_score: float
    total_issues: int
    issues: list[IssueResponse]


class CrawlHistoryEntry(BaseModel):
    crawl_job_id: uuid.UUID
    created_at: datetime
    pages_crawled: int
    health_score: float | None
    issue_counts_by_band: dict[str, int]
    verified_fixed_count: int
