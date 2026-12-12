from collections import defaultdict
from dataclasses import dataclass
from typing import Any
import uuid
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.crawl import CrawlJob, Image, Link, Page
from app.models.issue import Issue
from app.models.project import Project, Site
from app.services.scoring import (
    compute_priority_score,
    compute_site_health_score,
    estimate_page_value,
)


@dataclass
class AuditGuidelines:
    """Configurable technical SEO guidelines (not search engine rules)."""
    title_min_len: int = 20
    title_max_len: int = 60
    meta_desc_min_len: int = 50
    meta_desc_max_len: int = 160
    max_click_depth: int = 3
    thin_content_words: int = 250
    near_duplicate_jaccard: float = 0.85
    slow_response_ms: float = 1500.0


def _shingle_jaccard(text_a: str, text_b: str, k: int = 5) -> float:
    tokens_a = text_a.lower().split()
    tokens_b = text_b.lower().split()
    if len(tokens_a) < k or len(tokens_b) < k:
        return 0.0
    shingles_a = {tuple(tokens_a[i : i + k]) for i in range(len(tokens_a) - k + 1)}
    shingles_b = {tuple(tokens_b[i : i + k]) for i in range(len(tokens_b) - k + 1)}
    if not shingles_a or not shingles_b:
        return 0.0
    return len(shingles_a & shingles_b) / len(shingles_a | shingles_b)


def _has_noindex(page: Page) -> bool:
    meta = (page.robots_meta or "").lower()
    xrob = (page.x_robots_tag or "").lower()
    return "noindex" in meta or "noindex" in xrob


