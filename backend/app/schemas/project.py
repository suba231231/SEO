import uuid
from datetime import datetime
from typing import Literal
from urllib.parse import urlparse
from pydantic import BaseModel, Field, field_validator


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    business_value_defaults: dict[str, float] | None = None


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    business_value_defaults: dict[str, float] | None = None


class SiteCreate(BaseModel):
    base_url: str = Field(min_length=8, max_length=2048)
    site_role: Literal["target", "competitor"] = "target"
    crawl_authorized: bool = False

    @field_validator("base_url")
    @classmethod
    def validate_http_url(cls, v: str) -> str:
        parsed = urlparse(v.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("base_url must be a valid http or https URL")
        if parsed.username or parsed.password:
            raise ValueError("URLs containing credentials are not permitted")
        return v.strip()


class SiteResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    base_url: str
    domain: str
    site_role: str
    crawl_authorized: bool
    authorized_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ProjectResponse(BaseModel):
    id: uuid.UUID
    owner_id: uuid.UUID
    name: str
    description: str | None
    business_value_defaults: dict[str, float]
    created_at: datetime
    updated_at: datetime
    sites: list[SiteResponse] = []

    model_config = {"from_attributes": True}
