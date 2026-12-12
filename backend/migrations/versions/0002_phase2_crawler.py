"""Phase 2 crawler schema: crawl_jobs, pages, links, images

Revision ID: 0002_phase2_crawler
Revises: 0001_phase1_core
Create Date: 2026-12-11
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_phase2_crawler"
down_revision: Union[str, None] = "0001_phase1_core"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "crawl_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("site_id", sa.Uuid(as_uuid=True), sa.ForeignKey("sites.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="queued"),
        sa.Column("max_pages", sa.Integer(), nullable=False, server_default="200"),
        sa.Column("max_depth", sa.Integer(), nullable=False, server_default="4"),
        sa.Column("rate_limit_rps", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("use_playwright", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("pages_crawled", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pages_failed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("discovered_urls_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sitemap_urls", json_type, nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_crawl_jobs_site_id", "crawl_jobs", ["site_id"])

    op.create_table(
        "pages",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("crawl_job_id", sa.Uuid(as_uuid=True), sa.ForeignKey("crawl_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("site_id", sa.Uuid(as_uuid=True), sa.ForeignKey("sites.id", ondelete="CASCADE"), nullable=False),
        sa.Column("url", sa.String(length=2048), nullable=False),
        sa.Column("final_url", sa.String(length=2048), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("redirect_chain", json_type, nullable=False),
        sa.Column("title", sa.String(length=1024), nullable=True),
        sa.Column("meta_description", sa.Text(), nullable=True),
        sa.Column("headings", json_type, nullable=False),
        sa.Column("canonical_url", sa.String(length=2048), nullable=True),
        sa.Column("robots_meta", sa.String(length=255), nullable=True),
        sa.Column("x_robots_tag", sa.String(length=255), nullable=True),
        sa.Column("word_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("main_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("structured_data", json_type, nullable=False),
        sa.Column("response_time_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("depth", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("in_sitemap", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_orphan", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("content_hash", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("crawl_job_id", "url", name="uq_pages_job_url"),
    )
    op.create_index("ix_pages_crawl_job_id", "pages", ["crawl_job_id"])
    op.create_index("ix_pages_site_id", "pages", ["site_id"])

    op.create_table(
        "links",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("crawl_job_id", sa.Uuid(as_uuid=True), sa.ForeignKey("crawl_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_page_id", sa.Uuid(as_uuid=True), sa.ForeignKey("pages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_url", sa.String(length=2048), nullable=False),
        sa.Column("target_page_id", sa.Uuid(as_uuid=True), sa.ForeignKey("pages.id", ondelete="SET NULL"), nullable=True),
        sa.Column("anchor_text", sa.String(length=512), nullable=False, server_default=""),
        sa.Column("is_internal", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("rel", sa.String(length=255), nullable=True),
        sa.Column("status_code", sa.Integer(), nullable=True),
    )
    op.create_index("ix_links_crawl_job_id", "links", ["crawl_job_id"])
    op.create_index("ix_links_source_page_id", "links", ["source_page_id"])
    op.create_index("ix_links_target_page_id", "links", ["target_page_id"])

    op.create_table(
        "images",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("page_id", sa.Uuid(as_uuid=True), sa.ForeignKey("pages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("src_url", sa.String(length=2048), nullable=False),
        sa.Column("alt_text", sa.String(length=512), nullable=True),
        sa.Column("has_alt", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status_code", sa.Integer(), nullable=True),
    )
    op.create_index("ix_images_page_id", "images", ["page_id"])


def downgrade() -> None:
    op.drop_index("ix_images_page_id", table_name="images")
    op.drop_table("images")
    op.drop_index("ix_links_target_page_id", table_name="links")
    op.drop_index("ix_links_source_page_id", table_name="links")
    op.drop_index("ix_links_crawl_job_id", table_name="links")
    op.drop_table("links")
    op.drop_index("ix_pages_site_id", table_name="pages")
    op.drop_index("ix_pages_crawl_job_id", table_name="pages")
    op.drop_table("pages")
    op.drop_index("ix_crawl_jobs_site_id", table_name="crawl_jobs")
    op.drop_table("crawl_jobs")
