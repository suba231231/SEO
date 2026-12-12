import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.deps import get_session_factory
from app.config import Settings, get_settings
from app.main import app
from app.schemas.content import SeoBriefSchema
from app.services.content_gates import (
    compute_content_quality_score,
    evaluate_content_gates,
)
from tests.fixtures.fixture_sites import LocalFixtureServer, TARGET_PAGES


@pytest.mark.asyncio
async def test_brief_good_draft_passes_and_stuffed_draft_rejected(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "writer@example.com", "password": "StrongPass123!"},
    )
    csrf = reg.json()["csrf_token"]

    proj = await client.post(
        "/api/v1/projects",
        json={"name": "Content Project"},
        headers={"X-CSRF-Token": csrf},
    )
    project_id = proj.json()["id"]

    brief_resp = await client.post(
        f"/api/v1/projects/{project_id}/briefs",
        json={
            "primary_keyword": "kubernetes runtime security",
            "secondary_keywords": ["ebpf monitoring", "pod isolation"],
            "intent": "informational",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert brief_resp.status_code == 201
    brief_data = brief_resp.json()
    brief_id = brief_data["id"]
    SeoBriefSchema.model_validate(brief_data["brief_json"])

    # 1. Good generated draft passes all gates
    good_resp = await client.post(
        f"/api/v1/briefs/{brief_id}/draft",
        json={"auto_regenerate": True},
        headers={"X-CSRF-Token": csrf},
    )
    assert good_resp.status_code == 200
    good_data = good_resp.json()
    assert good_data["needs_human_review"] is False
    assert good_data["gate_results"]["primary_density"]["passed"] is True
    assert good_data["gate_results"]["section_similarity"]["passed"] is True
    assert good_data["gate_results"]["repeated_5grams"]["passed"] is True
    assert good_data["gate_results"]["brief_alignment"]["passed"] is True

    score_resp = await client.post(
        f"/api/v1/briefs/{brief_id}/score",
        headers={"X-CSRF-Token": csrf},
    )
    assert score_resp.status_code == 200
    good_score = score_resp.json()
    assert 0.0 <= good_score["total_score"] <= 100.0
    assert good_score["relevance_score"] <= 30.0
    assert good_score["intent_match_score"] <= 25.0
    assert good_score["topic_coverage_score"] <= 30.0
    assert good_score["readability_score"] <= 15.0

    # 2. Deliberately stuffed draft is rejected & flagged for human review
    stuffed_sections = [
        {
            "heading": "Kubernetes Runtime Security Overview",
            "body": (
                "kubernetes runtime security, kubernetes runtime security, kubernetes runtime security! "
                "We deliver kubernetes runtime security for kubernetes runtime security teams. "
                "Studies show 99% of clusters fail without kubernetes runtime security. "
                "kubernetes runtime security best practices guide kubernetes runtime security best practices guide "
                "kubernetes runtime security best practices guide."
            ),
        },
        {
            "heading": "Kubernetes Runtime Security Details",
            "body": (
                "kubernetes runtime security, kubernetes runtime security, kubernetes runtime security! "
                "We deliver kubernetes runtime security for kubernetes runtime security teams."
            ),
        },
    ]
    stuffed_resp = await client.post(
        f"/api/v1/briefs/{brief_id}/draft",
        json={"sections": stuffed_sections, "auto_regenerate": False},
        headers={"X-CSRF-Token": csrf},
    )
    assert stuffed_resp.status_code == 200
    stuffed_data = stuffed_resp.json()
    assert stuffed_data["needs_human_review"] is True
    assert stuffed_data["gate_results"]["primary_density"]["passed"] is False
    assert stuffed_data["gate_results"]["primary_density"]["stacked_keywords"] is True
    assert stuffed_data["gate_results"]["repeated_5grams"]["passed"] is False
    assert "[NEEDS SOURCE]" in stuffed_data["draft_text"]

    # Verify keyword stuffing does NOT raise the quality score
    stuffed_score = compute_content_quality_score(
        stuffed_data["draft_text"], brief_data["brief_json"]
    )
    assert stuffed_score["total_score"] < good_score["total_score"]


def test_competitor_8word_copy_gate_and_targeted_regeneration() -> None:
    brief_json = {
        "primary_keyword": "cloud compliance",
        "secondary_keywords": ["soc 2", "iso 27001"],
        "goal": "Educate teams on cloud compliance",
        "subtopics": ["soc 2 controls"],
        "questions_to_answer": [],
    }
    competitor_texts = [
        "Automated cloud compliance continuously verifies encryption access controls and audit logging across production."
    ]
    copied_sections = [
        {
            "heading": "Overview",
            "body": (
                "Teams should remember that automated cloud compliance continuously verifies encryption access controls and audit logging. "
                "This helps engineering leaders maintain consistent security posture."
            ),
        }
    ]
    res = evaluate_content_gates(
        copied_sections, brief_json, existing_site_texts=[], competitor_texts=competitor_texts
    )
    assert res["gates"]["competitor_copy_check"]["passed"] is False
    assert len(res["gates"]["competitor_copy_check"]["copied_runs"]) >= 1


@pytest.mark.asyncio
async def test_internal_linking_favours_orphans_and_skips_noindex_and_broken(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    with LocalFixtureServer(TARGET_PAGES) as srv:
        test_settings = Settings(
            test_allowlist_enabled=True,
            test_allowlist_hosts=[f"127.0.0.1:{srv.port}"],
        )
        app.dependency_overrides[get_settings] = lambda: test_settings
        session_factory = async_sessionmaker(
            bind=db_session.bind, class_=AsyncSession, expire_on_commit=False
        )
        app.dependency_overrides[get_session_factory] = lambda: session_factory

        reg = await client.post(
            "/api/v1/auth/register",
            json={"email": "linker@example.com", "password": "StrongPass123!"},
        )
        csrf = reg.json()["csrf_token"]
        proj = await client.post(
            "/api/v1/projects",
            json={"name": "Link Project"},
            headers={"X-CSRF-Token": csrf},
        )
        site = await client.post(
            f"/api/v1/projects/{proj.json()['id']}/sites",
            json={"base_url": srv.base_url, "site_role": "target", "crawl_authorized": True},
            headers={"X-CSRF-Token": csrf},
        )
        crawl = await client.post(
            f"/api/v1/sites/{site.json()['id']}/crawls",
            json={"max_pages": 30, "max_depth": 4, "rate_limit_rps": 20.0},
            headers={"X-CSRF-Token": csrf},
        )
        crawl_id = crawl.json()["id"]

        link_resp = await client.post(
            f"/api/v1/crawls/{crawl_id}/internal-links",
            headers={"X-CSRF-Token": csrf},
        )
        assert link_resp.status_code == 200
        suggestions = link_resp.json()
        assert len(suggestions) >= 1

        target_urls = {s["target_url"] for s in suggestions}
        # Orphan page should be suggested
        assert f"{srv.base_url}/orphan-page" in target_urls
        # Noindex and 404 pages must never be suggested
        assert f"{srv.base_url}/blog/thin-post" not in target_urls
        assert f"{srv.base_url}/broken-link" not in target_urls
        # Existing link (/ -> /features) must not be duplicated
        assert not any(
            s["source_url"] == f"{srv.base_url}/" and s["target_url"] == f"{srv.base_url}/features"
            for s in suggestions
        )
