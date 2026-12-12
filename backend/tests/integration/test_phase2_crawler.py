import uuid
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.deps import get_session_factory
from app.config import Settings, get_settings
from app.main import app
from app.models.crawl import CrawlJob, Page
from app.services.crawler import is_crawl_trap, normalize_url, run_crawl_job
from tests.fixtures.fixture_sites import LocalFixtureServer, TARGET_PAGES


def test_url_normalization_and_crawl_trap_detection() -> None:
    assert (
        normalize_url("HTTPS://Example.COM:443/blog/?utm_source=x&b=2&a=1#sec")
        == "https://example.com/blog?a=1&b=2"
    )
    assert normalize_url("mailto:test@example.com") is None
    assert is_crawl_trap("https://example.com/calendar/2026/01") is True
    assert is_crawl_trap("https://example.com/a/b/a/c/a/d") is True
    assert is_crawl_trap("https://example.com/features") is False


@pytest.mark.asyncio
async def test_crawl_fixture_site_end_to_end(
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
            json={"email": "crawler@example.com", "password": "StrongPass123!"},
        )
        csrf = reg.json()["csrf_token"]

        proj = await client.post(
            "/api/v1/projects",
            json={"name": "Fixture Target"},
            headers={"X-CSRF-Token": csrf},
        )
        project_id = proj.json()["id"]

        site = await client.post(
            f"/api/v1/projects/{project_id}/sites",
            json={
                "base_url": srv.base_url,
                "site_role": "target",
                "crawl_authorized": True,
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert site.status_code == 201
        site_id = site.json()["id"]

        crawl_resp = await client.post(
            f"/api/v1/sites/{site_id}/crawls",
            json={"max_pages": 50, "max_depth": 4, "rate_limit_rps": 20.0},
            headers={"X-CSRF-Token": csrf},
        )
        assert crawl_resp.status_code == 202
        crawl_id = crawl_resp.json()["id"]

        # Verify crawl completed and pages were extracted
        job_resp = await client.get(f"/api/v1/crawls/{crawl_id}")
        assert job_resp.status_code == 200
        assert job_resp.json()["status"] == "completed"
        assert job_resp.json()["pages_crawled"] >= 6

        pages_resp = await client.get(f"/api/v1/crawls/{crawl_id}/pages")
        assert pages_resp.status_code == 200
        pages = {p["url"]: p for p in pages_resp.json()}

        # Respects robots.txt disallow
        assert f"{srv.base_url}/blocked-by-robots" not in pages
        # Skips calendar crawl trap
        assert f"{srv.base_url}/calendar/2026/01/01/page/101" not in pages
        # Orphan page from sitemap is crawled and flagged as orphan
        orphan = pages[f"{srv.base_url}/orphan-page"]
        assert orphan["in_sitemap"] is True
        assert orphan["is_orphan"] is True
        # Redirect chain recorded
        redir = pages[f"{srv.base_url}/redirect-one"]
        assert redir["final_url"] == f"{srv.base_url}/redirect-two"
        assert len(redir["redirect_chain"]) == 1

        # Verify cancellation endpoint works on a queued job
        job2 = CrawlJob(
            site_id=uuid.UUID(site_id),
            status="queued",
            max_pages=10,
            max_depth=2,
            rate_limit_rps=10.0,
        )
        db_session.add(job2)
        await db_session.commit()
        cancel_resp = await client.post(
            f"/api/v1/crawls/{job2.id}/cancel",
            headers={"X-CSRF-Token": csrf},
        )
        assert cancel_resp.status_code == 200
        assert cancel_resp.json()["status"] == "cancelled"
        # Running a cancelled job exits immediately without crawling
        await run_crawl_job(job2.id, session_factory, test_settings)
        crawled_for_cancelled = (
            await db_session.execute(select(Page).where(Page.crawl_job_id == job2.id))
        ).scalars().all()
        assert crawled_for_cancelled == []
