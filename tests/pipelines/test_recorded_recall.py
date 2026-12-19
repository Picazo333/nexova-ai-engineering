"""Recompute the recorded retrieval score without calling a remote model."""
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "docs/rag/evidence/llm-live-rerun-70dd6b4/recall-report.json"


def test_recorded_recall_matches_gold_queries():
    gold = json.loads((ROOT / "data/eval/test-queries.json").read_text(encoding="utf-8"))
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    expected = {q["id"]: q["expected_source_document"] for q in gold["queries"]}
    rows = report["rows"]
    assert len(expected) == len(gold["queries"]) == len(rows) == report["queries"]
    assert len(expected) >= 8 and gold["recall_k"] == 3
    assert {row["id"] for row in rows} == set(expected)
    hits = 0
    for row in rows:
        match = expected[row["id"]] in row["top_sources"][:3]
        assert row["hit"] == match, row["id"]
        hits += int(match)
    assert hits == report["hits"]
    assert hits / len(rows) == report["recall_at_3"]
    assert hits / len(rows) >= max(0.8, gold["minimum_recall"])
