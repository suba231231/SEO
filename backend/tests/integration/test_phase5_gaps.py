import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.deps import get_session_factory
from app.config import Settings, get_settings
from app.main import app
from tests.fixtures.fixture_sites import COMPETITOR_PAGES, LocalFixtureServer, TARGET_PAGES


@pytest.mark.asyncio
async def test_competitor_gap_analysis_detects_planted_gaps_by_intent(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    with LocalFixtureServer(TARGET_PAGES) as target_srv, LocalFixtureServer(COMPETITOR_PAGES) as comp_srv:
        test_settings = Settings(
            test_allowlist_enabled=True,
            test_allowlist_hosts=[
                f"127.0.0.1:{target_srv.port}",
                f"127.0.0.1:{comp_srv.port}",
            ],
        )
        app.dependency_overrides[get_settings] = lambda: test_settings
        session_factory = async_sessionmaker(
            bind=db_session.bind, class_=AsyncSession, expire_on_commit=False
        )
        app.dependency_overrides[get_session_factory] = lambda: session_factory

        reg = await client.post(
            "/api/v1/auth/register",
            json={"email": "gap@example.com", "password": "StrongPass123!"},
        )
        csrf = reg.json()["csrf_token"]

        proj = await client.post(
            "/api/v1/projects",
            json={"name": "Gap Project"},
            headers={"X-CSRF-Token": csrf},
        )
        project_id = proj.json()["id"]

        t_site = await client.post(
            f"/api/v1/projects/{project_id}/sites",
            json={"base_url": target_srv.base_url, "site_role": "target", "crawl_authorized": True},
            headers={"X-CSRF-Token": csrf},
        )
        c_site = await client.post(
            f"/api/v1/projects/{project_id}/sites",
            json={"base_url": comp_srv.base_url, "site_role": "competitor", "crawl_authorized": False},
            headers={"X-CSRF-Token": csrf},
        )
        assert t_site.status_code == 201 and c_site.status_code == 201

        t_crawl = (
            await client.post(
                f"/api/v1/sites/{t_site.json()['id']}/crawls",
                json={"max_pages": 30, "max_depth": 4, "rate_limit_rps": 20.0},
                headers={"X-CSRF-Token": csrf},
            )
        ).json()["id"]
        c_crawl = (
            await client.post(
                f"/api/v1/sites/{c_site.json()['id']}/crawls",
                json={"max_pages": 30, "max_depth": 4, "rate_limit_rps": 20.0},
                headers={"X-CSRF-Token": csrf},
            )
        ).json()["id"]

        gap_resp = await client.post(
            f"/api/v1/projects/{project_id}/gaps/analyze",
            json={
                "target_crawl_id": t_crawl,
                "competitor_crawl_id": c_crawl,
                "gap_threshold": 0.15,
                "brand_terms": ["acme", "competitorcloud"],
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert gap_resp.status_code == 200
        body = gap_resp.json()
        assert "not actual search engine rankings" in body["disclaimer"].lower()

        gaps_by_intent = body["gaps_by_intent"]
        assert "informational" in gaps_by_intent
        assert "commercial" in gaps_by_intent

        all_gaps = [g for group in gaps_by_intent.values() for g in group]
        by_topic = {g["topic"]: g for g in all_gaps}

        # Planted Missing informational topic
        assert "kubernetes runtime security guide" in by_topic
        assert by_topic["kubernetes runtime security guide"]["classification"] == "Missing"
        assert by_topic["kubernetes runtime security guide"]["target_evidence_url"] == "none"

        # Planted Missing commercial topic
        assert "best cspm tools comparison" in by_topic
        assert by_topic["best cspm tools comparison"]["classification"] == "Missing"
        assert by_topic["best cspm tools comparison"]["intent"] == "commercial"

        # Planted Weak informational topic (target has thin orphan page, competitor has 500+ word guide)
        assert "cloud compliance guide" in by_topic
        assert by_topic["cloud compliance guide"]["classification"] in {"Weak", "Missing"}

        # Check recommendations enforce new_page vs improve_existing and priority scoring
        recs = body["recommendations"]
        assert len(recs) >= 2
        for rec in recs:
            if rec["target_evidence_url"] == "none":
                assert rec["action_type"] == "new_page"
            else:
                assert rec["action_type"] == "improve_existing"
            assert "business_impact" in rec["factor_breakdown"]
            assert rec["competitor_evidence_url"] != "none"
