import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.deps import get_session_factory
from app.config import Settings, get_settings
from app.main import app
from app.models.crawl import CrawlJob, Page
from app.services.auditor import run_technical_audit
from tests.fixtures.fixture_sites import LocalFixtureServer, TARGET_PAGES


PLANTED_TARGET_CHECK_IDS = {
    "BROKEN_INTERNAL_LINK",
    "REDIRECT_CHAIN_OR_LOOP",
    "TITLE_TOO_SHORT",
    "META_DESC_MISSING",
    "H1_MULTIPLE",
    "HEADING_SKIPPED_LEVEL",
    "IMAGE_MISSING_ALT",
    "ACCIDENTAL_NOINDEX",
    "ORPHAN_PAGE",
    "THIN_CONTENT",
    "SITEMAP_MISMATCH",
}


@pytest.mark.asyncio
async def test_technical_audit_detects_all_planted_issues_and_verifies_fixes(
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
            json={"email": "auditor@example.com", "password": "StrongPass123!"},
        )
        csrf = reg.json()["csrf_token"]

        proj = await client.post(
            "/api/v1/projects",
            json={"name": "Audit Target"},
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
            json={"max_pages": 50, "max_depth": 4, "rate_limit_rps": 20.0},
            headers={"X-CSRF-Token": csrf},
        )
        crawl_id = crawl.json()["id"]

        audit_resp = await client.post(
            f"/api/v1/crawls/{crawl_id}/audit",
            headers={"X-CSRF-Token": csrf},
        )
        assert audit_resp.status_code == 200
        data = audit_resp.json()
        assert 0.0 <= data["health_score"] < 100.0
        detected_ids = {i["check_id"] for i in data["issues"]}

        # Recall against planted issues must be 100%
        matched = PLANTED_TARGET_CHECK_IDS & detected_ids
        recall = len(matched) / len(PLANTED_TARGET_CHECK_IDS)
        assert recall == 1.0, f"Missing planted checks: {PLANTED_TARGET_CHECK_IDS - detected_ids}"

        # Every issue has factor_breakdown and priority_score
        for issue in data["issues"]:
            assert "business_impact" in issue["factor_breakdown"]
            assert issue["priority_band"] in {"Critical", "High", "Medium", "Low"}

        # Mark one issue (IMAGE_MISSING_ALT) as fixed, then run a clean second crawl
        img_issue = next(i for i in data["issues"] if i["check_id"] == "IMAGE_MISSING_ALT")
        patch_resp = await client.patch(
            f"/api/v1/issues/{img_issue['id']}",
            json={"status": "fixed"},
            headers={"X-CSRF-Token": csrf},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["status"] == "fixed"

        # Simulate a clean re-crawl on the same site (all images now have alt text)
        clean_job = CrawlJob(site_id=site.json()["id"] if isinstance(site.json()["id"], bytes) else __import__("uuid").UUID(site_id), status="completed", pages_crawled=1)
        db_session.add(clean_job)
        await db_session.flush()
        db_session.add(
            Page(
                crawl_job_id=clean_job.id,
                site_id=clean_job.site_id,
                url=f"{srv.base_url}/",
                final_url=f"{srv.base_url}/",
                status_code=200,
                title="Acme Cloud Security Platform - Home",
                meta_description="Acme helps engineering teams automate cloud security posture and compliance monitoring.",
                headings={"h1": ["Cloud Security"]},
                word_count=350,
                main_text="word " * 350,
                response_time_ms=50.0,
                depth=0,
            )
        )
        await db_session.commit()

        await run_technical_audit(clean_job.id, db_session)

        # Previous IMAGE_MISSING_ALT issue should now be verified_fixed
        history = await client.get(f"/api/v1/sites/{site_id}/history")
        assert history.status_code == 200
        assert any(h["verified_fixed_count"] >= 1 for h in history.json())


@pytest.mark.asyncio
async def test_sitewide_noindex_is_always_critical(db_session: AsyncSession) -> None:
    from app.models.project import Project, Site
    from app.models.user import User
    from app.security.passwords import hash_password

    u = User(email="sw@example.com", password_hash=hash_password("StrongPass123!"))
    db_session.add(u)
    await db_session.flush()
    p = Project(owner_id=u.id, name="Sitewide Test")
    db_session.add(p)
    await db_session.flush()
    s = Site(project_id=p.id, base_url="https://sw.example.com", domain="sw.example.com", crawl_authorized=True)
    db_session.add(s)
    await db_session.flush()
    job = CrawlJob(site_id=s.id, status="completed", pages_crawled=2)
    db_session.add(job)
    await db_session.flush()
    for path in ["/", "/legal"]:
        db_session.add(
            Page(
                crawl_job_id=job.id,
                site_id=s.id,
                url=f"https://sw.example.com{path}",
                final_url=f"https://sw.example.com{path}",
                status_code=200,
                robots_meta="noindex, nofollow",
                title="Valid Title Length Here",
                meta_description="Valid meta description length that is over fifty characters long for testing.",
                headings={"h1": ["Heading"]},
                word_count=300,
                main_text="text " * 300,
                response_time_ms=100.0,
            )
        )
    await db_session.commit()

    issues, _ = await run_technical_audit(job.id, db_session)
    sitewide = next(i for i in issues if i.check_id == "SITEWIDE_NOINDEX")
    assert sitewide.priority_band == "Critical"
    assert sitewide.priority_score >= 85.0
