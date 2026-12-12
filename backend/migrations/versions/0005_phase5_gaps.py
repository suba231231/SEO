"""Phase 5 competitor gap analysis schema: gap_results and recommendations

Revision ID: 0005_phase5_gaps
Revises: 0004_phase4_keywords
Create Date: 2026-12-11
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0005_phase5_gaps"
down_revision: Union[str, None] = "0004_phase4_keywords"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "gap_results",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("project_id", sa.Uuid(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_crawl_id", sa.Uuid(as_uuid=True), sa.ForeignKey("crawl_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("competitor_crawl_id", sa.Uuid(as_uuid=True), sa.ForeignKey("crawl_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("topic", sa.String(length=255), nullable=False),
        sa.Column("intent", sa.String(length=32), nullable=False),
        sa.Column("target_coverage", sa.Float(), nullable=False),
        sa.Column("competitor_coverage", sa.Float(), nullable=False),
        sa.Column("classification", sa.String(length=20), nullable=False),
        sa.Column("target_evidence_url", sa.String(length=2048), nullable=False, server_default="none"),
        sa.Column("competitor_evidence_url", sa.String(length=2048), nullable=False, server_default="none"),
        sa.Column("cannibalisation_risk", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("coverage_breakdown", json_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_gap_results_project_id", "gap_results", ["project_id"])
    op.create_index("ix_gap_results_classification", "gap_results", ["classification"])

    op.create_table(
        "recommendations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("project_id", sa.Uuid(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("gap_result_id", sa.Uuid(as_uuid=True), sa.ForeignKey("gap_results.id", ondelete="CASCADE"), nullable=True),
        sa.Column("action_type", sa.String(length=32), nullable=False),
        sa.Column("proposed_title", sa.String(length=255), nullable=False),
        sa.Column("proposed_slug", sa.String(length=255), nullable=False),
        sa.Column("intent", sa.String(length=32), nullable=False),
        sa.Column("keywords", json_type, nullable=False),
        sa.Column("competitor_evidence_url", sa.String(length=2048), nullable=False, server_default="none"),
        sa.Column("target_evidence_url", sa.String(length=2048), nullable=False, server_default="none"),
        sa.Column("why_it_matters", sa.Text(), nullable=False),
        sa.Column("priority_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("priority_band", sa.String(length=20), nullable=False, server_default="Low"),
        sa.Column("factor_breakdown", json_type, nullable=False),
        sa.Column("effort", sa.String(length=20), nullable=False, server_default="medium"),
        sa.Column("internal_links_to_add", json_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_recommendations_project_id", "recommendations", ["project_id"])


def downgrade() -> None:
    op.drop_index("ix_recommendations_project_id", table_name="recommendations")
    op.drop_table("recommendations")
    op.drop_index("ix_gap_results_classification", table_name="gap_results")
    op.drop_index("ix_gap_results_project_id", table_name="gap_results")
    op.drop_table("gap_results")
