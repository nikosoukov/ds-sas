from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from oca_helpers import fixed_width
from oca_helpers.layout import field_table, load_layout, to_colspecs, validate_layout

CONFIG = Path(__file__).resolve().parents[1] / "config"


def test_to_colspecs_converts_sas_positions():
    assert to_colspecs([{"start": 11, "length": 4}]) == [(10, 14)]
    assert to_colspecs([{"start": 1, "length": 10}]) == [(0, 10)]


def test_shipped_layouts_are_valid():
    earnings = load_layout(CONFIG / "earnings_layout.json")
    interface = load_layout(CONFIG / "interface_layout.json")
    assert earnings["record_length"] == 53
    assert interface["record_length"] == 40
    table = field_table(earnings)
    assert table.loc[table["field"] == "birth_year", "python_colspec"].item() == "(10, 14)"


def test_validate_layout_rejects_overlap_and_overflow():
    base = {"record_length": 10, "fields": [{"name": "a", "start": 1, "length": 5, "type": "char"}]}
    overlap = {**base, "fields": base["fields"] + [{"name": "b", "start": 4, "length": 3, "type": "char"}]}
    with pytest.raises(ValueError, match="overlap"):
        validate_layout(overlap)
    overflow = {**base, "fields": [{"name": "a", "start": 8, "length": 5, "type": "char"}]}
    with pytest.raises(ValueError, match="past record length"):
        validate_layout(overflow)


def _earnings_frame():
    return pd.DataFrame(
        {
            "person_id": ["P000000001", "P000000002", "P000000003"],
            "birth_year": [1980, 1991, 2001],
            "sex": ["M", "F", "M"],
            "province": ["ON", "QC", "BC"],
            "record_year": [2025, 2025, 2025],
            "empl_earn": [52341.17, np.nan, -1234.5],
            "self_earn": [0.0, 30000.0, 0.0],
            "contrib_ee": [1.23456, 0.125, 3380.85],
            "status": ["A", " ", "D"],
        }
    )


def test_write_then_parse_round_trips_and_keeps_record_length(tmp_path):
    layout = load_layout(CONFIG / "earnings_layout.json")
    path = tmp_path / "earnings.txt"
    written = fixed_width.write(_earnings_frame(), layout, path)
    assert written == 3
    lengths = fixed_width.check_record_lengths(path, 53)
    assert dict(lengths) == {53: 3}

    back = fixed_width.parse(path, layout)
    assert list(back["line_no"]) == [1, 2, 3]
    assert back.loc[0, "empl_earn"] == pytest.approx(52341.17)
    assert np.isnan(back.loc[1, "empl_earn"])  # blank field becomes missing
    assert back.loc[2, "empl_earn"] == pytest.approx(-1234.5)
    assert back.loc[0, "status"] == "A" and pd.isna(back.loc[1, "status"])


def test_numerics_are_right_aligned_with_fixed_decimals_and_half_up(tmp_path):
    layout = load_layout(CONFIG / "earnings_layout.json")
    path = tmp_path / "earnings.txt"
    fixed_width.write(_earnings_frame(), layout, path)
    first, second = path.read_text(encoding="ascii").splitlines()[:2]
    assert first[21:32] == "   52341.17"  # empl_earn, positions 22-32
    assert second[43:52] == "     0.13"  # contrib_ee of 0.125 rounds half up to 0.13
    assert first[43:52] == "     1.23"


def test_write_raises_on_overflow(tmp_path):
    layout = load_layout(CONFIG / "earnings_layout.json")
    frame = _earnings_frame()
    frame.loc[0, "contrib_ee"] = 10_000_000.0  # 11 characters do not fit in the 9-character field
    with pytest.raises(OverflowError, match="contrib_ee"):
        fixed_width.write(frame, layout, tmp_path / "bad.txt")


def test_parse_rejects_lines_of_wrong_length(tmp_path):
    layout = load_layout(CONFIG / "earnings_layout.json")
    path = tmp_path / "short.txt"
    path.write_text("P000000001" + " " * 10 + "\n", encoding="ascii")
    with pytest.raises(ValueError, match="unexpected length"):
        fixed_width.parse(path, layout)


def test_interface_layout_trailer_and_detail_are_40_characters(tmp_path):
    layout = load_layout(CONFIG / "interface_layout.json")
    frame = pd.DataFrame(
        {
            "rec_type": ["D", "T"],
            "province": ["ON", None],
            "sex": ["F", None],
            "age_band": ["02", None],
            "proj_year": [2026, np.nan],
            "scenario": ["B", None],
            "n_persons": [1234, 1],
            "contrib_total": [5678.9, 5678.9],
            "filler": [None, None],
        }
    )
    path = tmp_path / "iface.txt"
    fixed_width.write(frame, layout, path)
    assert dict(fixed_width.check_record_lengths(path, 40)) == {40: 2}
