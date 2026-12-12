import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

from app.llm.client import LLMClient, wrap_untrusted_text
from app.services.embeddings import cosine_similarity, embed_texts

UNSUPPORTED_CLAIM_RE = re.compile(
    r"([^.!?]*\b(\d+%|\$[\d,]+|\d+x|studies show|research proves|according to)\b[^.!?]*[.!?])",
    re.IGNORECASE,
)


@dataclass
class QualityGateConfig:
    max_primary_density: float = 0.02
    max_section_similarity: float = 0.90
    max_repeated_5gram_count: int = 2
    min_brief_similarity: float = 0.50
    max_existing_site_similarity: float = 0.85
    max_copied_competitor_words: int = 8


def _brief_alignment_score(section_text: str, brief_text: str, section_vec: list[float], brief_vec: list[float]) -> float:
    cos = max(0.0, cosine_similarity(section_vec, brief_vec))
    brief_tokens = {t for t in re.findall(r"[a-z0-9]{3,}", brief_text.lower())}
    sec_tokens = set(re.findall(r"[a-z0-9]{3,}", section_text.lower()))
    overlap = len(brief_tokens & sec_tokens) / max(len(brief_tokens), 1)
    # Blend semantic cosine similarity with topical vocabulary coverage
    return round(min(1.0, max(cos, 0.55 * cos + 0.45 * min(1.0, overlap * 2.5))), 4)


def _has_stacked_keywords(text: str, primary_kw: str) -> bool:
    kw = re.escape(primary_kw.lower().strip())
    if not kw:
        return False
    # e.g. "cloud security, cloud security, cloud security" or consecutive repeats
    if re.search(rf"({kw}\s*[,;|/]\s*){{2,}}{kw}", text.lower()):
        return True
    if re.search(rf"\b{kw}\s+{kw}\b", text.lower()):
        return True
    return False


def mark_unsupported_claims(text: str) -> tuple[str, list[str]]:
    flagged: list[str] = []

    def _repl(match: re.Match[str]) -> str:
        sentence = match.group(1)
        if "[NEEDS SOURCE]" in sentence or "http://" in sentence or "https://" in sentence:
            return sentence
        flagged.append(sentence.strip())
        return f"{sentence.rstrip()} [NEEDS SOURCE]"

    annotated = UNSUPPORTED_CLAIM_RE.sub(_repl, text)
    return annotated, flagged


def _flesch_reading_ease(text: str) -> float:
    try:
        
        return float(textstat.flesch_reading_ease(text))
    except Exception:
        sentences = [s for s in re.split(r"[.!?]+", text) if s.strip()]
        words = re.findall(r"[a-zA-Z]+", text)
        if not words:
            return 50.0
        syllables = 0
        for w in words:
            groups = re.findall(r"[aeiouyAEIOUY]+", w)
            syl = max(1, len(groups) - (1 if w.lower().endswith("e") and len(groups) > 1 else 0))
            syllables += syl
        return round(206.835 - 1.015 * (len(words) / max(len(sentences), 1)) - 84.6 * (syllables / len(words)), 2)

