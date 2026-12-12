import uuid
from typing import Any
from pydantic import BaseModel, Field


class GapAnalyzeRequest(BaseModel):
    target_crawl_id: uuid.UUID
    competitor_crawl_id: uuid.UUID
    gap_threshold: float = Field(default=0.15, ge=0.05, le=0.50)
    brand_terms: list[str] = Field(default_factory=list, max_length=50)


class GapResultResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    topic: str
    intent: str
    target_coverage: float
    competitor_coverage: float
    classification: str
    target_evidence_url: str
    competitor_evidence_url: str
    cannibalisation_risk: bool
    coverage_breakdown: dict[str, Any]

    model_config = {"from_attributes": True}


class RecommendationResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    gap_result_id: uuid.UUID | None
    action_type: str
    proposed_title: str
    proposed_slug: str
    intent: str
    keywords: list[str]
    competitor_evidence_url: str
    target_evidence_url: str
    why_it_matters: str
    priority_score: float
    priority_band: str
    factor_breakdown: dict[str, Any]
    effort: str
    internal_links_to_add: list[str]

    model_config = {"from_attributes": True}


class GapAnalysisSummaryResponse(BaseModel):
    disclaimer: str
    gap_threshold: float
    gaps_by_intent: dict[str, list[GapResultResponse]]
    recommendations: list[RecommendationResponse]
