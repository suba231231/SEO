import asyncio
import hashlib
import json
import re
import uuid
from collections import Counter, deque
from datetime import datetime, timezone
from typing import Any
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse
from urllib.robotparser import RobotFileParser

import defusedxml.ElementTree as ET
from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.models.crawl import CrawlJob, Image, Link, Page
from app.models.project import Site
from app.security.ssrf import ResponseLimitError, SafeHttpClient, SSRFError

TRACKING_PARAMS = {
    "fbclid",
    "gclid",
    "dclid",
    "msclkid",
    "mc_cid",
    "mc_eid",
    "yclid",
}
CALENDAR_TRAP_RE = re.compile(
    r"(/calendar/\d{4}|[?&](year|month|day|cal_date)=|/\d{4}/\d{2}/\d{2}/page/\d+)",
    re.IGNORECASE,
)
HTML_CONTENT_TYPES = {"text/html", "application/xhtml+xml"}
TEXT_CONTENT_TYPES = {"text/plain", "text/html"}
XML_CONTENT_TYPES = {"application/xml", "text/xml", "application/rss+xml", "text/plain"}


def normalize_url(raw_url: str, base_url: str | None = None) -> str | None:
    if not raw_url:
        return None
    raw_url = raw_url.strip()
    if raw_url.startswith(("mailto:", "tel:", "javascript:", "data:", "#")):
        return None
    resolved = urljoin(base_url, raw_url) if base_url else raw_url
    parsed = urlparse(resolved)
    scheme = (parsed.scheme or "").lower()
    if scheme not in {"http", "https"} or not parsed.hostname:
        return None
    if parsed.username is not None or parsed.password is not None:
        return None

    host = parsed.hostname.lower()
    port = parsed.port
    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        port = None
    netloc = f"{host}:{port}" if port else host

    path = parsed.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")

    filtered_params = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if not k.lower().startswith("utm_") and k.lower() not in TRACKING_PARAMS
    ]
    filtered_params.sort()
    query = urlencode(filtered_params, doseq=True)

    return urlunparse((scheme, netloc, path, "", query, ""))


def is_crawl_trap(url: str) -> bool:
    if len(url) > 2048:
        return True
    parsed = urlparse(url)
    params = parse_qsl(parsed.query, keep_blank_values=True)
    if len(params) > 6:
        return True
    if CALENDAR_TRAP_RE.search(url):
        return True

    segments = [s for s in parsed.path.split("/") if s]
    if len(segments) > 10:
        return True
    counts = Counter(segments)
    if any(c >= 3 for c in counts.values()):
        return True
    return False


def parse_sitemap_xml(
    xml_bytes: bytes, max_entries: int = 5000
) -> tuple[list[str], list[str]]:
    """Safely parse XML sitemap with defusedxml (XXE disabled)."""
    root = ET.fromstring(xml_bytes)
    tag = root.tag.lower()
    urls: list[str] = []
    child_sitemaps: list[str] = []

    if tag.endswith("sitemapindex"):
        for loc in root.iter():
            if loc.tag.lower().endswith("loc") and loc.text:
                child_sitemaps.append(loc.text.strip())
                if len(child_sitemaps) >= max_entries:
                    break
    elif tag.endswith("urlset"):
        for loc in root.iter():
            if loc.tag.lower().endswith("loc") and loc.text:
                urls.append(loc.text.strip())
                if len(urls) >= max_entries:
                    break
    return urls, child_sitemaps