async def run_technical_audit(
    crawl_job_id: uuid.UUID,
    db: AsyncSession,
    guidelines: AuditGuidelines | None = None,
) -> tuple[list[Issue], float]:
    cfg = guidelines or AuditGuidelines()
    job = (
        await db.execute(select(CrawlJob).where(CrawlJob.id == crawl_job_id))
    ).scalar_one()
    site = (
        await db.execute(select(Site).where(Site.id == job.site_id))
    ).scalar_one()
    project = (
        await db.execute(select(Project).where(Project.id == site.project_id))
    ).scalar_one()

    pages = (
        await db.execute(select(Page).where(Page.crawl_job_id == job.id))
    ).scalars().all()
    links = (
        await db.execute(select(Link).where(Link.crawl_job_id == job.id))
    ).scalars().all()
    page_ids = [p.id for p in pages]
    images = (
        (await db.execute(select(Image).where(Image.page_id.in_(page_ids)))).scalars().all()
        if page_ids
        else []
    )

    # Clear any previous audit issues for this specific crawl_job_id (idempotent re-audit)
    await db.execute(delete(Issue).where(Issue.crawl_job_id == job.id))

    pages_by_id = {p.id: p for p in pages}
    pages_by_url = {p.url: p for p in pages}
    ok_pages = [p for p in pages if p.status_code == 200]
    total_ok = max(len(ok_pages), 1)

    findings: list[dict[str, Any]] = []

    def add_finding(
        *,
        check_id: str,
        title: str,
        severity: str,
        affected_urls: list[str],
        evidence: dict[str, Any],
        why_it_matters: str,
        how_to_fix: str,
        ease: float,
        confidence: float = 0.95,
        is_sitewide_block: bool = False,
    ) -> None:
        unique_urls = sorted(set(affected_urls))
        if not unique_urls:
            return
        findings.append(
            {
                "check_id": check_id,
                "title": title,
                "severity": severity,
                "affected_urls": unique_urls,
                "evidence": evidence,
                "why_it_matters": why_it_matters,
                "how_to_fix": how_to_fix,
                "ease": ease,
                "confidence": confidence,
                "is_sitewide_block": is_sitewide_block,
            }
        )

    # 1. Broken internal links & 4xx/5xx pages
    broken_internal_urls: list[str] = []
    broken_internal_evidence: list[dict[str, Any]] = []
    for p in pages:
        if p.status_code >= 400 or p.status_code == 0:
            broken_internal_urls.append(p.url)
            broken_internal_evidence.append({"url": p.url, "status_code": p.status_code, "error": p.error})
    for lnk in links:
        if lnk.is_internal and lnk.status_code and lnk.status_code >= 400:
            src = pages_by_id.get(lnk.source_page_id)
            broken_internal_urls.append(lnk.target_url)
            broken_internal_evidence.append(
                {"source": src.url if src else None, "target": lnk.target_url, "status_code": lnk.status_code}
            )
    add_finding(
        check_id="BROKEN_INTERNAL_LINK",
        title="Broken internal pages or links (4xx/5xx)",
        severity="high",
        affected_urls=broken_internal_urls,
        evidence={"samples": broken_internal_evidence[:20]},
        why_it_matters="Broken internal links waste crawl budget, break user journeys, and leak internal link equity.",
        how_to_fix="Update internal links to point to live 200 URLs or configure 301 redirects for moved resources.",
        ease=0.80,
    )

    # 2. Broken external links (when status_code was recorded)
    broken_ext = [l for l in links if not l.is_internal and l.status_code and l.status_code >= 400]
    add_finding(
        check_id="BROKEN_EXTERNAL_LINK",
        title="Broken external links",
        severity="low",
        affected_urls=[pages_by_id[l.source_page_id].url for l in broken_ext if l.source_page_id in pages_by_id],
        evidence={"targets": [{"target": l.target_url, "status": l.status_code} for l in broken_ext[:20]]},
        why_it_matters="Outbound links to dead pages degrade user trust and content quality.",
        how_to_fix="Replace or remove broken outbound references.",
        ease=0.85,
    )

    # 3. Redirect chains & loops
    redir_pages = [p for p in pages if len(p.redirect_chain or []) >= 1]
    add_finding(
        check_id="REDIRECT_CHAIN_OR_LOOP",
        title="Internal URLs resolving through redirects",
        severity="medium",
        affected_urls=[p.url for p in redir_pages],
        evidence={"chains": [{"url": p.url, "final_url": p.final_url, "hops": len(p.redirect_chain)} for p in redir_pages[:20]]},
        why_it_matters="Redirect chains add latency and dilute crawl efficiency.",
        how_to_fix="Update internal links and sitemaps to point directly to the final canonical 200 URL.",
        ease=0.80,
    )

    # 4. Title checks (missing, duplicate, too long, too short)
    missing_title = [p.url for p in ok_pages if not (p.title or "").strip()]
    add_finding(
        check_id="TITLE_MISSING",
        title="Missing <title> tag",
        severity="high",
        affected_urls=missing_title,
        evidence={"count": len(missing_title)},
        why_it_matters="Title tags are a primary relevance signal for search engines and determine click-through rates in results.",
        how_to_fix="Add a unique, descriptive <title> tag to every indexable page.",
        ease=0.90,
    )
    title_groups: dict[str, list[str]] = defaultdict(list)
    for p in ok_pages:
        if p.title and p.title.strip():
            title_groups[p.title.strip().lower()].append(p.url)
    dup_titles = [u for urls in title_groups.values() if len(urls) > 1 for u in urls]
    add_finding(
        check_id="TITLE_DUPLICATE",
        title="Duplicate <title> tags across pages",
        severity="medium",
        affected_urls=dup_titles,
        evidence={"duplicate_groups": {t: u for t, u in title_groups.items() if len(u) > 1}},
        why_it_matters="Duplicate titles make it harder for search engines and users to distinguish between pages.",
        how_to_fix="Write distinct, page-specific titles reflecting each page's primary topic.",
        ease=0.85,
    )
    long_titles = [p for p in ok_pages if p.title and len(p.title.strip()) > cfg.title_max_len]
    add_finding(
        check_id="TITLE_TOO_LONG",
        title=f"Title exceeds guideline ({cfg.title_max_len} chars)",
        severity="low",
        affected_urls=[p.url for p in long_titles],
        evidence={"guideline_max": cfg.title_max_len, "samples": [{"url": p.url, "len": len(p.title or "")} for p in long_titles[:15]]},
        why_it_matters="Overly long titles may be truncated in search result snippets (configurable display guideline).",
        how_to_fix="Keep key terms near the front and tighten titles to ~50-60 characters where practical.",
        ease=0.90,
        confidence=0.80,
    )
    short_titles = [p for p in ok_pages if p.title and 0 < len(p.title.strip()) < cfg.title_min_len]
    add_finding(
        check_id="TITLE_TOO_SHORT",
        title=f"Title shorter than guideline ({cfg.title_min_len} chars)",
        severity="low",
        affected_urls=[p.url for p in short_titles],
        evidence={"guideline_min": cfg.title_min_len, "samples": [{"url": p.url, "title": p.title} for p in short_titles[:15]]},
        why_it_matters="Very short titles often miss descriptive context and target keywords (configurable guideline).",
        how_to_fix="Expand the title to clearly describe the page topic and value proposition.",
        ease=0.90,
        confidence=0.80,
    )

    # 5. Meta description checks
    missing_desc = [p.url for p in ok_pages if not (p.meta_description or "").strip()]
    add_finding(
        check_id="META_DESC_MISSING",
        title="Missing meta description",
        severity="medium",
        affected_urls=missing_desc,
        evidence={"count": len(missing_desc)},
        why_it_matters="Meta descriptions shape search snippets and strongly influence organic click-through rate.",
        how_to_fix="Add a concise, compelling meta description summarizing each page.",
        ease=0.90,
    )
    desc_groups: dict[str, list[str]] = defaultdict(list)
    for p in ok_pages:
        if p.meta_description and p.meta_description.strip():
            desc_groups[p.meta_description.strip().lower()].append(p.url)
    dup_descs = [u for urls in desc_groups.values() if len(urls) > 1 for u in urls]
    add_finding(
        check_id="META_DESC_DUPLICATE",
        title="Duplicate meta descriptions",
        severity="low",
        affected_urls=dup_descs,
        evidence={"count": len(dup_descs)},
        why_it_matters="Unique meta descriptions improve snippet relevance for each distinct page.",
        how_to_fix="Author unique meta descriptions for each indexable URL.",
        ease=0.85,
    )
    long_descs = [p for p in ok_pages if p.meta_description and len(p.meta_description.strip()) > cfg.meta_desc_max_len]
    add_finding(
        check_id="META_DESC_TOO_LONG",
        title=f"Meta description exceeds guideline ({cfg.meta_desc_max_len} chars)",
        severity="low",
        affected_urls=[p.url for p in long_descs],
        evidence={"guideline_max": cfg.meta_desc_max_len},
        why_it_matters="Long descriptions may be truncated in search snippets (configurable guideline).",
        how_to_fix="Trim meta descriptions to ~120-155 characters.",
        ease=0.90,
        confidence=0.80,
    )
    short_descs = [p for p in ok_pages if p.meta_description and 0 < len(p.meta_description.strip()) < cfg.meta_desc_min_len]
    add_finding(
        check_id="META_DESC_TOO_SHORT",
        title=f"Meta description shorter than guideline ({cfg.meta_desc_min_len} chars)",
        severity="low",
        affected_urls=[p.url for p in short_descs],
        evidence={"guideline_min": cfg.meta_desc_min_len},
        why_it_matters="Very short descriptions miss an opportunity to communicate page value (configurable guideline).",
        how_to_fix="Expand the meta description to summarize the page clearly.",
        ease=0.90,
        confidence=0.80,
    )

    # 6. Heading checks
    missing_h1 = [p.url for p in ok_pages if not (p.headings or {}).get("h1")]
    add_finding(
        check_id="H1_MISSING",
        title="Missing H1 heading",
        severity="medium",
        affected_urls=missing_h1,
        evidence={"count": len(missing_h1)},
        why_it_matters="A clear H1 establishes the primary topic of the page for users and screen readers.",
        how_to_fix="Add a single descriptive H1 heading at the top of the main content.",
        ease=0.85,
        confidence=0.85,
    )
    multi_h1 = [p.url for p in ok_pages if len((p.headings or {}).get("h1", [])) > 1]
    add_finding(
        check_id="H1_MULTIPLE",
        title="Multiple H1 headings on page",
        severity="low",
        affected_urls=multi_h1,
        evidence={"samples": [{"url": p.url, "h1": (p.headings or {}).get("h1", [])} for p in ok_pages if len((p.headings or {}).get("h1", [])) > 1][:10]},
        why_it_matters="Using one primary H1 per page is a clarity and accessibility guideline (not a strict search engine rule).",
        how_to_fix="Keep one primary H1 and demote secondary headings to H2.",
        ease=0.85,
        confidence=0.80,
    )
    skipped_heading_urls: list[str] = []
    for p in ok_pages:
        present = [lvl for lvl in range(1, 7) if (p.headings or {}).get(f"h{lvl}")]
        if any(present[i + 1] - present[i] > 1 for i in range(len(present) - 1)):
            skipped_heading_urls.append(p.url)
    add_finding(
        check_id="HEADING_SKIPPED_LEVEL",
        title="Skipped heading hierarchy level",
        severity="low",
        affected_urls=skipped_heading_urls,
        evidence={"count": len(skipped_heading_urls)},
        why_it_matters="Sequential heading levels (H1 -> H2 -> H3) improve document structure and accessibility.",
        how_to_fix="Adjust heading levels so subheadings do not skip intermediate levels.",
        ease=0.80,
        confidence=0.80,
    )

    # 7. Missing image alt text
    missing_alt_pages = sorted(
        {pages_by_id[img.page_id].url for img in images if not img.has_alt and img.page_id in pages_by_id}
    )
    add_finding(
        check_id="IMAGE_MISSING_ALT",
        title="Images missing alt text",
        severity="medium",
        affected_urls=missing_alt_pages,
        evidence={"missing_alt_images": sum(1 for img in images if not img.has_alt)},
        why_it_matters="Alt attributes are essential for screen-reader accessibility and image search context.",
        how_to_fix="Add concise, descriptive alt text to informative images (or alt=\"\" for purely decorative images).",
        ease=0.85,
    )

    # 8. Canonical conflicts
    canon_conflicts = [
        p for p in ok_pages if p.canonical_url and p.canonical_url != p.final_url
    ]
    add_finding(
        check_id="CANONICAL_CONFLICT",
        title="Canonical URL differs from crawled URL",
        severity="high",
        affected_urls=[p.url for p in canon_conflicts],
        evidence={"conflicts": [{"url": p.url, "canonical": p.canonical_url} for p in canon_conflicts[:20]]},
        why_it_matters="Conflicting canonicals can cause search engines to ignore or de-index the page.",
        how_to_fix="Ensure self-referencing canonicals on indexable pages or remove conflicting internal links.",
        ease=0.75,
    )

    # 9. Noindex (accidental vs sitewide)
    noindex_pages = [p for p in ok_pages if _has_noindex(p)]
    if ok_pages and len(noindex_pages) == len(ok_pages):
        add_finding(
            check_id="SITEWIDE_NOINDEX",
            title="Site-wide noindex detected across all crawled pages",
            severity="critical",
            affected_urls=[p.url for p in noindex_pages],
            evidence={"noindex_count": len(noindex_pages), "total_200_pages": len(ok_pages)},
            why_it_matters="A site-wide noindex directive removes the entire website from search engine indexes.",
            how_to_fix="Remove the noindex meta tag or X-Robots-Tag header from production templates immediately.",
            ease=0.95,
            is_sitewide_block=True,
        )
    elif noindex_pages:
        add_finding(
            check_id="ACCIDENTAL_NOINDEX",
            title="Pages marked noindex",
            severity="high",
            affected_urls=[p.url for p in noindex_pages],
            evidence={"urls": [p.url for p in noindex_pages[:20]]},
            why_it_matters="Pages with noindex will not appear in search results; verify this is intentional.",
            how_to_fix="Remove noindex from pages meant to rank, or exclude them from the XML sitemap.",
            ease=0.90,
        )

    # 10. Robots-blocked important pages (in sitemap or linked internally)
    blocked = set(job.blocked_urls or [])
    important_blocked = sorted(
        u for u in blocked if u in set(job.sitemap_urls or []) or any(l.target_url == u for l in links)
    )
    if important_blocked:
        is_sitewide = f"{site.base_url.rstrip('/')}/" in blocked or len(ok_pages) == 0
        add_finding(
            check_id="ROBOTS_BLOCKED_IMPORTANT",
            title="Important or linked pages blocked by robots.txt",
            severity="critical" if is_sitewide else "high",
            affected_urls=important_blocked,
            evidence={"blocked_urls": important_blocked[:20]},
            why_it_matters="Blocking linked or sitemap URLs in robots.txt prevents search engines from crawling them.",
            how_to_fix="Update robots.txt Disallow rules to allow crawling of important public pages.",
            ease=0.90,
            is_sitewide_block=is_sitewide,
        )

    # 11. Sitemap mismatches
    sitemap_set = set(job.sitemap_urls or [])
    if sitemap_set:
        missing_from_sitemap = [
            p.url for p in ok_pages if not _has_noindex(p) and p.url not in sitemap_set
        ]
        sitemap_non_200 = [
            u for u in sitemap_set if u in pages_by_url and pages_by_url[u].status_code != 200
        ]
        add_finding(
            check_id="SITEMAP_MISMATCH",
            title="XML sitemap mismatches",
            severity="medium",
            affected_urls=missing_from_sitemap + sitemap_non_200,
            evidence={
                "indexable_missing_from_sitemap": missing_from_sitemap[:20],
                "sitemap_non_200": sitemap_non_200[:20],
            },
            why_it_matters="Clean XML sitemaps help search engines discover canonical 200 URLs without wasting crawl budget.",
            how_to_fix="Include all canonical indexable 200 pages in sitemap.xml and remove redirects/404s.",
            ease=0.75,
        )

    # 12. Orphan pages
    orphan_urls = [p.url for p in ok_pages if p.is_orphan]
    add_finding(
        check_id="ORPHAN_PAGE",
        title="Orphan pages with zero incoming internal links",
        severity="medium",
        affected_urls=orphan_urls,
        evidence={"count": len(orphan_urls)},
        why_it_matters="Orphan pages receive no internal PageRank and are hard for users and crawlers to discover.",
        how_to_fix="Add contextual internal links from relevant hub or navigation pages.",
        ease=0.70,
    )

    # 13. Click depth > 3
    deep_urls = [p.url for p in ok_pages if p.depth > cfg.max_click_depth]
    add_finding(
        check_id="CLICK_DEPTH_HIGH",
        title=f"Pages deeper than {cfg.max_click_depth} clicks from homepage",
        severity="medium",
        affected_urls=deep_urls,
        evidence={"max_depth_guideline": cfg.max_click_depth, "urls": deep_urls[:20]},
        why_it_matters="Deeply buried pages receive less crawl frequency and weaker internal link authority.",
        how_to_fix="Surface important deep pages closer to the homepage or category hubs.",
        ease=0.55,
        confidence=0.80,
    )

    # 14. Thin content
    thin_pages = [p for p in ok_pages if p.word_count < cfg.thin_content_words]
    add_finding(
        check_id="THIN_CONTENT",
        title=f"Thin content (< {cfg.thin_content_words} words)",
        severity="medium",
        affected_urls=[p.url for p in thin_pages],
        evidence={"threshold_words": cfg.thin_content_words, "samples": [{"url": p.url, "words": p.word_count} for p in thin_pages[:20]]},
        why_it_matters="Pages with minimal substantive content rarely satisfy user intent or rank competitively.",
        how_to_fix="Expand with helpful depth, examples, and answers, or consolidate/noindex low-value pages.",
        ease=0.45,
        confidence=0.80,
    )

    # 15. Near-duplicate content
    dup_urls: set[str] = set()
    dup_pairs: list[dict[str, Any]] = []
    for i in range(len(ok_pages)):
        for j in range(i + 1, len(ok_pages)):
            a, b = ok_pages[i], ok_pages[j]
            if a.content_hash and a.content_hash == b.content_hash and a.word_count > 20:
                dup_urls.update([a.url, b.url])
                dup_pairs.append({"url_a": a.url, "url_b": b.url, "similarity": 1.0})
            elif a.word_count >= 50 and b.word_count >= 50:
                sim = _shingle_jaccard(a.main_text, b.main_text)
                if sim >= cfg.near_duplicate_jaccard:
                    dup_urls.update([a.url, b.url])
                    dup_pairs.append({"url_a": a.url, "url_b": b.url, "similarity": round(sim, 3)})
    add_finding(
        check_id="NEAR_DUPLICATE_CONTENT",
        title="Near-duplicate or duplicate page content",
        severity="medium",
        affected_urls=sorted(dup_urls),
        evidence={"pairs": dup_pairs[:15]},
        why_it_matters="Duplicate content splits ranking signals and can cause keyword cannibalisation.",
        how_to_fix="Consolidate overlapping pages with 301 redirects or differentiate each page's unique angle.",
        ease=0.40,
        confidence=0.85,
    )

    # 16. Slow responses
    slow_pages = [p for p in ok_pages if p.response_time_ms > cfg.slow_response_ms]
    add_finding(
        check_id="SLOW_RESPONSE",
        title=f"Slow server response (> {cfg.slow_response_ms} ms)",
        severity="medium",
        affected_urls=[p.url for p in slow_pages],
        evidence={"threshold_ms": cfg.slow_response_ms, "samples": [{"url": p.url, "ms": p.response_time_ms} for p in slow_pages[:20]]},
        why_it_matters="Slow server responses hurt Core Web Vitals, user experience, and crawl throughput.",
        how_to_fix="Enable page caching, optimize database queries, and compress responses.",
        ease=0.50,
    )

    # Check previous crawl's fixed issues for re-crawl verification
    prev_jobs = (
        await db.execute(
            select(CrawlJob)
            .where(CrawlJob.site_id == site.id, CrawlJob.id != job.id)
            .order_by(CrawlJob.created_at.desc())
        )
    ).scalars().all()
    detected_check_ids = {f["check_id"] for f in findings}
    if prev_jobs:
        prev_issues = (
            await db.execute(
                select(Issue).where(Issue.crawl_job_id == prev_jobs[0].id)
            )
        ).scalars().all()
        for prev in prev_issues:
            if prev.status == "fixed" and prev.check_id not in detected_check_ids:
                prev.status = "verified_fixed"

    # Score and persist issues
    created_issues: list[Issue] = []
    for f in findings:
        bi = estimate_page_value(f["affected_urls"], project.business_value_defaults)
        reach = max(0.05, len(f["affected_urls"]) / total_ok)
        score, band, breakdown = compute_priority_score(
            business_impact=bi,
            severity=f["severity"],
            reach=reach,
            ease=f["ease"],
            confidence=f["confidence"],
            is_sitewide_block=f["is_sitewide_block"],
        )
        issue = Issue(
            crawl_job_id=job.id,
            site_id=site.id,
            check_id=f["check_id"],
            title=f["title"],
            severity=f["severity"],
            status="open",
            affected_urls=f["affected_urls"],
            evidence=f["evidence"],
            why_it_matters=f["why_it_matters"],
            how_to_fix=f["how_to_fix"],
            priority_score=score,
            priority_band=band,
            factor_breakdown=breakdown,
        )
        db.add(issue)
        created_issues.append(issue)

    health_score = compute_site_health_score(created_issues, len(pages))
    job.health_score = health_score
    await db.flush()
    await db.commit()

    created_issues.sort(key=lambda x: x.priority_score, reverse=True)
    return created_issues, health_score
