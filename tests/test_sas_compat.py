import numpy as np
import pandas as pd
import pytest

from oca_helpers.sas_compat import round_half_up, sas_date_to_ts, sas_lt, sas_sum, sort_like_sas


@pytest.mark.parametrize(
    "value, ndigits, expected",
    [
        (2.5, 0, 3.0),
        (-2.5, 0, -3.0),
        (0.125, 2, 0.13),
        (1.005, 2, 1.01),
        (2.675, 2, 2.68),
        (-0.001, 2, 0.0),
        (1234.5, 0, 1235.0),
    ],
)
def test_round_half_up_matches_sas_round(value, ndigits, expected):
    assert round_half_up(value, ndigits) == pytest.approx(expected)


def test_round_half_up_never_moves_large_values_by_a_whole_cent():
    # Regression: a fuzz proportional to magnitude reached 0.5 cent near $5B and rounded everything up.
    assert round_half_up(5_000_000_000.004, 2) == pytest.approx(5_000_000_000.00, abs=1e-6)
    assert round_half_up(5_000_000_000.0, 2) == pytest.approx(5_000_000_000.0, abs=1e-6)
    assert round_half_up(123_456_789.994, 2) == pytest.approx(123_456_789.99, abs=1e-6)


def test_round_half_up_differs_from_python_round_on_halves():
    assert round(0.125, 2) == 0.12  # banker's rounding on an exact binary half
    assert round_half_up(0.125, 2) == pytest.approx(0.13)


def test_round_half_up_keeps_nan_and_vectorises():
    result = round_half_up(np.array([2.5, np.nan, -2.5]), 0)
    assert result[0] == 3.0 and np.isnan(result[1]) and result[2] == -3.0


def test_round_half_up_preserves_series_index():
    s = pd.Series([0.125, 1.005], index=["a", "b"])
    out = round_half_up(s, 2)
    assert list(out.index) == ["a", "b"]
    assert out["a"] == pytest.approx(0.13) and out["b"] == pytest.approx(1.01)


def test_sas_sum_ignores_missing_and_is_missing_only_if_all_missing():
    a = pd.Series([np.nan, np.nan, 2.0])
    b = pd.Series([1.0, np.nan, 3.0])
    out = sas_sum(a, b)
    assert out.iloc[0] == 1.0
    assert np.isnan(out.iloc[1])
    assert out.iloc[2] == 5.0


def test_sas_lt_treats_missing_as_smallest():
    assert bool(sas_lt(np.nan, 0.0)) is True
    assert bool(sas_lt(5.0, np.nan)) is False
    assert bool(sas_lt(np.nan, np.nan)) is False
    assert list(sas_lt(np.array([-5.0, np.nan, 10.0]), 0.0)) == [True, True, False]


def test_pandas_lt_differs_from_sas_lt_on_missing():
    x = np.array([-5.0, np.nan, 10.0])
    assert list(x < 0) == [True, False, False]  # pandas
    assert list(sas_lt(x, 0.0)) == [True, True, False]  # SAS


def test_sort_like_sas_puts_missing_first_and_is_stable():
    df = pd.DataFrame({"k": [3.0, np.nan, 1.0, np.nan], "tag": ["a", "b", "c", "d"]})
    out = sort_like_sas(df, ["k"])
    assert list(out["tag"]) == ["b", "d", "c", "a"]


def test_sas_date_epoch_conversions():
    assert sas_date_to_ts(0) == pd.Timestamp("1960-01-01")
    assert sas_date_to_ts(23742) == pd.Timestamp("2025-01-01")