def extract_page_data(
    html_bytes: bytes, page_url: str, target_domain: str
) -> dict[str, Any]:
    soup = BeautifulSoup(html_bytes, "html.parser")

    title_tag = soup.find("title")
    title = title_tag.get_text(" ", strip=True) if title_tag else None

    meta_desc = None
    robots_meta = None
    canonical_url = None
    for meta in soup.find_all("meta"):
        name = (meta.get("name") or "").strip().lower()
        content = (meta.get("content") or "").strip()
        if name == "description" and content and meta_desc is None:
            meta_desc = content
        elif name == "robots" and content:
            robots_meta = content

    for link in soup.find_all("link"):
        rels = [r.lower() for r in (link.get("rel") or [])]
        if "canonical" in rels and link.get("href"):
            canonical_url = normalize_url(str(link["href"]), page_url)
            break

    headings: dict[str, list[str]] = {f"h{i}": [] for i in range(1, 7)}
    for level in range(1, 7):
        for tag in soup.find_all(f"h{level}"):
            txt = tag.get_text(" ", strip=True)
            if txt:
                headings[f"h{level}"].append(txt)

    structured_data: list[dict[str, Any]] = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw_json = script.string or script.get_text()
        if raw_json:
            try:
                parsed_ld = json.loads(raw_json)
                if isinstance(parsed_ld, dict):
                    structured_data.append(parsed_ld)
                elif isinstance(parsed_ld, list):
                    structured_data.extend(
                        item for item in parsed_ld if isinstance(item, dict)
                    )
            except json.JSONDecodeError:
                pass

    extracted_links: list[dict[str, Any]] = []
    for anchor in soup.find_all("a", href=True):
        norm = normalize_url(str(anchor["href"]), page_url)
        if not norm:
            continue
        parsed_link = urlparse(norm)
        is_internal = (parsed_link.hostname or "").lower() == target_domain
        rel_attr = anchor.get("rel")
        rel_str = " ".join(rel_attr) if isinstance(rel_attr, list) else rel_attr
        extracted_links.append(
            {
                "target_url": norm,
                "anchor_text": anchor.get_text(" ", strip=True)[:512],
                "is_internal": is_internal,
                "rel": rel_str[:255] if rel_str else None,
            }
        )

    extracted_images: list[dict[str, Any]] = []
    for img in soup.find_all("img"):
        src = img.get("src")
        if not src:
            continue
        norm_src = normalize_url(str(src), page_url) or str(src)[:2048]
        alt = img.get("alt")
        alt_clean = str(alt).strip()[:512] if alt is not None else None
        extracted_images.append(
            {
                "src_url": norm_src,
                "alt_text": alt_clean,
                "has_alt": bool(alt_clean),
            }
        )

    for tag in soup(["script", "style", "noscript", "svg", "template"]):
        tag.decompose()
    main_text = " ".join(soup.get_text(" ", strip=True).split())
    word_count = len(main_text.split()) if main_text else 0
    content_hash = hashlib.sha256(main_text.encode("utf-8")).hexdigest()

    return {
        "title": title[:1024] if title else None,
        "meta_description": meta_desc,
        "headings": headings,
        "canonical_url": canonical_url,
        "robots_meta": robots_meta[:255] if robots_meta else None,
        "structured_data": structured_data,
        "links": extracted_links,
        "images": extracted_images,
        "main_text": main_text,
        "word_count": word_count,
        "content_hash": content_hash,
    }


async def _fetch_robots(
    client: SafeHttpClient, base_url: str, user_agent: str
) -> tuple[RobotFileParser, float | None, list[str]]:
    rp = RobotFileParser()
    robots_url = urljoin(base_url, "/robots.txt")
    sitemap_urls: list[str] = []
    crawl_delay: float | None = None
    try:
        res = await client.fetch(robots_url, allowed_content_types=TEXT_CONTENT_TYPES)
        if res.status_code == 200:
            lines = res.body.decode("utf-8", errors="replace").splitlines()
            rp.parse(lines)
            for line in lines:
                if line.lower().startswith("sitemap:"):
                    sm = line.split(":", 1)[1].strip()
                    if sm:
                        sitemap_urls.append(sm)
            delay = rp.crawl_delay(user_agent)
            if delay is not None:
                crawl_delay = float(delay)
        else:
            rp.parse([])
    except (SSRFError, ResponseLimitError, Exception):
        rp.parse([])
    return rp, crawl_delay, sitemap_urls


async def _fetch_sitemaps(
    client: SafeHttpClient,
    initial_sitemaps: list[str],
    base_url: str,
    max_entries: int,
) -> set[str]:
    candidates = list(dict.fromkeys(initial_sitemaps or [urljoin(base_url, "/sitemap.xml")]))
    discovered: set[str] = set()
    seen_sitemaps: set[str] = set()
    queue = deque((sm, 0) for sm in candidates)

    while queue and len(discovered) < max_entries:
        sm_url, depth = queue.popleft()
        if sm_url in seen_sitemaps or depth > 2:
            continue
        seen_sitemaps.add(sm_url)
        try:
            res = await client.fetch(sm_url, allowed_content_types=XML_CONTENT_TYPES)
            if res.status_code != 200:
                continue
            urls, child_sitemaps = parse_sitemap_xml(res.body, max_entries - len(discovered))
            for u in urls:
                norm = normalize_url(u)
                if norm:
                    discovered.add(norm)
            for child in child_sitemaps:
                if child not in seen_sitemaps:
                    queue.append((child, depth + 1))
        except Exception:
            continue
    return discovered


