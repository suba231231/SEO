import uuid
from datetime import datetime
from typing import Any
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db import Base
from app.models.user import utc_now

JSONType = JSON().with_variant(JSONB(), "postgresql")


class CrawlJob(Base):
    __tablename__ = "crawl_jobs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    site_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sites.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued")
    max_pages: Mapped[int] = mapped_column(Integer, nullable=False, default=200)
    max_depth: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    rate_limit_rps: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    use_playwright: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    pages_crawled: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pages_failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    discovered_urls_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sitemap_urls: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    blocked_urls: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    health_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    pages: Mapped[list["Page"]] = relationship(
        "Page", back_populates="crawl_job", cascade="all, delete-orphan"
    )


class Page(Base):
    __tablename__ = "pages"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    crawl_job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("crawl_jobs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    site_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sites.id", ondelete="CASCADE"), index=True, nullable=False
    )
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    final_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    redirect_chain: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False, default=list)
    title: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    meta_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    headings: Mapped[dict[str, list[str]]] = mapped_column(JSONType, nullable=False, default=dict)
    canonical_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    robots_meta: Mapped[str | None] = mapped_column(String(255), nullable=True)
    x_robots_tag: Mapped[str | None] = mapped_column(String(255), nullable=True)
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    main_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    structured_data: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False, default=list)
    response_time_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    depth: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    in_sitemap: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_orphan: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    crawl_job: Mapped["CrawlJob"] = relationship("CrawlJob", back_populates="pages")
    links: Mapped[list["Link"]] = relationship(
        "Link",
        back_populates="source_page",
        foreign_keys="Link.source_page_id",
        cascade="all, delete-orphan",
    )
    images: Mapped[list["Image"]] = relationship(
        "Image", back_populates="page", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("crawl_job_id", "url", name="uq_pages_job_url"),
    )


class Link(Base):
    __tablename__ = "links"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    crawl_job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("crawl_jobs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source_page_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pages.id", ondelete="CASCADE"), index=True, nullable=False
    )
    target_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    target_page_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pages.id", ondelete="SET NULL"), index=True, nullable=True
    )
    anchor_text: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    is_internal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    rel: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)

    source_page: Mapped["Page"] = relationship(
        "Page", back_populates="links", foreign_keys=[source_page_id]
    )


class Image(Base):
    __tablename__ = "images"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    page_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pages.id", ondelete="CASCADE"), index=True, nullable=False
    )
    src_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    alt_text: Mapped[str | None] = mapped_column(String(512), nullable=True)
    has_alt: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)

    page: Mapped["Page"] = relationship("Page", back_populates="images")
