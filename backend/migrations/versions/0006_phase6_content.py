"""Phase 6 content briefs, quality scores, and internal linking schema

Revision ID: 0006_phase6_content
Revises: 0005_phase5_gaps
Create Date: 2026-12-11
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0006_phase6_content"
down_revision: Union[str, None] = "0005_phase5_gaps"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "briefs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("project_id", sa.Uuid(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recommendation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("recommendations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("brief_json", json_type, nullable=False),
        sa.Column("draft_sections", json_type, nullable=False),
        sa.Column("draft_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("gate_results", json_type, nullable=False),
        sa.Column("regeneration_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("needs_human_review", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_briefs_project_id", "briefs", ["project_id"])

    op.create_table(
        "quality_scores",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("brief_id", sa.Uuid(as_uuid=True), sa.ForeignKey("briefs.id", ondelete="CASCADE"), nullable=True),
        sa.Column("page_id", sa.Uuid(as_uuid=True), sa.ForeignKey("pages.id", ondelete="CASCADE"), nullable=True),
        sa.Column("total_score", sa.Float(), nullable=False),
        sa.Column("relevance_score", sa.Float(), nullable=False),
        sa.Column("intent_match_score", sa.Float(), nullable=False),
        sa.Column("topic_coverage_score", sa.Float(), nullable=False),
        sa.Column("readability_score", sa.Float(), nullable=False),
        sa.Column("evidence", json_type, nullable=False),
        sa.Column("fixes", json_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_quality_scores_brief_id", "quality_scores", ["brief_id"])
    op.create_index("ix_quality_scores_page_id", "quality_scores", ["page_id"])

    op.create_table(
        "internal_link_suggestions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("crawl_job_id", sa.Uuid(as_uuid=True), sa.ForeignKey("crawl_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_page_id", sa.Uuid(as_uuid=True), sa.ForeignKey("pages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_page_id", sa.Uuid(as_uuid=True), sa.ForeignKey("pages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_url", sa.String(length=2048), nullable=False),
        sa.Column("target_url", sa.String(length=2048), nullable=False),
        sa.Column("anchor_text", sa.String(length=255), nullable=False),
        sa.Column("context_sentence", sa.Text(), nullable=False),
        sa.Column("relevance_score", sa.Float(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_internal_link_suggestions_crawl_job_id", "internal_link_suggestions", ["crawl_job_id"])


def downgrade() -> None:
    op.drop_index("ix_internal_link_suggestions_crawl_job_id", table_name="internal_link_suggestions")
    op.drop_table("internal_link_suggestions")
    op.drop_index("ix_quality_scores_page_id", table_name="quality_scores")
    op.drop_index("ix_quality_scores_brief_id", table_name="quality_scores")
    op.drop_table("quality_scores")
    op.drop_index("ix_briefs_project_id", table_name="briefs")
    op.drop_table("briefs")
