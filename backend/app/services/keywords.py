import csv
import io
import re
from collections import Counter, defaultdict
from typing import Any

from app.llm.client import LLMClient, wrap_untrusted_text
from app.models.crawl import Page
from app.services.embeddings import cosine_similarity, embed_texts

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has",
    "have", "in", "is", "it", "its", "of", "on", "or", "that", "the", "this",
    "to", "was", "were", "will", "with", "your", "our", "you", "we", "can",
    "all", "more", "about", "into", "their", "they", "them", "these", "those",
}

INTENT_RULES: dict[str, list[tuple[re.Pattern[str], str, float]]] = {
    "transactional": [
        (re.compile(r"\b(buy|purchase|order|checkout|subscribe|signup|sign up)\b", re.I), "Transactional purchase/action term", 0.92),
        (re.compile(r"\b(pricing|price|plans?|cost|quote|discount|coupon|deal|free trial|demo)\b", re.I), "Transactional pricing/trial term", 0.88),
        (re.compile(r"\b(download|install|get started|hire|book)\b", re.I), "Transactional conversion verb", 0.82),
    ],
    "commercial": [
        (re.compile(r"\b(best|top|leading|recommended)\b", re.I), "Commercial evaluation modifier", 0.88),
        (re.compile(r"\b(vs|versus|compare|comparison|alternative|alternatives)\b", re.I), "Commercial comparison term", 0.90),
        (re.compile(r"\b(review|reviews|pros and cons|benchmark|features|software|platform|tool|tools|solution)\b", re.I), "Commercial research term", 0.78),
    ],
    "navigational": [
        (re.compile(r"\b(login|log in|sign in|signin|portal|dashboard|account)\b", re.I), "Navigational account/login term", 0.92),
        (re.compile(r"\b(docs|documentation|support|contact|help center|status|careers|changelog)\b", re.I), "Navigational site-section term", 0.85),
    ],
    "informational": [
        (re.compile(r"\b(how to|what is|what are|why|when|where|guide|tutorial|checklist|explained|meaning|definition|examples?)\b", re.I), "Informational question/learning term", 0.90),
        (re.compile(r"\b(tips|steps|best practices|overview|introduction|learn|understand|strategy|architecture)\b", re.I), "Informational educational term", 0.82),
    ],
}

INTENT_PROTOTYPES: dict[str, str] = {
    "informational": "how to guide tutorial what is overview checklist best practices examples",
    "navigational": "login sign in documentation support portal dashboard contact page",
    "commercial": "best software comparison vs alternative review features evaluation",
    "transactional": "buy pricing plans free trial discount order subscribe download",
}

INTENT_LABELS = ("informational", "navigational", "commercial", "transactional")


def clean_phrase(raw: str) -> str:
    cleaned = re.sub(r"[^\w\s-]", " ", raw.lower())
    cleaned = " ".join(cleaned.split())
    return cleaned[:255]


def extract_keywords_from_pages(
    pages: list[Page], seed_keywords: list[str] | None = None, max_keywords: int = 200
) -> list[tuple[str, str]]:
    """Return deduplicated (phrase, source) pairs from crawled pages and seeds."""
    seen: dict[str, str] = {}

    for seed in seed_keywords or []:
        c = clean_phrase(seed)
        if c and len(c) >= 2:
            seen.setdefault(c, "seed")

    for page in pages:
        if page.status_code != 200:
            continue
        if page.title:
            for chunk in re.split(r"[|\-–—:]", page.title):
                c = clean_phrase(chunk)
                if c and 2 <= len(c.split()) <= 6:
                    seen.setdefault(c, "title")
        for lvl in ("h1", "h2", "h3"):
            for h in (page.headings or {}).get(lvl, []):
                c = clean_phrase(h)
                if c and 2 <= len(c.split()) <= 6:
                    seen.setdefault(c, "heading")

    # Body 2-gram and 3-gram frequency mining
    ngram_counts: Counter[str] = Counter()
    for page in pages:
        if page.status_code != 200 or not page.main_text:
            continue
        tokens = [
            t for t in re.findall(r"[a-z]{3,}", page.main_text.lower()) if t not in STOPWORDS
        ]
        for n in (2, 3):
            for i in range(len(tokens) - n + 1):
                gram = " ".join(tokens[i : i + n])
                ngram_counts[gram] += 1

    for gram, count in ngram_counts.most_common(max_keywords):
        if count >= 2 or len(seen) < 30:
            seen.setdefault(gram, "body")
        if len(seen) >= max_keywords:
            break

    return list(seen.items())[:max_keywords]


