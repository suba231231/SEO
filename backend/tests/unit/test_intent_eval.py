import json
from pathlib import Path

from app.services.embeddings import embed_texts
from app.services.keywords import (
    classify_intent_sync,
    cluster_keywords,
    evaluate_intent_classifier,
)


def test_intent_classifier_evaluation_on_120_keywords() -> None:
    eval_path = Path(__file__).resolve().parents[1] / "fixtures" / "intent_eval_set.json"
    dataset = json.loads(eval_path.read_text(encoding="utf-8"))
    assert len(dataset) >= 100

    report = evaluate_intent_classifier(dataset)
    print("\n=== Intent Classifier Evaluation Report ===")
    print(json.dumps(report, indent=2))

    assert report["accuracy"] >= 0.85
    assert report["macro_f1"] >= 0.85


def test_ambiguous_keyword_flagged_needs_review() -> None:
    intent, conf, reason, needs_review = classify_intent_sync("xyzzy plugh")
    assert intent in {"informational", "navigational", "commercial", "transactional"}
    assert conf < 0.60
    assert needs_review is True
    assert reason


def test_clustering_keeps_outliers_separate() -> None:
    phrases = [
        "cloud security posture",
        "cloud security posture management",
        "cloud security compliance",
        "quantum banana recipe",
    ]
    embeddings = embed_texts(phrases)
    res = cluster_keywords(phrases, embeddings, similarity_threshold=0.35)
    assert len(res["clusters"]) >= 1
    outlier_phrases = [phrases[i] for i in res["outliers"]]
    assert "quantum banana recipe" in outlier_phrases
