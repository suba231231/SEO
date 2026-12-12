import re
import uuid
from collections import Counter
from typing import Any
from urllib.parse import urlparse
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.crawl import Link, Page
from app.models.gap import GapResult, Recommendation
from app.models.project import Project
from app.services.embeddings import cosine_similarity, embed_texts
from app.services.keywords import classify_intent_sync, clean_phrase
from app.services.scoring import INTENT_VALUES, compute_priority_score

BOILERPLATE_PHRASES = {
    "home", "about", "about us", "contact", "contact us", "privacy policy",
    "terms of service", "terms", "cookie policy", "login", "sign in", "sign up",
    "all rights reserved", "menu", "skip to content", "404", "not found",
    "second h1 issue", "skipped heading level", "arrived", "blocked",
}

COVERAGE_DISCLAIMER = (
    "This analysis measures on-site content coverage and topical depth across crawled public pages, "
    "not actual search engine rankings or traffic."
)


def _strip_brands(text: str, brand_terms: set[str]) -> str:
    tokens = text.split()
    kept = [t for t in tokens if t.lower().strip(".,!?|:-") not in brand_terms]
    return " ".join(kept)


def _extract_site_topics(
    pages: list[Page], brand_terms: set[str], max_topics: int = 40
) -> list[str]:
    topics: dict[str, None] = {}
    for page in pages:
        if page.status_code != 200:
            continue
        candidates: list[str] = []
        if page.title:
            for part in re.split(r"[|\-Ã¢â‚¬â€œÃ¢â‚¬â€:]", page.title):
                candidates.append(part)
        for lvl in ("h1", "h2"):
            candidates.extend((page.headings or {}).get(lvl, []))

        for raw in candidates:
            cleaned = clean_phrase(_strip_brands(raw, brand_terms))
            if not cleaned or cleaned in BOILERPLATE_PHRASES:
                continue
            words = cleaned.split()
            if 2 <= len(words) <= 7:
                topics.setdefault(cleaned, None)
            if len(topics) >= max_topics:
                return list(topics.keys())
    return list(topics.keys())


def _dedupe_topics(topics: list[str], threshold: float = 0.80) -> list[str]:
    if len(topics) <= 1:
        return topics
    vecs = embed_texts(topics)
    kept: list[str] = []
    kept_vecs: list[list[float]] = []
    for t, v in zip(topics, vecs):
        if any(cosine_similarity(v, kv) >= threshold for kv in kept_vecs):
            continue
        kept.append(t)
        kept_vecs.append(v)
    return kept