def parse_keyword_csv(csv_bytes: bytes) -> list[dict[str, Any]]:
    """Parse Google Search Console or Keyword Planner CSV exports safely."""
    text = csv_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return []

    norm_fields = {f.strip().lower(): f for f in reader.fieldnames}
    phrase_col = (
        norm_fields.get("query")
        or norm_fields.get("top queries")
        or norm_fields.get("keyword")
        or norm_fields.get("phrase")
    )
    if not phrase_col:
        return []

    impr_col = norm_fields.get("impressions") or norm_fields.get("avg. monthly searches")
    clicks_col = norm_fields.get("clicks")

    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in reader:
        raw_phrase = (row.get(phrase_col) or "").strip()
        phrase = clean_phrase(raw_phrase)
        if not phrase or phrase in seen:
            continue
        seen.add(phrase)

        impressions = None
        if impr_col and row.get(impr_col):
            digits = re.sub(r"[^\d]", "", str(row[impr_col]))
            if digits:
                impressions = int(digits)

        clicks = None
        if clicks_col and row.get(clicks_col):
            digits = re.sub(r"[^\d]", "", str(row[clicks_col]))
            if digits:
                clicks = int(digits)

        rows.append(
            {
                "phrase": phrase,
                "source": "csv",
                "impressions": impressions,
                "clicks": clicks,
            }
        )
    return rows


def classify_intent_sync(phrase: str) -> tuple[str, float, str, bool]:
    """Rule-first + embedding prototype similarity intent classifier."""
    matches: list[tuple[str, float, str]] = []
    for intent, patterns in INTENT_RULES.items():
        for pattern, reason, conf in patterns:
            if pattern.search(phrase):
                matches.append((intent, conf, reason))
                break

    if len(matches) == 1:
        intent, conf, reason = matches[0]
        return intent, conf, reason, conf < 0.60

    if len(matches) > 1:
        matches.sort(key=lambda x: x[1], reverse=True)
        top_intent, top_conf, top_reason = matches[0]
        adjusted_conf = round(max(0.55, top_conf - 0.12), 3)
        return (
            top_intent,
            adjusted_conf,
            f"Mixed signals ({top_reason}; also matched {matches[1][0]})",
            adjusted_conf < 0.60,
        )

    # Embedding similarity fallback against intent prototypes
    vecs = embed_texts([phrase] + list(INTENT_PROTOTYPES.values()))
    p_vec = vecs[0]
    scores = {
        label: cosine_similarity(p_vec, proto_vec)
        for label, proto_vec in zip(INTENT_PROTOTYPES.keys(), vecs[1:])
    }
    best_intent = max(scores, key=lambda k: scores[k])
    best_sim = scores[best_intent]
    second_sim = sorted(scores.values(), reverse=True)[1]
    margin = max(0.0, best_sim - second_sim)

    if best_sim <= 0.05:
        conf = 0.45
        return (
            "informational",
            conf,
            "No rule match and low prototype similarity; defaulted to informational",
            True,
        )

    conf = round(min(0.75, 0.48 + margin * 1.5 + best_sim * 0.25), 3)
    return (
        best_intent,
        conf,
        f"Embedding prototype similarity ({best_intent}: {best_sim:.2f})",
        conf < 0.60,
    )


async def classify_intent(
    phrase: str, llm_client: LLMClient | None = None
) -> tuple[str, float, str, bool]:
    intent, conf, reason, needs_review = classify_intent_sync(phrase)
    if needs_review and llm_client is not None and llm_client.is_enabled:
        prompt = (
            "Classify the search intent of this keyword into one of: "
            "informational, navigational, commercial, transactional.\n"
            f"{wrap_untrusted_text('keyword', phrase, 255)}\n"
            'Return JSON: {"intent": "...", "confidence": 0.0-1.0, "reason": "..."}'
        )
        res = await llm_client.complete_json("SEO search intent classifier.", prompt)
        if res and res.get("intent") in INTENT_LABELS:
            llm_conf = float(res.get("confidence", 0.65))
            llm_intent = str(res["intent"])
            llm_reason = str(res.get("reason", "LLM classification"))[:255]
            return llm_intent, llm_conf, llm_reason, llm_conf < 0.60
    return intent, conf, reason, needs_review


