"""End-to-end check of the Part II logic: parse, validate, statistics and projection against the references.

This mirrors what the notebooks do, in pandas, so the expected outputs are known before anything runs in Fabric.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from data_gen.gen_oca_files import PROVINCES, build_all, plan_parameters
from oca_helpers import fixed_width
from oca_helpers.layout import load_layout
from oca_helpers.projection import age_band, project_groups
from oca_helpers.recon import compare_files, compare_frames
from oca_helpers.rules import apply_rules, control_totals, load_rules
from oca_helpers.sas_compat import round_half_up, sas_sum

REPO = Path(__file__).resolve().parents[1]
CONFIG = REPO / "config"


def test_part2_pipeline_reproduces_reference_outputs(tmp_path):
    lake = tmp_path / "lake"
    summary = build_all(lake, CONFIG, n_earnings=60_000, n_cra=5_000)
    assert summary["expected_counts"]["clean_rows"] == 45_000

    layout = load_layout(CONFIG / "earnings_layout.json")
    bronze = fixed_width.parse(lake / "Files" / "raw" / "esdc" / "earnings_2025.txt", layout)
    assert len(bronze) == 60_000

    plan = plan_parameters()
    a25 = plan[(plan["year"] == 2025) & (plan["scenario"] == "A")].iloc[0]
    max_contrib = float(round_half_up(a25["contribution_rate_ee"] * (a25["max_pensionable_earnings"] - a25["basic_exemption"]), 2))
    rules = load_rules(CONFIG / "validation_rules.json")
    clean, rejects = apply_rules(bronze, rules, context={"max_contrib_ee": max_contrib}, references={"provinces": PROVINCES})
    totals = control_totals(len(bronze), clean, rejects)
    assert totals["balanced"] is True
    rule_counts = rejects.groupby("rule_name").size().to_dict()
    assert rule_counts == {k: v for k, v in summary["expected_counts"].items() if k not in {"rows", "clean_rows"}}

    silver = clean.assign(total_earn=sas_sum(clean["empl_earn"], clean["self_earn"]))
    silver = silver.assign(age_band=age_band(silver["birth_year"].to_numpy(), 2025))

    grouped = silver.groupby(["province", "sex"])
    stats = pd.DataFrame(
        {
            "n": grouped["total_earn"].count().astype(int),
            "mean_total_earn": round_half_up(grouped["total_earn"].mean(), 2),
            "median_contrib_ee": round_half_up(grouped["contrib_ee"].median(), 2),
            "sum_contrib_ee": round_half_up(grouped["contrib_ee"].sum(), 2),
        }
    ).reset_index()
    reference = pd.read_csv(lake / "Files" / "reference" / "stats_2025_reference.csv")
    report = compare_frames(stats, reference, ["province", "sex"], rtol=1e-9, atol=0.005)
    assert report["identical"], report["value_mismatches"].head()

    groups = (
        silver.groupby(["province", "sex", "age_band"])
        .agg(n=("total_earn", "count"), total_sum=("total_earn", "sum"))
        .reset_index()
    )
    groups["mean_total_earn"] = round_half_up(groups["total_sum"] / groups["n"], 2)
    projection = project_groups(groups, plan, "B")
    details = projection.assign(rec_type="D", filler=None)
    trailer = pd.DataFrame(
        [
            {
                "rec_type": "T",
                "province": None,
                "sex": None,
                "age_band": None,
                "proj_year": np.nan,
                "scenario": None,
                "n_persons": len(details),
                "contrib_total": round(float(details["contrib_total"].sum()), 2),
                "filler": None,
            }
        ]
    )
    interface_layout = load_layout(CONFIG / "interface_layout.json")
    out_path = lake / "Files" / "interface" / "projection_input_2025_B.txt"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fixed_width.write(pd.concat([details, trailer], ignore_index=True), interface_layout, out_path)
    comparison = compare_files(out_path, lake / "Files" / "reference" / "projection_input_2025_B_reference.txt")
    assert comparison["equal"], comparison


def test_python_rounding_breaks_on_some_median_halves(tmp_path):
    """The deliberate wrong-rounding demo needs at least one group where round() and half-up disagree."""
    lake = tmp_path / "lake"
    build_all(lake, CONFIG, n_earnings=60_000, n_cra=5_000)
    layout = load_layout(CONFIG / "earnings_layout.json")
    bronze = fixed_width.parse(lake / "Files" / "raw" / "esdc" / "earnings_2025.txt", layout)
    rules = load_rules(CONFIG / "validation_rules.json")
    clean, _ = apply_rules(bronze, rules, context={"max_contrib_ee": 3380.85}, references={"provinces": PROVINCES})
    medians = clean.groupby(["province", "sex"])["contrib_ee"].median()
    python_round = medians.map(lambda x: round(float(x), 2))
    half_up = round_half_up(medians, 2)
    assert (python_round - half_up).abs().gt(0.001).any()
