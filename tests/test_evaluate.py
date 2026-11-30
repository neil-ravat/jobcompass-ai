import math
from copy import deepcopy
from datetime import timedelta, timezone

import pytest

from jobcompass.evaluate import EVALUATION_FINGERPRINT_VERSION, evaluate, evaluation_fingerprint, ndcg_at_k, precision_at_k
from jobcompass.normalize import normalize_job
from jobcompass.semantic import content_hash


@pytest.fixture
def labeled_snapshot(raw_job, now):
    row = {**normalize_job(raw_job, now).to_record(), "status": "open", "is_active": True, "status_checked_at": now.isoformat()}
    snapshot = {"records": [row], "run_at": now.isoformat()}
    labels = {"source": "himalayas", "label_source": "synthetic unit test only",
              "fingerprint_version": EVALUATION_FINGERPRINT_VERSION, "snapshot_as_of": now.isoformat(),
              "corpus": {row["source_id"]: evaluation_fingerprint(row)},
              "cases": [{"id": "python", "params": {"q": "python"}, "relevance": {row["source_id"]: 3}}]}
    return snapshot, labels


def test_metrics_use_real_rank_positions_and_fixed_k():
    assert precision_at_k([3], 3) == pytest.approx(1/3)
    assert precision_at_k([], 3) == 0
    assert ndcg_at_k([3, 2, 0], [0, 2, 3], 3) == 1
    assert ndcg_at_k([0, 3], [3, 0], 2) == pytest.approx(1/math.log2(3))
    assert ndcg_at_k([], [0, 0], 3) is None
    with pytest.raises(ValueError):
        precision_at_k([1], 0)


def test_evaluation_requires_current_corpus_and_complete_labels(labeled_snapshot):
    snapshot, labels = labeled_snapshot
    row = snapshot["records"][0]
    result = evaluate(snapshot, labels, k=1)
    assert result["macro_precision_at_k"] == result["macro_ndcg_at_k"] == 1
    labels["cases"][0]["relevance"] = {}
    with pytest.raises(ValueError, match="explicit relevance"):
        evaluate(snapshot, labels)
    labels["corpus"][row["source_id"]] = "outdated"
    with pytest.raises(ValueError, match="corpus changed"):
        evaluate(snapshot, labels)


def test_salary_change_invalidates_evaluation_labels(labeled_snapshot):
    snapshot, labels = labeled_snapshot
    row = snapshot["records"][0]
    embedding_hash = content_hash(row)
    row["salary_min"] = "50000"
    assert content_hash(row) == embedding_hash
    with pytest.raises(ValueError, match="corpus changed"):
        evaluate(snapshot, labels)


@pytest.mark.parametrize("field,value", [
    ("salary_max", "90000"), ("currency", "INR"), ("salary_period", "annual"),
    ("location_restrictions", []), ("timezone_restrictions", [-5]), ("remote_type", "onsite"),
    ("employment_type", "Contract"), ("seniority", ["Senior"]),
    ("expires_at", "2026-11-17T00:00:00+00:00"), ("expiry_state", "invalid"),
    ("status", "closed"), ("is_active", False), ("status_checked_at", None),
    ("source_updated_at", None), ("title", "Changed title"), ("company", "Changed employer"),
    ("excerpt", "Changed excerpt"), ("description_html", "Changed description"),
    ("categories", ["New category"]), ("application_url", "https://example.invalid/apply"),
    ("source", "other"), ("source_id", "other"),
])
def test_retrieval_inputs_invalidate_labels_in_both_modes(labeled_snapshot, monkeypatch, field, value):
    snapshot, labels = labeled_snapshot
    # Validation must happen before hybrid/model work or metric calculation.
    monkeypatch.setattr("jobcompass.evaluate.recommend_semantic", lambda *a: pytest.fail("Invalid labels reached retrieval"))
    snapshot["records"][0][field] = value
    for mode in ("deterministic", "hybrid"):
        with pytest.raises(ValueError, match="corpus changed"):
            evaluate(snapshot, labels, mode=mode)


def test_full_description_fingerprint_is_separate_from_truncated_embedding(labeled_snapshot):
    snapshot, _ = labeled_snapshot
    row = snapshot["records"][0]
    row["description_html"] = "x" * 5000
    changed = {**row, "description_html": row["description_html"] + " python"}
    assert content_hash(row) == content_hash(changed)
    assert evaluation_fingerprint(row) != evaluation_fingerprint(changed)


def test_fingerprint_is_order_stable_and_ignores_bookkeeping(labeled_snapshot):
    snapshot, _ = labeled_snapshot
    row = snapshot["records"][0]
    reordered = dict(reversed(list(row.items())))
    reordered.update(fetched_at="later", first_seen_at="later", last_seen_at="later")
    reordered["raw_payload"] = {**row["raw_payload"], "unused_source_metadata": "changed"}
    assert evaluation_fingerprint(row) == evaluation_fingerprint(reordered)


def test_legacy_expiry_diagnostics_are_fingerprinted(labeled_snapshot):
    snapshot, _ = labeled_snapshot
    row = snapshot["records"][0]
    row.pop("expiry_state")
    changed = deepcopy(row)
    changed["validation_issues"].append("expiryDate: invalid value retained in raw_payload")
    assert content_hash(row) == content_hash(changed)
    assert evaluation_fingerprint(row) != evaluation_fingerprint(changed)


def test_evaluation_clock_is_bound_to_labels(labeled_snapshot, now):
    snapshot, labels = labeled_snapshot
    snapshot["run_at"] = (now + timedelta(minutes=10)).isoformat()
    with pytest.raises(ValueError, match="snapshot time changed"):
        evaluate(snapshot, labels)
    snapshot["run_at"] = now.astimezone(timezone(timedelta(hours=5, minutes=30))).isoformat()
    assert evaluate(snapshot, labels, k=1)["macro_precision_at_k"] == 1
    snapshot["run_at"] = now.replace(tzinfo=None).isoformat()
    with pytest.raises(ValueError, match="timezone"):
        evaluate(snapshot, labels)


def test_historical_embedding_hash_labels_are_rejected_without_relabeling(labeled_snapshot):
    snapshot, labels = labeled_snapshot
    # Reproduce the old contract using synthetic test labels, never real listings.
    labels.pop("fingerprint_version")
    labels.pop("snapshot_as_of")
    labels["corpus"] = {row["source_id"]: content_hash(row) for row in snapshot["records"]}
    before = deepcopy(labels)
    with pytest.raises(ValueError, match="fingerprint version changed"):
        evaluate(snapshot, labels)
    assert labels == before