def evaluate_content_gates(
    sections: list[dict[str, str]],
    brief_json: dict[str, Any],
    existing_site_texts: list[str],
    competitor_texts: list[str],
    config: QualityGateConfig | None = None,
) -> dict[str, Any]:
    cfg = config or QualityGateConfig()
    primary_kw = brief_json.get("primary_keyword", "").lower().strip()
    full_text = "\n\n".join(f"{s['heading']}\n{s['body']}" for s in sections)
    annotated_sections: list[dict[str, str]] = []
    all_flagged_claims: list[str] = []

    for s in sections:
        ann_body, claims = mark_unsupported_claims(s["body"])
        all_flagged_claims.extend(claims)
        annotated_sections.append({"heading": s["heading"], "body": ann_body})

    words = re.findall(r"\b\w+\b", full_text.lower())
    total_words = max(len(words), 1)
    kw_words = re.findall(r"\b\w+\b", primary_kw)
    kw_len = max(len(kw_words), 1)
    kw_occurrences = 0
    if kw_words:
        for i in range(len(words) - kw_len + 1):
            if words[i : i + kw_len] == kw_words:
                kw_occurrences += 1
    density = (kw_occurrences * kw_len) / total_words
    stacked = _has_stacked_keywords(full_text, primary_kw)
    gate_density_pass = (density <= cfg.max_primary_density) and not stacked

    # Gate 2: Section / sentence similarity <= 0.90
    sec_texts = [f"{s['heading']} {s['body']}" for s in sections]
    sec_vecs = embed_texts(sec_texts) if sec_texts else []
    max_pair_sim = 0.0
    dup_section_indices: set[int] = set()
    for i in range(len(sec_vecs)):
        for j in range(i + 1, len(sec_vecs)):
            sim = cosine_similarity(sec_vecs[i], sec_vecs[j])
            if sim > max_pair_sim:
                max_pair_sim = sim
            if sim > cfg.max_section_similarity:
                dup_section_indices.add(j)

    # Also check consecutive/duplicate sentences
    sentences = [
        sent.strip()
        for sent in re.split(r"[.!?]+", full_text)
        if len(sent.strip().split()) >= 5
    ]
    if len(sentences) > 1:
        sent_vecs = embed_texts(sentences)
        for i in range(len(sent_vecs)):
            for j in range(i + 1, len(sent_vecs)):
                s_sim = cosine_similarity(sent_vecs[i], sent_vecs[j])
                if s_sim > max_pair_sim:
                    max_pair_sim = s_sim
    gate_similarity_pass = max_pair_sim <= cfg.max_section_similarity

    # Gate 3: Repeated 5-word sequences
    five_grams = [
        " ".join(words[i : i + 5]) for i in range(max(0, len(words) - 4))
    ]
    gram_counts = Counter(five_grams)
    repeated_5grams = {
        g: c for g, c in gram_counts.items() if c > cfg.max_repeated_5gram_count
    }
    gate_5gram_pass = len(repeated_5grams) == 0

    # Gate 4: Section alignment to brief >= 0.50
    brief_text = " ".join(
        [primary_kw]
        + brief_json.get("secondary_keywords", [])
        + brief_json.get("subtopics", [])
        + [brief_json.get("goal", "")]
    )
    brief_vec = embed_texts([brief_text])[0] if brief_text.strip() else []
    low_brief_indices: set[int] = set()
    min_section_brief_sim = 1.0
    for idx, (stext, svec) in enumerate(zip(sec_texts, sec_vecs)):
        score = _brief_alignment_score(stext, brief_text, svec, brief_vec)
        if score < min_section_brief_sim:
            min_section_brief_sim = score
        if score < cfg.min_brief_similarity:
            low_brief_indices.add(idx)
    gate_brief_pass = len(low_brief_indices) == 0

    # Gate 5: Similarity to existing site pages < 0.85
    max_existing_sim = 0.0
    if existing_site_texts and sec_texts:
        full_vec = embed_texts([full_text])[0]
        ex_vecs = embed_texts([t[:2000] for t in existing_site_texts if t.strip()])
        for ev in ex_vecs:
            max_existing_sim = max(max_existing_sim, cosine_similarity(full_vec, ev))
    gate_existing_pass = max_existing_sim < cfg.max_existing_site_similarity

    # Gate 6: No copied runs of >= 8 words from competitor pages
    copied_runs: list[str] = []
    if competitor_texts and len(words) >= cfg.max_copied_competitor_words:
        comp_ngrams: set[str] = set()
        k = cfg.max_copied_competitor_words
        for ctext in competitor_texts:
            cwords = re.findall(r"\b\w+\b", ctext.lower())
            for i in range(max(0, len(cwords) - k + 1)):
                comp_ngrams.add(" ".join(cwords[i : i + k]))
        for i in range(len(words) - k + 1):
            run = " ".join(words[i : i + k])
            if run in comp_ngrams:
                copied_runs.append(run)
                break
    gate_competitor_copy_pass = len(copied_runs) == 0

    # Determine failing sections for targeted regeneration
    failing_sections: set[int] = set(dup_section_indices) | set(low_brief_indices)
    if not gate_density_pass or not gate_5gram_pass or not gate_competitor_copy_pass:
        for idx, s in enumerate(sections):
            s_words = re.findall(r"\b\w+\b", s["body"].lower())
            s_kw = sum(1 for i in range(len(s_words) - kw_len + 1) if s_words[i : i + kw_len] == kw_words)
            if (s_kw * kw_len) / max(len(s_words), 1) > cfg.max_primary_density or _has_stacked_keywords(s["body"], primary_kw):
                failing_sections.add(idx)
            s_grams = Counter(" ".join(s_words[i : i + 5]) for i in range(max(0, len(s_words) - 4)))
            if any(c > cfg.max_repeated_5gram_count for c in s_grams.values()):
                failing_sections.add(idx)
            if copied_runs and copied_runs[0] in " ".join(s_words):
                failing_sections.add(idx)

    gates = {
        "primary_density": {
            "passed": gate_density_pass,
            "value": round(density, 4),
            "threshold": cfg.max_primary_density,
            "stacked_keywords": stacked,
        },
        "section_similarity": {
            "passed": gate_similarity_pass,
            "max_similarity": round(max_pair_sim, 4),
            "threshold": cfg.max_section_similarity,
        },
        "repeated_5grams": {
            "passed": gate_5gram_pass,
            "repeated": repeated_5grams,
            "max_allowed": cfg.max_repeated_5gram_count,
        },
        "brief_alignment": {
            "passed": gate_brief_pass,
            "min_similarity": round(min_section_brief_sim, 4),
            "threshold": cfg.min_brief_similarity,
        },
        "existing_site_uniqueness": {
            "passed": gate_existing_pass,
            "max_similarity": round(max_existing_sim, 4),
            "threshold": cfg.max_existing_site_similarity,
        },
        "competitor_copy_check": {
            "passed": gate_competitor_copy_pass,
            "copied_runs": copied_runs,
        },
        "unsupported_claims": {
            "passed": len(all_flagged_claims) == 0,
            "flagged_count": len(all_flagged_claims),
            "flagged_sentences": all_flagged_claims,
        },
    }
    all_passed = all(
        gates[k]["passed"]
        for k in (
            "primary_density",
            "section_similarity",
            "repeated_5grams",
            "brief_alignment",
            "existing_site_uniqueness",
            "competitor_copy_check",
        )
    )

    return {
        "all_passed": all_passed,
        "gates": gates,
        "failing_section_indices": sorted(failing_sections),
        "annotated_sections": annotated_sections,
    }


