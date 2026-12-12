from typing import Any
from urllib.parse import urlparse

SEVERITY_SCORES = {
    "critical": 1.0,
    "high": 0.75,
    "medium": 0.50,
    "low": 0.25,
}

INTENT_VALUES = {
    "transactional": 1.0,
    "commercial": 0.8,
    "informational": 0.5,
    "navigational": 0.3,
}


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def priority_band_for_score(score: float) -> str:
    if score >= 75.0:
        return "Critical"
    if score >= 55.0:
        return "High"
    if score >= 35.0:
        return "Medium"
    return "Low"


def estimate_page_value(
    urls: list[str], business_value_defaults: dict[str, float]
) -> float:
    if not urls:
        return 0.6
    values: list[float] = []
    for url in urls:
        path = (urlparse(url).path or "/").lower()
        matched = 0.6
        if path in {"/", ""}:
            matched = float(business_value_defaults.get("product", 0.9))
        else:
            for key, weight in business_value_defaults.items():
                if f"/{key.lower()}" in path:
                    matched = float(weight)
                    break
        values.append(clamp01(matched))
    return round(max(values), 4)


def compute_priority_score(
    *,
    business_impact: float,
    severity: str,
    reach: float,
    ease: float,
    confidence: float,
    is_sitewide_block: bool = False,
) -> tuple[float, str, dict[str, Any]]:
    bi = clamp01(business_impact)
    sev = SEVERITY_SCORES.get(severity.lower(), 0.5)
    rch = clamp01(reach)
    es = clamp01(ease)
    conf = clamp01(confidence)

    raw_score = 100.0 * (0.40 * bi + 0.25 * sev + 0.20 * rch + 0.15 * es) * conf
    score = round(raw_score, 2)
    band = priority_band_for_score(score)

    if is_sitewide_block:
        score = max(score, 85.0)
        band = "Critical"

    breakdown = {
        "business_impact": round(bi, 4),
        "severity": round(sev, 4),
        "reach": round(rch, 4),
        "ease": round(es, 4),
        "confidence": round(conf, 4),
        "sitewide_block_override": is_sitewide_block,
        "formula": "100 * (0.40*BusinessImpact + 0.25*Severity + 0.20*Reach + 0.15*Ease) * Confidence",
    }
    return score, band, breakdown


def compute_site_health_score(
    issues: list[Any], total_pages: int
) -> float:
    if total_pages <= 0:
        return 100.0
    penalty_weights = {"critical": 18.0, "high": 10.0, "medium": 5.0, "low": 2.0}
    total_penalty = 0.0
    for issue in issues:
        status = getattr(issue, "status", "open")
        if status in {"fixed", "verified_fixed", "ignored"}:
            continue
        sev = getattr(issue, "severity", "medium").lower()
        affected = len(getattr(issue, "affected_urls", []) or [])
        ratio = min(1.0, max(0.2, affected / max(total_pages, 1)))
        total_penalty += penalty_weights.get(sev, 5.0) * ratio
    return round(max(0.0, 100.0 - total_penalty), 1)
