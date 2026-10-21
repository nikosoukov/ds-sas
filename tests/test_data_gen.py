import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd

from data_gen import gen_loan_book as loan
from data_gen import gen_oca_files as oca
from oca_helpers import fixed_width
from oca_helpers.layout import load_layout
from oca_helpers.projection import age_band

CONFIG = Path(__file__).resolve().parents[1] / "config"


def test_loan_book_shape_base_rate_and_seeded_issues():
    n = 20_000
    df = loan.generate_loan_book(n=n, seed=7)
    assert len(df) == n
    assert 0.02 <= df["default_12m"].mean() <= 0.04
    assert df["loan_id"].nunique() == n - round(loan.DUPLICATE_RATE * n)
    assert abs((df["balance"] < 0).mean() - loan.NEGATIVE_BALANCE_RATE) < 0.0005
    assert abs(df["annual_income"].isna().mean() - loan.MISSING_INCOME_RATE) < 0.005
    dirty = ~df["employment_type"].isin(list(loan.EMPLOYMENT_WEIGHTS))
    assert abs(dirty.mean() - loan.DIRTY_EMPLOYMENT_RATE) < 0.01
    assert set(df["province"]) <= set(loan.PROVINCE_WEIGHTS)
    assert df["credit_limit"].notna().eq(df["product_type"].isin(["card", "heloc"])).mean() > 0.99
    assert (df["origination_date"] <= dt.date(2025, 6, 30)).all()


def test_loan_book_is_reproducible_with_the_same_seed():
    a = loan.generate_loan_book(n=2_000, seed=99)
    b = loan.generate_loan_book(n=2_000, seed=99)
    pd.testing.assert_frame_equal(a, b)


def test_earnings_counts_are_exact_and_truth_is_capped():
    raw, truth, counts = oca.generate_earnings(n=60_000, seed=5)
    assert counts["clean_rows"] == 60_000 - sum(oca.ANOMALY_COUNTS.values())
    assert int(raw["empl_earn"].isna().sum()) == oca.ANOMALY_COUNTS["missing_empl_earn"]
    assert int((raw["empl_earn"] < 0).sum()) == oca.ANOMALY_COUNTS["neg_empl_earn"]
    assert int((~raw["province"].isin(list(oca.PROVINCES["code"]))).sum()) == oca.ANOMALY_COUNTS["invalid_province"]
    assert len(truth) == counts["clean_rows"]
    assert truth["contrib_cents"].max() <= 338_085  # 3380.85 illustrative maximum


def test_contributions_match_decimal_formula_on_a_sample():
    from decimal import ROUND_HALF_UP, Decimal

    _, truth, _ = oca.generate_earnings(n=60_000, seed=5)
    sample = truth.head(300)
    for _, row in sample.iterrows():
        base = min(Decimal(int(row["total_cents"])) / 100, Decimal(71_800)) - Decimal(3_500)
        expected = max(base, Decimal(0)) * Decimal("0.0495")
        expected_cents = int((expected * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        assert int(row["contrib_cents"]) == expected_cents


def test_earnings_file_is_53_characters_per_line(tmp_path):
    raw, _, _ = oca.generate_earnings(n=20_000, seed=3)
    layout = load_layout(CONFIG / "earnings_layout.json")
    fixed_width.write(raw, layout, tmp_path / "earnings.txt")
    assert dict(fixed_width.check_record_lengths(tmp_path / "earnings.txt", 53)) == {53: 20_000}


def test_generator_anomaly_counts_match_config():
    import json

    config = json.loads((CONFIG / "validation_rules.json").read_text(encoding="utf-8"))
    assert config["expected_reject_counts"] == oca.ANOMALY_COUNTS


def test_plan_parameters_are_illustrative_and_scenario_b_uplift_starts_2026():
    plan = oca.plan_parameters()
    assert plan["is_illustrative"].all()
    b = plan[plan["scenario"] == "B"].set_index("year")["contribution_rate_ee"]
    a = plan[plan["scenario"] == "A"].set_index("year")["contribution_rate_ee"]
    assert b.loc[2025] == a.loc[2025]
    assert round(b.loc[2026] - a.loc[2026], 6) == 0.005
    mpe = plan[plan["scenario"] == "A"].set_index("year")["max_pensionable_earnings"]
    assert mpe.loc[2016] == 55_000 and mpe.loc[2025] == 71_800
    assert (mpe % 100 == 0).all()


def test_age_band_boundaries():
    births = np.array([2007, 1991, 1981, 1971, 1961, 1940])  # ages 18, 34, 44, 54, 64, 85
    assert list(age_band(births, 2025)) == ["01", "02", "03", "04", "05", "06"]