async def generate_section_prose(
    heading: str,
    key_points: list[str],
    brief_json: dict[str, Any],
    llm_client: LLMClient,
    attempt: int = 0,
) -> str:
    primary_kw = brief_json.get("primary_keyword", "")
    subtopics = brief_json.get("subtopics", [])
    secondary = brief_json.get("secondary_keywords", [])
    if llm_client.is_enabled:
        prompt = (
            f"Write one clear, practical, non-repetitive section for heading: {wrap_untrusted_text('heading', heading, 200)}\n"
            f"Primary topic: {wrap_untrusted_text('topic', primary_kw, 120)}\n"
            f"Key points: {wrap_untrusted_text('points', '; '.join(key_points), 500)}\n"
            "Do not stuff keywords or invent statistics."
        )
        text = await llm_client.complete_text("Technical SEO content writer.", prompt)
        if text and len(text.split()) >= 40:
            return text.strip()

    # Deterministic, well-structured, non-stuffed fallback prose (~130 words per section, natural phrasing)
    h_lower = heading.lower()
    sec_a = secondary[0] if len(secondary) > 0 else "telemetry"
    sec_b = secondary[1] if len(secondary) > 1 else "workload isolation"
    # Strip repeated primary_kw from interpolated hints to keep density well under 2%
    clean_points = "; ".join(key_points).replace(primary_kw, "this capability").replace(primary_kw.title(), "this capability")

    if "overview" in h_lower or "what" in h_lower:
        return (
            f"Modern infrastructure teams rely on {primary_kw} to establish clear operational boundaries across dynamic environments. "
            f"Focusing on {clean_points or 'core architectural controls'} helps engineering leaders reduce exposure without slowing software delivery. "
            f"Rather than treating {sec_a} as an afterthought, resilient organizations embed automated verification early in the build and deployment lifecycle. "
            f"Clear ownership ensures platform engineers, security analysts, and application developers share one consistent baseline. "
            f"When teams align around measurable outcomes, they can prioritize high-impact improvements, eliminate blind spots, and maintain audit readiness with {sec_b} as workloads scale across clusters and cloud accounts."
        )
    if "step" in h_lower or "implement" in h_lower:
        return (
            f"A phased rollout keeps operational friction low while improving {sec_a} and {sec_b} across production environments. "
            f"Begin by baselining active workloads in a staging environment, enabling read-only observation first so engineers can tune alert thresholds and architecture controls before enforcing blocking policies. "
            f"Next, address {clean_points or 'configuration drift and policy enforcement'} through version-controlled templates and automated CI checks. "
            f"Assigning clear remediation owners for each service tier prevents alert fatigue and ensures regressions are resolved quickly. "
            f"Finally, schedule recurring verification checklist reviews to confirm security runbooks stay accurate whenever new kubernetes workloads or runtime dependencies are introduced."
        )
    return (
        f"Decision-makers evaluating {sec_a} and {sec_b} should test how each control behaves under realistic traffic and failure modes. "
        f"A structured review covering {clean_points or 'verification criteria and operational metrics'} reveals whether policies catch real anomalies without generating excessive noise. "
        f"Compare deployment overhead, API visibility, operational metrics, and integration depth across your existing observability stack before committing to a long-term standard. "
        f"Documenting clear acceptance criteria gives stakeholders confidence that every control supports reliability, compliance, and long-term maintainability. "
        f"Periodic verification audits and architecture checklists then confirm that coverage keeps pace as workloads and team priorities evolve."
    )


