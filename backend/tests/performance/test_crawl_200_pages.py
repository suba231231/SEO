import time
import tracemalloc
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.models.crawl import CrawlJob
from app.models.project import Project, Site
from app.models.user import User
from app.security.passwords import hash_password
from app.services.crawler import run_crawl_job
from tests.fixtures.fixture_sites import LocalFixtureServer


@pytest.mark.asyncio
async def test_performance_crawl_200_local_pages(db_session: AsyncSession) -> None:
    routes: dict[str, tuple[int, str, dict[str, str]]] = {}
    links_html = " ".join(f'<a href="/p-{i}">Page {i}</a>' for i in range(1, 200))
    routes["/"] = (
        200,
        f"<html><head><title>Hub</title></head><body><h1>Hub</h1>{links_html}</body></html>",
        {"Content-Type": "text/html; charset=utf-8"},
    )
    for i in range(1, 200):
        routes[f"/p-{i}"] = (
            200,
            f"<html><head><title>Page {i} Security Guide</title>"
            f'<meta name="description" content="Detailed description for page {i} covering cloud security."/>'
            f"</head><body><h1>Page {i}</h1><p>Content for page {i} with practical cloud security steps.</p></body></html>",
            {"Content-Type": "text/html; charset=utf-8"},
        )

    with LocalFixtureServer(routes) as srv:
        settings = Settings(
            test_allowlist_enabled=True,
            test_allowlist_hosts=[f"127.0.0.1:{srv.port}"],
        )
        session_factory = async_sessionmaker(
            bind=db_session.bind, class_=AsyncSession, expire_on_commit=False
        )
        u = User(email="perf@example.com", password_hash=hash_password("StrongPass123!"))
        db_session.add(u)
        await db_session.flush()
        p = Project(owner_id=u.id, name="Perf 200")
        db_session.add(p)
        await db_session.flush()
        s = Site(project_id=p.id, base_url=srv.base_url, domain="127.0.0.1", crawl_authorized=True)
        db_session.add(s)
        await db_session.flush()
        job = CrawlJob(site_id=s.id, status="queued", max_pages=200, max_depth=3, rate_limit_rps=1000.0)
        db_session.add(job)
        await db_session.commit()

        tracemalloc.start()
        t0 = time.perf_counter()
        await run_crawl_job(job.id, session_factory, settings)
        elapsed = time.perf_counter() - t0
        _current, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        await db_session.refresh(job)
        peak_mb = peak_bytes / (1024 * 1024)
        print(f"\n[PERF] Crawled {job.pages_crawled} pages in {elapsed:.2f}s | Peak traced memory: {peak_mb:.2f} MB")
        assert job.status == "completed"
        assert job.pages_crawled == 200
