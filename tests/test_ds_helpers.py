import numpy as np
import pandas as pd

from ds_helpers.cleaning import PRODUCT_TYPES, clean_loan_book
from ds_helpers.metrics import drift_status, evaluate_binary, ks_statistic, population_stability_index
from ds_helpers.runlog import list_sink, log_stage
from ds_helpers.tracking import STANDARD_TAG_KEYS, standard_tags


def test_clean_loan_book_matches_wrangler_steps():
    df = pd.DataFrame(
        {
            "loan_id": ["L1", "L2", "L2", "L3", "L4"],
            "employment_type": ["Salaried ", "SALARIED", "SALARIED", "Self-Employed", "retired"],
            "annual_income": [50_000.0, np.nan, np.nan, 70_000.0, 90_000.0],
            "product_type": ["card", "auto", "auto", "mortgage", "personal"],
        }
    )
    out = clean_loan_book(df)
    assert out["loan_id"].duplicated().sum() == 0
    assert sorted(out["employment_type"].unique()) == ["retired", "salaried", "self_employed"]
    assert out["annual_income"].isna().sum() == 0
    assert out.loc[out["loan_id"] == "L2", "annual_income"].item() == 70_000.0  # median of 50k, 70k, 90k
    for product in PRODUCT_TYPES:
        assert f"product_type_{product}" in out.columns
    assert out["product_type"].tolist() == ["card", "auto", "mortgage", "personal"]


def test_ks_statistic_perfect_and_random_separation():
    y = np.array([0, 0, 0, 1, 1, 1])
    assert ks_statistic(y, np.array([0.1, 0.2, 0.3, 0.7, 0.8, 0.9])) == 1.0
    rng = np.random.default_rng(0)
    assert ks_statistic(rng.integers(0, 2, 5000), rng.random(5000)) < 0.1


def test_evaluate_binary_returns_expected_keys():
    rng = np.random.default_rng(1)
    y = rng.integers(0, 2, 2000)
    p = np.clip(0.3 * y + 0.35 * rng.random(2000), 0, 1)
    metrics = evaluate_binary(y, p)
    assert set(metrics) == {"auc", "pr_auc", "log_loss", "ks", "n", "base_rate"}
    assert metrics["auc"] > 0.6 and metrics["n"] == 2000


def test_psi_is_zero_for_same_distribution_and_large_for_shift():
    rng = np.random.default_rng(2)
    ref = rng.beta(2, 20, 20_000)
    assert population_stability_index(ref, rng.beta(2, 20, 20_000)) < 0.01
    assert population_stability_index(ref, rng.beta(6, 10, 20_000)) > 0.25


def test_drift_status_thresholds():
    assert drift_status(0.05) == "ok"
    assert drift_status(0.1) == "warn"
    assert drift_status(0.25) == "fail"


def test_standard_tags_have_exactly_the_five_keys(monkeypatch):
    monkeypatch.delenv("GIT_COMMIT", raising=False)
    tags = standard_tags("nsoukoff", "training demo", 3, "raw")
    assert tuple(tags) == STANDARD_TAG_KEYS
    assert tags["git_commit"] == "n/a" and tags["data_version"] == "3"


def test_log_stage_builds_record_and_calls_sink():
    rows = []
    record = log_stage("clean", 1234, 2.34567, list_sink(rows), run_id="r1")
    assert rows == [record]
    assert record["rows"] == 1234 and record["seconds"] == 2.346 and record["run_id"] == "r1"
    assert "logged_at" in record