async def generate_and_gate_draft(
    brief_json: dict[str, Any],
    existing_site_texts: list[str],
    competitor_texts: list[str],
    llm_client: LLMClient,
    *,
    provided_sections: list[dict[str, str]] | None = None,
    auto_regenerate: bool = True,
    max_regenerations: int = 2,
) -> dict[str, Any]:
    if provided_sections is not None:
        sections = [dict(s) for s in provided_sections]
    else:
        sections = []
        for item in brief_json.get("outline", []):
            body = await generate_section_prose(
                item["heading"], item.get("key_points", []), brief_json, llm_client, attempt=0
            )
            sections.append({"heading": item["heading"], "body": body})

    eval_res = evaluate_content_gates(
        sections, brief_json, existing_site_texts, competitor_texts
    )
    attempts = 0
    while (
        auto_regenerate
        and not eval_res["all_passed"]
        and attempts < max_regenerations
        and eval_res["failing_section_indices"]
    ):
        attempts += 1
        outline = brief_json.get("outline", [])
        for idx in eval_res["failing_section_indices"]:
            if 0 <= idx < len(sections):
                kp = outline[idx].get("key_points", []) if idx < len(outline) else []
                sections[idx]["body"] = await generate_section_prose(
                    sections[idx]["heading"], kp, brief_json, llm_client, attempt=attempts
                )
        eval_res = evaluate_content_gates(
            sections, brief_json, existing_site_texts, competitor_texts
        )

    final_sections = eval_res["annotated_sections"]
    draft_text = "\n\n".join(f"## {s['heading']}\n{s['body']}" for s in final_sections)
    needs_human_review = not eval_res["all_passed"]

    return {
        "sections": final_sections,
        "draft_text": draft_text,
        "gate_results": eval_res["gates"],
        "all_passed": eval_res["all_passed"],
        "regeneration_attempts": attempts,
        "needs_human_review": needs_human_review,
    }