async def run_crawl_job(
    job_id: uuid.UUID,
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    client = SafeHttpClient(settings)
    async with session_factory() as db:
        job = (
            await db.execute(select(CrawlJob).where(CrawlJob.id == job_id))
        ).scalar_one_or_none()
        if job is None or job.status == "cancelled":
            return
        site = (
            await db.execute(select(Site).where(Site.id == job.site_id))
        ).scalar_one_or_none()
        if site is None:
            job.status = "failed"
            job.error_summary = "Site not found"
            await db.commit()
            return

        job.status = "running"
        job.started_at = datetime.now(timezone.utc)
        await db.commit()

        start_url = normalize_url(site.base_url)
        if not start_url:
            job.status = "failed"
            job.error_summary = "Invalid start URL"
            job.finished_at = datetime.now(timezone.utc)
            await db.commit()
            return

        target_domain = (urlparse(start_url).hostname or "").lower()
        rp, robots_delay, robots_sitemaps = await _fetch_robots(
            client, start_url, settings.crawler_user_agent
        )
        sitemap_urls = await _fetch_sitemaps(
            client, robots_sitemaps, start_url, settings.crawler_max_sitemap_entries
        )
        job.sitemap_urls = sorted(sitemap_urls)
        await db.commit()

        min_interval = 1.0 / max(job.rate_limit_rps, 0.1)
        if robots_delay is not None:
            min_interval = max(min_interval, robots_delay)

        queue: deque[tuple[str, int]] = deque([(start_url, 0)])
        for sm_url in sorted(sitemap_urls):
            if urlparse(sm_url).hostname == target_domain and sm_url != start_url:
                queue.append((sm_url, 1))

        seen_urls: set[str] = {start_url}
        seen_urls.update(u for u, _ in queue)
        url_to_page_id: dict[str, uuid.UUID] = {}
        pending_links: list[tuple[Link, str]] = []
        blocked_urls: set[str] = set()
        last_request_ts = 0.0

        while queue and (job.pages_crawled + job.pages_failed) < job.max_pages:
            # Check cancellation
            await db.refresh(job)
            if job.status == "cancelled":
                job.finished_at = datetime.now(timezone.utc)
                await db.commit()
                return

            current_url, depth = queue.popleft()
            if depth > job.max_depth or is_crawl_trap(current_url):
                continue
            if not rp.can_fetch(settings.crawler_user_agent, current_url):
                continue

            now = asyncio.get_running_loop().time()
            wait_for = min_interval - (now - last_request_ts)
            if wait_for > 0:
                await asyncio.sleep(wait_for)
            last_request_ts = asyncio.get_running_loop().time()

            try:
                res = await client.fetch(
                    current_url, allowed_content_types=HTML_CONTENT_TYPES
                )
                parsed_data = extract_page_data(res.body, res.final_url, target_domain)
                page = Page(
                    crawl_job_id=job.id,
                    site_id=site.id,
                    url=current_url,
                    final_url=res.final_url,
                    status_code=res.status_code,
                    redirect_chain=res.redirect_chain,
                    title=parsed_data["title"],
                    meta_description=parsed_data["meta_description"],
                    headings=parsed_data["headings"],
                    canonical_url=parsed_data["canonical_url"],
                    robots_meta=parsed_data["robots_meta"],
                    x_robots_tag=res.headers.get("x-robots-tag"),
                    word_count=parsed_data["word_count"],
                    main_text=parsed_data["main_text"],
                    structured_data=parsed_data["structured_data"],
                    response_time_ms=res.elapsed_ms,
                    depth=depth,
                    in_sitemap=(current_url in sitemap_urls),
                    is_orphan=False,
                    content_hash=parsed_data["content_hash"],
                )
                db.add(page)
                await db.flush()
                url_to_page_id[current_url] = page.id
                if res.final_url != current_url:
                    url_to_page_id[res.final_url] = page.id

                for img_data in parsed_data["images"]:
                    db.add(
                        Image(
                            page_id=page.id,
                            src_url=img_data["src_url"],
                            alt_text=img_data["alt_text"],
                            has_alt=img_data["has_alt"],
                        )
                    )

                for link_data in parsed_data["links"]:
                    link_obj = Link(
                        crawl_job_id=job.id,
                        source_page_id=page.id,
                        target_url=link_data["target_url"],
                        anchor_text=link_data["anchor_text"],
                        is_internal=link_data["is_internal"],
                        rel=link_data["rel"],
                    )
                    db.add(link_obj)
                    if link_data["is_internal"]:
                        pending_links.append((link_obj, link_data["target_url"]))
                        t_url = link_data["target_url"]
                        if (
                            t_url not in seen_urls
                            and depth + 1 <= job.max_depth
                            and not is_crawl_trap(t_url)
                        ):
                            seen_urls.add(t_url)
                            queue.append((t_url, depth + 1))

                job.pages_crawled += 1
            except Exception as exc:
                job.pages_failed += 1
                db.add(
                    Page(
                        crawl_job_id=job.id,
                        site_id=site.id,
                        url=current_url,
                        final_url=current_url,
                        status_code=0,
                        error=str(exc)[:1000],
                        depth=depth,
                        in_sitemap=(current_url in sitemap_urls),
                    )
                )

            job.discovered_urls_count = len(seen_urls)
            await db.commit()

        # Resolve target_page_id for internal links & detect orphans
        incoming_targets: set[uuid.UUID] = set()
        for link_obj, target_url in pending_links:
            target_id = url_to_page_id.get(target_url)
            if target_id is not None:
                link_obj.target_page_id = target_id
                if target_id != link_obj.source_page_id:
                    incoming_targets.add(target_id)

        start_page_id = url_to_page_id.get(start_url)
        all_pages = (
            await db.execute(select(Page).where(Page.crawl_job_id == job.id))
        ).scalars().all()
        for p in all_pages:
            if p.id != start_page_id and p.id not in incoming_targets and p.status_code == 200:
                p.is_orphan = True

        job.blocked_urls = sorted(blocked_urls)
        if job.status != "cancelled":
            job.status = "completed"
        job.finished_at = datetime.now(timezone.utc)
        await db.commit()
