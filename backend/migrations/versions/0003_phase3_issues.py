"""Phase 3 technical audit schema: issues and crawl_jobs health/blocked_urls

Revision ID: 0003_phase3_issues
Revises: 0002_phase2_crawler
Create Date: 2026-12-11
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003_phase3_issues"
down_revision: Union[str, None] = "0002_phase2_crawler"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.add_column("crawl_jobs", sa.Column("blocked_urls", json_type, nullable=False, server_default="[]"))
    op.add_column("crawl_jobs", sa.Column("health_score", sa.Float(), nullable=True))

    op.create_table(
        "issues",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("crawl_job_id", sa.Uuid(as_uuid=True), sa.ForeignKey("crawl_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("site_id", sa.Uuid(as_uuid=True), sa.ForeignKey("sites.id", ondelete="CASCADE"), nullable=False),
        sa.Column("check_id", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="open"),
        sa.Column("affected_urls", json_type, nullable=False),
        sa.Column("evidence", json_type, nullable=False),
        sa.Column("why_it_matters", sa.Text(), nullable=False),
        sa.Column("how_to_fix", sa.Text(), nullable=False),
        sa.Column("priority_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("priority_band", sa.String(length=20), nullable=False, server_default="Low"),
        sa.Column("factor_breakdown", json_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_issues_crawl_job_id", "issues", ["crawl_job_id"])
    op.create_index("ix_issues_site_id", "issues", ["site_id"])
    op.create_index("ix_issues_check_id", "issues", ["check_id"])
    op.create_index("ix_issues_site_status", "issues", ["site_id", "status"])


def downgrade() -> None:
    op.drop_index("ix_issues_site_status", table_name="issues")
    op.drop_index("ix_issues_check_id", table_name="issues")
    op.drop_index("ix_issues_site_id", table_name="issues")
    op.drop_index("ix_issues_crawl_job_id", table_name="issues")
    op.drop_table("issues")
    op.drop_column("crawl_jobs", "health_score")
    op.drop_column("crawl_jobs", "blocked_urls")