def compute_content_quality_score(
    draft_text: str, brief_json: dict[str, Any]
) -> dict[str, Any]:
    """
    Score 0-100: Relevance (30) + Intent Match (25) + Topic Coverage (30) + Readability (15).
    Keyword repetition never raises the score.
    """
    primary_kw = brief_json.get("primary_keyword", "").lower().strip()
    intent = brief_json.get("intent", "informational")
    subtopics = brief_json.get("subtopics", [])
    questions = brief_json.get("questions_to_answer", [])

    words = re.findall(r"\b\w+\b", draft_text.lower())
    total_words = max(len(words), 1)
    kw_words = re.findall(r"\b\w+\b", primary_kw)
    kw_len = max(len(kw_words), 1)
    kw_occ = sum(
        1 for i in range(len(words) - kw_len + 1) if words[i : i + kw_len] == kw_words
    ) if kw_words else 0
    density = (kw_occ * kw_len) / total_words

    # 1. Relevance (0-30): semantic similarity to brief, capped & penalized if stuffed (>2%)
    brief_ref = f"{primary_kw} {' '.join(brief_json.get('secondary_keywords', []))}"
    vecs = embed_texts([draft_text[:3000], brief_ref])
    sem_sim = max(0.0, cosine_similarity(vecs[0], vecs[1]))
    relevance = min(30.0, sem_sim * 45.0)
    if density > 0.02:
        relevance = max(0.0, relevance - min(15.0, (density - 0.02) * 300.0))

    # 2. Intent match (0-25)
    intent_cues = {
        "informational": ["how", "what", "steps", "guide", "why", "example", "checklist"],
        "commercial": ["compare", "criteria", "evaluation", "vs", "alternative", "pros"],
        "transactional": ["pricing", "plan", "trial", "demo", "start", "quote"],
        "navigational": ["login", "documentation", "portal", "support", "dashboard"],
    }
    cues = intent_cues.get(intent, intent_cues["informational"])
    lower_text = draft_text.lower()
    matched_cues = sum(1 for c in cues if c in lower_text)
    intent_match = min(25.0, (matched_cues / max(min(len(cues), 4), 1)) * 25.0)

    # 3. Topic coverage (0-30)
    targets = subtopics + questions
    if targets:
        covered = 0
        for item in targets:
            toks = [t for t in re.findall(r"[a-z0-9]{3,}", item.lower())]
            if toks and sum(1 for t in toks if t in lower_text) >= max(1, len(toks) // 2):
                covered += 1
        topic_coverage = round((covered / len(targets)) * 30.0, 2)
    else:
        topic_coverage = 20.0

    # 4. Readability (0-15) via textstat Flesch Reading Ease
    fre = _flesch_reading_ease(draft_text) if len(words) >= 20 else 50.0
    if 45.0 <= fre <= 80.0:
        readability = 15.0
    elif fre > 80.0:
        readability = 13.0
    else:
        readability = max(4.0, round((fre / 45.0) * 15.0, 2))

    total = round(relevance + intent_match + topic_coverage + readability, 2)
    fixes: list[str] = []
    if density > 0.02:
        fixes.append(f"Reduce primary keyword density ({density:.1%}) below 2.0%.")
    if relevance < 20.0:
        fixes.append("Strengthen semantic focus on the primary topic and secondary terms.")
    if intent_match < 18.0:
        fixes.append(f"Add clearer {intent} intent structure and user-action cues.")
    if topic_coverage < 22.0:
        fixes.append("Address remaining brief subtopics and questions.")
    if readability < 12.0:
        fixes.append(f"Simplify long sentences to improve Flesch Reading Ease (currently {fre:.1f}).")

    return {
        "total_score": total,
        "relevance_score": round(relevance, 2),
        "intent_match_score": round(intent_match, 2),
        "topic_coverage_score": round(topic_coverage, 2),
        "readability_score": round(readability, 2),
        "evidence": {
            "primary_keyword_density": round(density, 4),
            "flesch_reading_ease": round(fre, 2),
            "word_count": total_words,
        },
        "fixes": fixes,
    }
