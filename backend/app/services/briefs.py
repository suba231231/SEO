import re
import uuid
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.llm.client import LLMClient, wrap_untrusted_text
from app.models.content import Brief, InternalLinkSuggestion
from app.models.crawl import Link, Page
from app.models.gap import Recommendation
from app.models.project import Project
from app.schemas.content import SeoBriefSchema
from app.services.embeddings import cosine_similarity, embed_texts


def _default_schema_for_intent(intent: str) -> str:
    return {
        "informational": "HowTo / Article",
        "commercial": "Product / Review",
        "transactional": "SoftwareApplication / Offer",
        "navigational": "WebPage",
    }.get(intent, "Article")


async def generate_seo_brief(
    project: Project,
    *,
    primary_keyword: str,
    secondary_keywords: list[str],
    intent: str,
    goal: str | None = None,
    audience: str | None = None,
    internal_link_urls: list[str] | None = None,
    recommendation: Recommendation | None = None,
    llm_client: LLMClient | None = None,
) -> SeoBriefSchema:
    kw = primary_keyword.strip()
    sec = secondary_keywords or [f"{kw} best practices", f"{kw} checklist"]
    links = internal_link_urls or []
    resolved_goal = goal or f"Capture {intent} search demand for '{kw}' with authoritative, actionable coverage."
    resolved_audience = audience or "Engineering, security, and technical decision-makers."

    if llm_client is not None and llm_client.is_enabled:
        prompt = (
            f"Create a structured SEO content brief JSON for primary keyword: {wrap_untrusted_text('kw', kw, 200)}\n"
            f"Intent: {intent}\nGoal: {resolved_goal}\nAudience: {resolved_audience}\n"
            f"Secondary keywords: {', '.join(sec[:8])}\nInternal links: {', '.join(links[:5])}"
        )
        llm_data = await llm_client.complete_json("Senior SEO strategist.", prompt)
        if llm_data:
            try:
                return SeoBriefSchema.model_validate(llm_data)
            except Exception:
                pass

    title_topic = kw.title()
    brief_dict = {
        "goal": resolved_goal,
        "audience": resolved_audience,
        "primary_keyword": kw,
        "secondary_keywords": sec,
        "intent": intent,
        "title_options": [
            f"{title_topic}: Complete Practical Guide",
            f"How to Implement {title_topic} Effectively",
        ],
        "meta_description_options": [
            f"Learn how to implement {kw} with practical steps, architectural checks, and clear evaluation criteria."
        ],
        "outline": [
            {
                "level": "h1",
                "heading": f"{title_topic}: Practical Overview",
                "key_points": [f"Define {kw}", "Explain why teams prioritize it"],
            },
            {
                "level": "h2",
                "heading": "Implementation Steps and Architecture",
                "key_points": [f"Step-by-step {kw} implementation", "Common pitfalls to avoid"],
            },
            {
                "level": "h2",
                "heading": "Evaluation Criteria and Verification Checklist",
                "key_points": ["Verification checklist", "Operational metrics"],
            },
        ],
        "questions_to_answer": [
            f"What is {kw} and why does it matter?",
            f"How do teams implement {kw} without disrupting workflows?",
        ],
        "subtopics": [
            f"{kw} architecture",
            f"{kw} checklist",
            f"{kw} verification",
        ],
        "internal_links": links[:5] if links else (recommendation.internal_links_to_add if recommendation else []),
        "suggested_schema_type": _default_schema_for_intent(intent),
        "facts_needing_source": [
            "Any industry adoption percentages, benchmark timings, or third-party survey claims must cite an official source."
        ],
        "call_to_action": "Review your current implementation against the checklist or start an assessment.",
    }
    return SeoBriefSchema.model_validate(brief_dict)


async def generate_internal_link_suggestions(
    crawl_job_id: uuid.UUID, db: AsyncSession, max_suggestions: int = 25
) -> list[InternalLinkSuggestion]:
    pages = (
        await db.execute(select(Page).where(Page.crawl_job_id == crawl_job_id))
    ).scalars().all()
    existing_links = (
        await db.execute(
            select(Link).where(Link.crawl_job_id == crawl_job_id, Link.is_internal.is_(True))
        )
    ).scalars().all()

    await db.execute(
        delete(InternalLinkSuggestion).where(
            InternalLinkSuggestion.crawl_job_id == crawl_job_id
        )
    )

    def _is_noindex(p: Page) -> bool:
        return "noindex" in (p.robots_meta or "").lower() or "noindex" in (p.x_robots_tag or "").lower()

    eligible = [p for p in pages if p.status_code == 200 and not _is_noindex(p)]
    if len(eligible) < 2:
        return []

    existing_pairs = {
        (l.source_page_id, l.target_page_id)
        for l in existing_links
        if l.target_page_id is not None
    }
    existing_anchors_by_source: dict[uuid.UUID, set[str]] = {}
    for l in existing_links:
        if l.anchor_text:
            existing_anchors_by_source.setdefault(l.source_page_id, set()).add(
                l.anchor_text.strip().lower()
            )

    texts = [f"{p.title or ''} {p.main_text[:1000]}" for p in eligible]
    vecs = embed_texts(texts)

    candidates: list[dict] = []
    for i, src in enumerate(eligible):
        used_anchors = set(existing_anchors_by_source.get(src.id, set()))
        sentences = [
            s.strip()
            for s in re.split(r"(?<=[.!?])\s+", src.main_text or "")
            if len(s.strip().split()) >= 5
        ]
        for j, tgt in enumerate(eligible):
            if i == j or (src.id, tgt.id) in existing_pairs:
                continue
            sim = max(0.0, cosine_similarity(vecs[i], vecs[j]))
            orphan_boost = 0.25 if tgt.is_orphan else 0.0
            high_value_boost = (
                0.20
                if any(seg in tgt.url.lower() for seg in ("/pricing", "/product", "/features", "/compliance"))
                else 0.0
            )
            score = round(min(1.0, sim + orphan_boost + high_value_boost), 4)
            if score < 0.15:
                continue

            anchor = (tgt.title or "").split("|")[0].split("-")[0].strip()
            if not anchor:
                anchor = tgt.url.rstrip("/").split("/")[-1].replace("-", " ").title() or "learn more"
            anchor = anchor[:120]
            if anchor.lower() in used_anchors:
                continue
            used_anchors.add(anchor.lower())

            context_sentence = (
                sentences[0]
                if sentences
                else f"Explore our {anchor} resource for additional details."
            )
            reasons = []
            if tgt.is_orphan:
                reasons.append("target is an orphan page")
            if high_value_boost > 0:
                reasons.append("target is a high-value page")
            reasons.append(f"topical similarity {sim:.2f}")

            candidates.append(
                {
                    "source_page_id": src.id,
                    "target_page_id": tgt.id,
                    "source_url": src.url,
                    "target_url": tgt.url,
                    "anchor_text": anchor,
                    "context_sentence": context_sentence,
                    "relevance_score": score,
                    "reason": "; ".join(reasons),
                }
            )

    candidates.sort(key=lambda c: c["relevance_score"], reverse=True)
    created: list[InternalLinkSuggestion] = []
    for item in candidates[:max_suggestions]:
        row = InternalLinkSuggestion(crawl_job_id=crawl_job_id, **item)
        db.add(row)
        created.append(row)

    await db.commit()
    for r in created:
        await db.refresh(r)
    return created
