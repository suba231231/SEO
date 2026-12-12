import uuid
from pydantic import BaseModel, Field


class KeywordExtractRequest(BaseModel):
    crawl_job_id: uuid.UUID | None = None
    seed_keywords: list[str] = Field(default_factory=list, max_length=200)


class KeywordClusterRequest(BaseModel):
    similarity_threshold: float = Field(default=0.35, ge=0.1, le=0.95)


class KeywordResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    cluster_id: uuid.UUID | None
    phrase: str
    source: str
    intent: str
    intent_confidence: float
    intent_reason: str
    needs_review: bool
    impressions: int | None
    clicks: int | None
    impressions_display: str = "not available"

    model_config = {"from_attributes": True}


class ClusterResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    label: str
    representative_keyword: str
    cohesion_score: float
    is_outlier_bucket: bool
    members: list[str] = []

    model_config = {"from_attributes": True}