def _slugify(phrase: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", phrase.lower()).strip("-")
    return f"/{slug}" if slug else "/topic"


def _score_topic_for_site(
    topic: str,
    topic_vec: list[float],
    pages: list[Page],
    page_vecs: dict[uuid.UUID, list[list[float]]],
    incoming_counts: Counter[uuid.UUID],
) -> tuple[float, str, dict[str, float], bool]:
    """
    Compute C(T, S) in [0, 1]:
      0.40 * PassageSim + 0.25 * TitleHeadingPresence + 0.20 * DepthOfTreatment + 0.15 * InternalLinkSupport
    Also returns (best_url, breakdown, cannibalisation_risk).
    """
    ok_pages = [p for p in pages if p.status_code == 200]
    if not ok_pages:
        return 0.0, "none", {"passage_sim": 0.0, "title_heading": 0.0, "depth": 0.0, "internal_links": 0.0}, False

    topic_tokens = {t for t in topic.lower().split() if len(t) > 2}
    best_score = -1.0
    best_url = "none"
    best_breakdown = {"passage_sim": 0.0, "title_heading": 0.0, "depth": 0.0, "internal_links": 0.0}
    competing_pages = 0

    for p in ok_pages:
        p_vec = page_vecs.get(p.id, [])
        sim = max(0.0, cosine_similarity(topic_vec, p_vec))

        title_text = (p.title or "").lower()
        h1_h2 = " ".join((p.headings or {}).get("h1", []) + (p.headings or {}).get("h2", [])).lower()
        h3 = " ".join((p.headings or {}).get("h3", [])).lower()

        in_title = bool(topic_tokens) and all(tok in title_text for tok in topic_tokens)
        in_h1_h2 = bool(topic_tokens) and all(tok in h1_h2 for tok in topic_tokens)
        in_title_or_h = bool(topic_tokens) and (
            sum(1 for tok in topic_tokens if tok in title_text or tok in h1_h2) >= max(1, len(topic_tokens) - 1)
        )

        if in_title and in_h1_h2:
            th_score = 1.0
        elif in_title_or_h:
            th_score = 0.6
        elif topic_tokens and any(tok in h3 for tok in topic_tokens):
            th_score = 0.25
        else:
            th_score = 0.0

        has_relevance = sim >= 0.20 or th_score >= 0.6
        depth_score = min(1.0, p.word_count / 600.0) if has_relevance else 0.0
        link_score = min(1.0, incoming_counts.get(p.id, 0) / 4.0) if has_relevance else 0.0

        total = 0.40 * sim + 0.25 * th_score + 0.20 * depth_score + 0.15 * link_score
        if th_score >= 0.6 and sim >= 0.30:
            competing_pages += 1

        if total > best_score:
            best_score = total
            best_url = p.url
            best_breakdown = {
                "passage_sim": round(sim, 4),
                "title_heading": round(th_score, 4),
                "depth": round(depth_score, 4),
                "internal_links": round(link_score, 4),
            }

    best_score = round(max(0.0, min(1.0, best_score)), 4)
    if best_score < 0.15:
        best_url = "none"
    return best_score, best_url, best_breakdown, competing_pages >= 2


def classify_gap(
    target_cov: float, comp_cov: float, gap_threshold: float = 0.15
) -> str:
    if target_cov < 0.15 and comp_cov >= 0.25:
        return "Missing"
    diff = comp_cov - target_cov
    if diff >= gap_threshold:
        return "Weak"
    if -diff >= gap_threshold:
        return "Stronger"
    return "Comparable"


async def run_gap_analysis(
    project_id: uuid.UUID,
    target_crawl_id: uuid.UUID,
    competitor_crawl_id: uuid.UUID,
    db: AsyncSession,
    *,
    gap_threshold: float = 0.15,
    extra_brand_terms: list[str] | None = None,
) -> tuple[list[GapResult], list[Recommendation]]:
    project = (
        await db.execute(select(Project).where(Project.id == project_id))
    ).scalar_one()

    target_pages = (
        await db.execute(select(Page).where(Page.crawl_job_id == target_crawl_id))
    ).scalars().all()
    comp_pages = (
        await db.execute(select(Page).where(Page.crawl_job_id == competitor_crawl_id))
    ).scalars().all()

    target_links = (
        await db.execute(
            select(Link).where(Link.crawl_job_id == target_crawl_id, Link.is_internal.is_(True))
        )
    ).scalars().all()
    comp_links = (
        await db.execute(
            select(Link).where(Link.crawl_job_id == competitor_crawl_id, Link.is_internal.is_(True))
        )
    ).scalars().all()

    target_incoming = Counter(l.target_page_id for l in target_links if l.target_page_id)
    comp_incoming = Counter(l.target_page_id for l in comp_links if l.target_page_id)

    brand_terms = {t.lower() for t in (extra_brand_terms or [])}
    for p in target_pages[:1] + comp_pages[:1]:
        host = (urlparse(p.url).hostname or "").split(".")[0].lower()
        if host and host not in {"127", "localhost"}:
            brand_terms.add(host)

    raw_topics = _extract_site_topics(comp_pages, brand_terms) + _extract_site_topics(
        target_pages, brand_terms
    )
    topics = _dedupe_topics(list(dict.fromkeys(raw_topics)))
    if not topics:
        return [], []

    # Embed topics and pages
    topic_vecs = embed_texts(topics)
    all_pages = [p for p in target_pages + comp_pages if p.status_code == 200]
    passage_texts: list[str] = []
    passage_owners: list[uuid.UUID] = []
    for p in all_pages:
        header_passage = f"{p.title or ''} {' '.join((p.headings or {}).get('h1', []))}".strip()
        if header_passage:
            passage_texts.append(header_passage)
            passage_owners.append(p.id)
        body = p.main_text or ""
        for start in range(0, min(len(body), 2000), 400):
            chunk = body[start : start + 400].strip()
            if chunk:
                passage_texts.append(chunk)
                passage_owners.append(p.id)
    raw_passage_vecs = embed_texts(passage_texts) if passage_texts else []
    page_vecs: dict[uuid.UUID, list[list[float]]] = {}
    for owner_id, vec in zip(passage_owners, raw_passage_vecs):
        page_vecs.setdefault(owner_id, []).append(vec)

    # Clear previous gap results for this project (idempotent re-analysis)
    await db.execute(delete(Recommendation).where(Recommendation.project_id == project_id))
    await db.execute(delete(GapResult).where(GapResult.project_id == project_id))

    candidate_hub_urls = [
        p.url for p in target_pages if p.status_code == 200 and p.depth <= 1
    ][:3]

    gaps: list[GapResult] = []
    recs: list[Recommendation] = []

    for topic, t_vec in zip(topics, topic_vecs):
        t_cov, t_url, t_bd, cannib = _score_topic_for_site(
            topic, t_vec, target_pages, page_vecs, target_incoming
        )
        c_cov, c_url, c_bd, _ = _score_topic_for_site(
            topic, t_vec, comp_pages, page_vecs, comp_incoming
        )
        classification = classify_gap(t_cov, c_cov, gap_threshold=gap_threshold)
        intent, _, _, _ = classify_intent_sync(topic)

        gap = GapResult(
            project_id=project_id,
            target_crawl_id=target_crawl_id,
            competitor_crawl_id=competitor_crawl_id,
            topic=topic,
            intent=intent,
            target_coverage=t_cov,
            competitor_coverage=c_cov,
            classification=classification,
            target_evidence_url=t_url,
            competitor_evidence_url=c_url,
            cannibalisation_risk=cannib,
            coverage_breakdown={"target": t_bd, "competitor": c_bd},
        )
        db.add(gap)
        await db.flush()
        gaps.append(gap)

        if classification in {"Missing", "Weak"}:
            no_target_page = t_url == "none" or t_cov < 0.15
            action_type = "new_page" if no_target_page else "improve_existing"
            effort = "high" if action_type == "new_page" else "medium"
            ease = 0.45 if effort == "high" else 0.70

            intent_val = INTENT_VALUES.get(intent, 0.5)
            page_val = float(project.business_value_defaults.get("product", 0.9)) if intent in {"transactional", "commercial"} else 0.65
            bi = round(page_val * intent_val, 4)
            sev_label = "high" if classification == "Missing" else "medium"
            gap_magnitude = min(1.0, max(0.2, c_cov - t_cov))

            score, band, breakdown = compute_priority_score(
                business_impact=bi,
                severity=sev_label,
                reach=gap_magnitude,
                ease=ease,
                confidence=0.85,
            )

            cannib_note = (
                " Note: multiple target pages show partial overlap (cannibalisation risk) Ã¢â‚¬â€ consolidate rather than creating another page."
                if cannib
                else ""
            )
            why = (
                f"Competitor covers '{topic}' ({c_cov:.2f}) while target coverage is {t_cov:.2f} ({classification}). "
                f"{COVERAGE_DISCLAIMER}{cannib_note}"
            )

            rec = Recommendation(
                project_id=project_id,
                gap_result_id=gap.id,
                action_type=action_type,
                proposed_title=topic.title(),
                proposed_slug=_slugify(topic),
                intent=intent,
                keywords=[topic],
                competitor_evidence_url=c_url,
                target_evidence_url=t_url,
                why_it_matters=why,
                priority_score=score,
                priority_band=band,
                factor_breakdown=breakdown,
                effort=effort,
                internal_links_to_add=[u for u in candidate_hub_urls if u != t_url],
            )
            db.add(rec)
            recs.append(rec)

    await db.commit()
    for g in gaps:
        await db.refresh(g)
    for r in recs:
        await db.refresh(r)

    recs.sort(key=lambda x: x.priority_score, reverse=True)
    return gaps, recs
