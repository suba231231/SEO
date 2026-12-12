import pytest
from httpx import AsyncClient

from app.api.deps import get_session_factory
from app.config import Settings, get_settings
from app.main import app
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from tests.fixtures.fixture_sites import LocalFixtureServer, TARGET_PAGES


@pytest.mark.asyncio
async def test_keyword_extract_csv_import_and_clustering_flow(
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
            json={"email": "kw@example.com", "password": "StrongPass123!"},
        )
        csrf = reg.json()["csrf_token"]
        proj = await client.post(
            "/api/v1/projects",
            json={"name": "KW Project"},
            headers={"X-CSRF-Token": csrf},
        )
        project_id = proj.json()["id"]
        site = await client.post(
            f"/api/v1/projects/{project_id}/sites",
            json={"base_url": srv.base_url, "site_role": "target", "crawl_authorized": True},
            headers={"X-CSRF-Token": csrf},
        )
        site_id = site.json()["id"]
        crawl = await client.post(
            f"/api/v1/sites/{site_id}/crawls",
            json={"max_pages": 30, "max_depth": 3, "rate_limit_rps": 20.0},
            headers={"X-CSRF-Token": csrf},
        )
        crawl_id = crawl.json()["id"]

        # Extract keywords from crawl + seeds
        ext_resp = await client.post(
            f"/api/v1/projects/{project_id}/keywords/extract",
            json={
                "crawl_job_id": crawl_id,
                "seed_keywords": ["cloud security pricing", "how to automate compliance", "quantum banana"],
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert ext_resp.status_code == 200
        kws = ext_resp.json()
        assert len(kws) >= 5
        # Without CSV, impressions must be None and display "not available"
        seed_kw = next(k for k in kws if k["phrase"] == "cloud security pricing")
        assert seed_kw["impressions"] is None
        assert seed_kw["impressions_display"] == "not available"
        assert seed_kw["intent"] == "transactional"

        # Import GSC-style CSV
        csv_content = "Query,Clicks,Impressions\ncloud security posture,45,1200\nbest cspm tools,20,800\n"
        csv_resp = await client.post(
            f"/api/v1/projects/{project_id}/keywords/import-csv",
            files={"file": ("gsc.csv", csv_content.encode("utf-8"), "text/csv")},
            headers={"X-CSRF-Token": csrf},
        )
        assert csv_resp.status_code == 200
        imported = {k["phrase"]: k for k in csv_resp.json()}
        assert imported["best cspm tools"]["impressions"] == 800
        assert imported["best cspm tools"]["intent"] == "commercial"

        # Cluster keywords
        cluster_resp = await client.post(
            f"/api/v1/projects/{project_id}/keywords/cluster",
            json={"similarity_threshold": 0.30},
            headers={"X-CSRF-Token": csrf},
        )
        assert cluster_resp.status_code == 200
        clusters = cluster_resp.json()
        assert len(clusters) >= 1
        assert any(c["is_outlier_bucket"] for c in clusters)
