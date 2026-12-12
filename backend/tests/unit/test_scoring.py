from types import SimpleNamespace
from app.services.scoring import (
    compute_priority_score,
    compute_site_health_score,
    estimate_page_value,
    priority_band_for_score,
)


def test_priority_score_formula_and_bands() -> None:
    score, band, breakdown = compute_priority_score(
        business_impact=1.0,
        severity="critical",
        reach=1.0,
        ease=1.0,
        confidence=1.0,
    )
    assert score == 100.0
    assert band == "Critical"
    assert breakdown["business_impact"] == 1.0

    score2, band2, _ = compute_priority_score(
        business_impact=0.5,
        severity="medium",
        reach=0.2,
        ease=0.8,
        confidence=0.9,
    )
    # 100 * (0.4*0.5 + 0.25*0.5 + 0.2*0.2 + 0.15*0.8) * 0.9 = 100 * (0.2 + 0.125 + 0.04 + 0.12) * 0.9 = 43.65
    assert score2 == 43.65
    assert band2 == "Medium"

    assert priority_band_for_score(75.0) == "Critical"
    assert priority_band_for_score(55.0) == "High"
    assert priority_band_for_score(35.0) == "Medium"
    assert priority_band_for_score(34.9) == "Low"


def test_sitewide_block_always_critical() -> None:
    score, band, breakdown = compute_priority_score(
        business_impact=0.1,
        severity="low",
        reach=0.1,
        ease=0.1,
        confidence=0.5,
        is_sitewide_block=True,
    )
    assert band == "Critical"
    assert score >= 85.0
    assert breakdown["sitewide_block_override"] is True


def test_estimate_page_value_and_health_score() -> None:
    defaults = {"pricing": 1.0, "blog": 0.5, "legal": 0.1}
    assert estimate_page_value(["https://example.com/pricing"], defaults) == 1.0
    assert estimate_page_value(["https://example.com/blog/post-1"], defaults) == 0.5

    issues = [
        SimpleNamespace(severity="high", status="open", affected_urls=["a", "b"]),
        SimpleNamespace(severity="low", status="verified_fixed", affected_urls=["a"]),
    ]
    health = compute_site_health_score(issues, total_pages=10)
    assert 80.0 <= health < 100.0
