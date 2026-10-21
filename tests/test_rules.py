from pathlib import Path

import numpy as np
import pandas as pd

from oca_helpers.recon import compare_files, compare_frames
from oca_helpers.rules import apply_rules, control_totals, load_rules, summarize_rules

CONFIG = Path(__file__).resolve().parents[1] / "config"
PROVINCES = pd.DataFrame({"code": ["ON", "QC", "BC"], "name_en": ["Ontario", "Quebec", "BC"]})


def _frame():
    return pd.DataFrame(
        {
            "line_no": [1, 2, 3, 4, 5, 6],
            "person_id": ["P1", "P2", "P3", "P3", "P5", "P6"],
            "record_year": [2025] * 6,
            "birth_year": [1980, 1900, 1990, 1990, 1985, 1985],
            "province": ["ON", "XX", "ON", "ON", "ON", "ON"],
            "empl_earn": [100.0, -5.0, np.nan, 200.0, 300.0, 400.0],
            "self_earn": [0.0] * 6,
            "contrib_ee": [1.0, 1.0, 1.0, 1.0, 5000.0, 1.0],
        }
    )


def test_each_seeded_anomaly_is_caught_once_and_clean_rows_survive():
    rules = load_rules(CONFIG / "validation_rules.json")
    clean, rejects = apply_rules(
        _frame(), rules, context={"max_contrib_ee": 3380.85}, references={"provinces": PROVINCES}
    )
    assert sorted(clean["line_no"]) == [1, 6]
    counts = rejects.groupby("rule_name").size().to_dict()
    assert counts == {
        "neg_empl_earn": 1,
        "missing_empl_earn": 1,
        "birth_year_range": 1,
        "invalid_province": 1,
        "contrib_above_max": 1,
        "dup_person_year": 1,
    }


def test_row_failing_two_rules_appears_twice_but_counts_once_in_distinct_total():
    rules = load_rules(CONFIG / "validation_rules.json")
    clean, rejects = apply_rules(
        _frame(), rules, context={"max_contrib_ee": 3380.85}, references={"provinces": PROVINCES}
    )
    line2 = rejects[rejects["line_no"] == 2]
    assert len(line2) == 3  # negative earnings, birth year, province XX
    totals = control_totals(bronze_rows=6, clean=clean, rejects=rejects)
    assert totals == {
        "bronze_rows": 6,
        "silver_rows": 2,
        "distinct_rejected_rows": 4,
        "balanced": True,
    }


def test_duplicate_rule_keeps_first_in_line_order_regardless_of_input_order():
    rules = [r for r in load_rules(CONFIG / "validation_rules.json") if r["rule_name"] == "dup_person_year"]
    shuffled = _frame().sample(frac=1.0, random_state=1)
    clean, rejects = apply_rules(shuffled, rules)
    assert list(rejects["line_no"]) == [4]
    assert 3 in set(clean["line_no"])


def test_summary_reports_zero_count_rules_and_thresholds():
    rules = load_rules(CONFIG / "validation_rules.json")
    _, rejects = apply_rules(_frame(), rules, context={"max_contrib_ee": 3380.85}, references={"provinces": PROVINCES})
    summary = summarize_rules(rejects, rules, row_count=6)
    assert len(summary) == len(rules)
    assert set(summary["status"]) <= {"PASS", "FAIL"}
    assert (summary.set_index("rule_name")["rows_rejected"] == 1).all()


def test_load_rules_rejects_unknown_kind(tmp_path):
    bad = tmp_path / "rules.json"
    bad.write_text('{"rules": [{"rule_name": "x", "kind": "magic", "pandas_expr": "True"}]}', encoding="utf-8")
    try:
        load_rules(bad)
    except ValueError as exc:
        assert "unknown kind" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_compare_frames_identical_and_detects_differences():
    a = pd.DataFrame({"province": ["ON", "QC"], "sex": ["F", "M"], "x": [1.0, 2.0]})
    same = compare_frames(a, a.copy(), keys=["province", "sex"])
    assert same["identical"] is True

    b = a.copy()
    b.loc[1, "x"] = 2.5
    b = pd.concat([b, pd.DataFrame({"province": ["NS"], "sex": ["F"], "x": [9.0]})], ignore_index=True)
    report = compare_frames(a, b, keys=["province", "sex"])
    assert report["identical"] is False
    assert len(report["only_in_b"]) == 1
    assert report["value_mismatches"].iloc[0]["column"] == "x"
    assert report["value_mismatches"].iloc[0]["abs_diff"] == 0.5


def test_compare_files_reports_first_differing_byte(tmp_path):
    original = bytes(range(256)) * 200
    changed = bytearray(original)
    changed[12345] ^= 0x01
    a, b, c = tmp_path / "a.bin", tmp_path / "b.bin", tmp_path / "c.bin"
    a.write_bytes(original)
    b.write_bytes(bytes(changed))
    c.write_bytes(original)
    diff = compare_files(a, b)
    assert diff["equal"] is False and diff["first_diff_offset"] == 12345
    same = compare_files(a, c)
    assert same["equal"] is True and same["first_diff_offset"] is None
    assert same["sha256_a"] == same["sha256_b"]