def cluster_keywords(
    phrases: list[str],
    embeddings: list[list[float]],
    similarity_threshold: float = 0.35,
) -> dict[str, Any]:
    """
    Agglomerative average-linkage cosine clustering that keeps outliers separate.
    Returns {"clusters": [...], "outliers": [...]}.
    """
    n = len(phrases)
    if n == 0:
        return {"clusters": [], "outliers": []}

    # Precompute pairwise similarity matrix
    sim_matrix: list[list[float]] = [[0.0] * n for _ in range(n)]
    for i in range(n):
        sim_matrix[i][i] = 1.0
        for j in range(i + 1, n):
            s = cosine_similarity(embeddings[i], embeddings[j])
            sim_matrix[i][j] = s
            sim_matrix[j][i] = s

    groups: list[list[int]] = [[i] for i in range(n)]

    while len(groups) > 1:
        best_sim = -1.0
        best_pair = (-1, -1)
        for i in range(len(groups)):
            for j in range(i + 1, len(groups)):
                # Average linkage similarity
                pair_sims = [
                    sim_matrix[a][b] for a in groups[i] for b in groups[j]
                ]
                avg_sim = sum(pair_sims) / len(pair_sims)
                if avg_sim > best_sim:
                    best_sim = avg_sim
                    best_pair = (i, j)

        if best_sim < similarity_threshold or best_pair == (-1, -1):
            break

        i, j = best_pair
        merged = groups[i] + groups[j]
        groups = [g for idx, g in enumerate(groups) if idx not in (i, j)]
        groups.append(merged)

    clusters_out: list[dict[str, Any]] = []
    outliers: list[int] = []

    for g in groups:
        if len(g) == 1:
            outliers.append(g[0])
            continue

        # Compute centroid and cohesion
        dim = len(embeddings[0])
        centroid = [sum(embeddings[idx][d] for idx in g) / len(g) for d in range(dim)]
        rep_idx = max(g, key=lambda idx: cosine_similarity(embeddings[idx], centroid))

        pair_sims = [
            sim_matrix[g[a]][g[b]]
            for a in range(len(g))
            for b in range(a + 1, len(g))
        ]
        cohesion = round(sum(pair_sims) / len(pair_sims), 4) if pair_sims else 1.0

        clusters_out.append(
            {
                "label": phrases[rep_idx].title(),
                "representative_keyword": phrases[rep_idx],
                "cohesion_score": cohesion,
                "member_indices": g,
            }
        )

    clusters_out.sort(key=lambda c: len(c["member_indices"]), reverse=True)
    return {"clusters": clusters_out, "outliers": outliers}


def evaluate_intent_classifier(samples: list[dict[str, str]]) -> dict[str, Any]:
    """Evaluate intent classifier against a hand-labelled dataset."""
    confusion: dict[str, dict[str, int]] = {
        true_lbl: {pred_lbl: 0 for pred_lbl in INTENT_LABELS}
        for true_lbl in INTENT_LABELS
    }
    for item in samples:
        true_lbl = item["intent"]
        pred_lbl, _, _, _ = classify_intent_sync(item["phrase"])
        confusion[true_lbl][pred_lbl] += 1

    per_class: dict[str, dict[str, float]] = {}
    f1_scores: list[float] = []
    total_correct = 0

    for lbl in INTENT_LABELS:
        tp = confusion[lbl][lbl]
        total_correct += tp
        fp = sum(confusion[other][lbl] for other in INTENT_LABELS if other != lbl)
        fn = sum(confusion[lbl][other] for other in INTENT_LABELS if other != lbl)
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
        per_class[lbl] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "support": tp + fn,
        }
        f1_scores.append(f1)

    accuracy = total_correct / len(samples) if samples else 0.0
    macro_f1 = sum(f1_scores) / len(f1_scores) if f1_scores else 0.0

    return {
        "total_samples": len(samples),
        "accuracy": round(accuracy, 4),
        "macro_f1": round(macro_f1, 4),
        "per_class": per_class,
        "confusion_matrix": confusion,
    }
