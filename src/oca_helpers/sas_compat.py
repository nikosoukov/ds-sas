"""SAS semantics reproduced in Python.

Each function mirrors one SAS behaviour that differs from pandas/NumPy defaults.
Notebooks must use these helpers instead of re-implementing the rules inline.
"""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

# Fuzz applied before rounding, in the spirit of SAS ROUND(). It absorbs binary representation error
# (2.675 is stored as 2.67499999...) so a true half still rounds up. It is capped well below 0.5 so it
# can never move a value by a whole unit. Exact for scaled magnitudes below about 1e10.
_FUZZ_RELATIVE = 1e-14
_FUZZ_CAP = 1e-4


def round_half_up(x, ndigits: int = 0):
    """Round halves away from zero, the way SAS ROUND(x, q) does.

    Works on scalars, NumPy arrays and pandas objects. NaN stays NaN.
    """
    arr = np.asarray(x, dtype=float)
    factor = 10.0**ndigits
    scaled = arr * factor
    magnitude = np.abs(scaled)
    fuzz = np.minimum(_FUZZ_RELATIVE * np.maximum(magnitude, 1.0), _FUZZ_CAP)
    rounded = np.floor(magnitude + 0.5 + fuzz)
    result = np.copysign(rounded, scaled) / factor + 0.0  # + 0.0 turns -0.0 into 0.0
    if isinstance(x, pd.Series):
        return pd.Series(result, index=x.index, name=x.name)
    if isinstance(x, pd.DataFrame):
        return pd.DataFrame(result, index=x.index, columns=x.columns)
    if np.ndim(result) == 0:
        return float(result)
    return result


def sas_sum(*columns):
    """Row-wise sum that ignores missing values. The result is missing only if every input is missing.

    Accepts Series or array-likes of equal length.
    """
    arrays = [np.asarray(c, dtype=float) for c in columns]
    stacked = np.vstack(arrays)
    all_missing = np.isnan(stacked).all(axis=0)
    total = np.nansum(stacked, axis=0)
    total = np.where(all_missing, np.nan, total)
    first = columns[0]
    if isinstance(first, pd.Series):
        return pd.Series(total, index=first.index)
    return total


def sas_lt(x, y):
    """SAS comparison `x < y` with missing values sorting below every number.

    A missing x is less than any number, so `NaN < 0` is True (pandas gives False).
    A number is never less than a missing y. Missing compared with missing is False.
    """
    x_arr = np.asarray(x, dtype=float)
    y_arr = np.asarray(y, dtype=float)
    x_missing = np.isnan(x_arr)
    y_missing = np.isnan(y_arr)
    result = (x_missing & ~y_missing) | (~x_missing & ~y_missing & (x_arr < y_arr))
    if isinstance(x, pd.Series):
        return pd.Series(result, index=x.index)
    return result


def sort_like_sas(df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """Sort with SAS PROC SORT ordering: missing values first, and a stable sort so ties keep input order."""
    return df.sort_values(by=by, na_position="first", kind="stable")


SAS_EPOCH = date(1960, 1, 1)


def sas_date_to_ts(days: int | float) -> pd.Timestamp:
    """Convert a SAS date value (days since 1960-01-01) to a pandas Timestamp."""
    return pd.Timestamp(SAS_EPOCH + timedelta(days=int(days)))
