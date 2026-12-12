import uuid
from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class OutlineItem(BaseModel):
    level: Literal["h1", "h2", "h3"]
    heading: str
    key_points: list[str] = Field(default_factory=list)


class SeoBriefSchema(BaseModel):
    goal: str
    audience: str
    primary_keyword: str
    secondary_keywords: list[str] = Field(default_factory=list)
    intent: Literal["informational", "navigational", "commercial", "transactional"]
    title_options: list[str] = Field(min_length=1)
    meta_description_options: list[str] = Field(min_length=1)
    outline: list[OutlineItem] = Field(min_length=1)
    questions_to_answer: list[str] = Field(default_factory=list)
    subtopics: list[str] = Field(default_factory=list)
    internal_links: list[str] = Field(default_factory=list)
    suggested_schema_type: str
    facts_needing_source: list[str] = Field(default_factory=list)
    call_to_action: str


class BriefCreateRequest(BaseModel):
    recommendation_id: uuid.UUID | None = None
    primary_keyword: str | None = Field(default=None, min_length=2, max_length=255)
    secondary_keywords: list[str] = Field(default_factory=list, max_length=20)
    intent: Literal["informational", "navigational", "commercial", "transactional"] = "informational"
    goal: str | None = None
    audience: str | None = None


class DraftSection(BaseModel):
    heading: str
    body: str


class DraftRequest(BaseModel):
    sections: list[DraftSection] | None = None
    auto_regenerate: bool = True


class BriefResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    recommendation_id: uuid.UUID | None
    brief_json: SeoBriefSchema
    draft_sections: list[DraftSection]
    draft_text: str
    gate_results: dict[str, Any]
    regeneration_attempts: int
    needs_human_review: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class QualityScoreResponse(BaseModel):
    id: uuid.UUID
    brief_id: uuid.UUID | None
    page_id: uuid.UUID | None
    total_score: float
    relevance_score: float
    intent_match_score: float
    topic_coverage_score: float
    readability_score: float
    evidence: dict[str, Any]
    fixes: list[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class InternalLinkSuggestionResponse(BaseModel):
    id: uuid.UUID
    crawl_job_id: uuid.UUID
    source_url: str
    target_url: str
    anchor_text: str
    context_sentence: str
    relevance_score: float
    reason: str

    model_config = {"from_attributes": True}
