import uuid
from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class CrawlStartRequest(BaseModel):
    max_pages: int = Field(default=200, ge=1, le=500)
    max_depth: int = Field(default=4, ge=0, le=10)
    rate_limit_rps: float = Field(default=1.0, ge=0.1, le=20.0)
    use_playwright: bool = False


class CrawlJobResponse(BaseModel):
    id: uuid.UUID
    site_id: uuid.UUID
    status: str
    max_pages: int
    max_depth: int
    rate_limit_rps: float
    use_playwright: bool
    pages_crawled: int
    pages_failed: int
    discovered_urls_count: int
    sitemap_urls: list[str]
    started_at: datetime | None
    finished_at: datetime | None
    error_summary: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class PageSummaryResponse(BaseModel):
    id: uuid.UUID
    crawl_job_id: uuid.UUID
    url: str
    final_url: str
    status_code: int
    redirect_chain: list[dict[str, Any]]
    title: str | None
    meta_description: str | None
    headings: dict[str, list[str]]
    canonical_url: str | None
    robots_meta: str | None
    x_robots_tag: str | None
    word_count: int
    response_time_ms: float
    depth: int
    in_sitemap: bool
    is_orphan: bool
    error: str | None

    model_config = {"from_attributes": True}
