"""Phase 4 keywords and clusters schema

Revision ID: 0004_phase4_keywords
Revises: 0003_phase3_issues
Create Date: 2026-12-11
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0004_phase4_keywords"
down_revision: Union[str, None] = "0003_phase3_issues"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "clusters",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("project_id", sa.Uuid(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("label", sa.String(length=255), nullable=False),
        sa.Column("representative_keyword", sa.String(length=255), nullable=False),
        sa.Column("cohesion_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("is_outlier_bucket", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_clusters_project_id", "clusters", ["project_id"])

    op.create_table(
        "keywords",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("project_id", sa.Uuid(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("cluster_id", sa.Uuid(as_uuid=True), sa.ForeignKey("clusters.id", ondelete="SET NULL"), nullable=True),
        sa.Column("phrase", sa.String(length=255), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="crawl"),
        sa.Column("intent", sa.String(length=32), nullable=False, server_default="informational"),
        sa.Column("intent_confidence", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("intent_reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("needs_review", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("impressions", sa.Integer(), nullable=True),
        sa.Column("clicks", sa.Integer(), nullable=True),
        sa.Column("embedding", json_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("project_id", "phrase", name="uq_keywords_project_phrase"),
    )
    op.create_index("ix_keywords_project_id", "keywords", ["project_id"])
    op.create_index("ix_keywords_cluster_id", "keywords", ["cluster_id"])


def downgrade() -> None:
    op.drop_index("ix_keywords_cluster_id", table_name="keywords")
    op.drop_index("ix_keywords_project_id", table_name="keywords")
    op.drop_table("keywords")
    op.drop_index("ix_clusters_project_id", table_name="clusters")
    op.drop_table("clusters")
