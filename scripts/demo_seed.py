"""End-to-end demo script: crawls local fixture sites, runs audit, keywords, gap analysis, and exports sample reports."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from app.config import Settings
from app.db import Base, create_engine_from_url
from app.models.crawl import CrawlJob
from app.models.project import Project, Site
from app.models.user import User
from app.security.passwords import hash_password
from app.services.auditor import run_technical_audit
from app.services.crawler import run_crawl_job
from app.services.gap_analysis import run_gap_analysis
from app.services.reports import export_project_html, export_project_pdf
from tests.fixtures.fixture_sites import COMPETITOR_PAGES, LocalFixtureServer, TARGET_PAGES


async def main() -> None:
    db_path = Path("docs/demo_seed.db")
    if db_path.exists():
        db_path.unlink()
    engine = create_engine_from_url(f"sqlite+aiosqlite:///{db_path}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    with LocalFixtureServer(TARGET_PAGES) as target_srv, LocalFixtureServer(COMPETITOR_PAGES) as comp_srv:
        settings = Settings(
            test_allowlist_enabled=True,
            test_allowlist_hosts=[f"127.0.0.1:{target_srv.port}", f"127.0.0.1:{comp_srv.port}"],
        )
        async with session_factory() as db:
            user = User(email="demo@example.com", password_hash=hash_password("DemoStrongPass123!"), role="admin")
            db.add(user)
            await db.flush()
            project = Project(owner_id=user.id, name="Acme Cloud Security Demo")
            db.add(project)
            await db.flush()
            t_site = Site(project_id=project.id, base_url=target_srv.base_url, domain="127.0.0.1", site_role="target", crawl_authorized=True)
            c_site = Site(project_id=project.id, base_url=comp_srv.base_url, domain="127.0.0.1", site_role="competitor", crawl_authorized=False)
            db.add_all([t_site, c_site])
            await db.flush()
            t_job = CrawlJob(site_id=t_site.id, status="queued", max_pages=50, max_depth=4, rate_limit_rps=20.0)
            c_job = CrawlJob(site_id=c_site.id, status="queued", max_pages=50, max_depth=4, rate_limit_rps=20.0)
            db.add_all([t_job, c_job])
            await db.commit()

            await run_crawl_job(t_job.id, session_factory, settings)
            await run_crawl_job(c_job.id, session_factory, settings)

            issues, health = await run_technical_audit(t_job.id, db)
            gaps, recs = await run_gap_analysis(
                project.id, t_job.id, c_job.id, db, extra_brand_terms=["acme", "competitorcloud"]
            )

            html_report = export_project_html(project, issues, [], gaps, recs, health)
            pdf_report = export_project_pdf(project, issues, [], gaps, recs, health)

            Path("docs/sample-audit-report.html").write_text(html_report, encoding="utf-8")
            Path("docs/sample-audit-report.pdf").write_bytes(pdf_report)
            print(f"Demo complete: health={health}/100, issues={len(issues)}, gaps={len(gaps)}, recs={len(recs)}")

    await engine.dispose()
    if db_path.exists():
        db_path.unlink()


if __name__ == "__main__":
    asyncio.run(main())
