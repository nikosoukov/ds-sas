"""Age bands and vectorised projection shared by the SAS-to-Python notebooks.

Growth is illustrative. Plan parameters come from the `ref.plan_parameters` table, not from this file.
The projection works on groups (province x sex x age band), not on individual records.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from oca_helpers.sas_compat import round_half_up

# (code, upper age) for record_year - birth_year. The last band is open-ended.
AGE_BANDS = [
    ("01", 24),
    ("02", 34),
    ("03", 44),
    ("04", 54),
    ("05", 64),
    ("06", 200),
]
BAND_CODES = [code for code, _ in AGE_BANDS]
PROJECTION_YEARS = list(range(2026, 2036))
EARNINGS_GROWTH = 1.03  # illustrative annual growth in average earnings
BASIC_EXEMPTION = 3_500
RECORD_YEAR = 2025


def age_band(birth_year, record_year: int = RECORD_YEAR):
    """Vectorised age band code. Call only on clean rows (no missing birth years)."""
    age = record_year - np.asarray(birth_year, dtype=float)
    conditions = [age <= upper for _, upper in AGE_BANDS[:-1]]
    return np.select(conditions, BAND_CODES[:-1], default=BAND_CODES[-1])


def project_groups(
    groups: pd.DataFrame,
    plan: pd.DataFrame,
    scenario: str,
    years: list[int] = PROJECTION_YEARS,
    growth: float = EARNINGS_GROWTH,
    basic_exemption: float = BASIC_EXEMPTION,
) -> pd.DataFrame:
    """Project employee contributions for every group and year in one NumPy pass.

    Args:
        groups: one row per group with columns province, sex, age_band, n (head count) and
            mean_total_earn (dollars, already rounded to cents).
        plan: ref.plan_parameters with columns year, scenario, max_pensionable_earnings, contribution_rate_ee.
        scenario: "A" or "B".
        years: projection years. Earnings grow by `growth` per year after the record year.

    Method, per group and year:
        mean_y       = mean_total_earn * growth ** (year - 2025)
        per_person_y = round_half_up(rate_y * max(0, min(mean_y, MPE_y) - basic_exemption), 2)
        total_y      = round_half_up(n * per_person_y, 2)

    Returns a long DataFrame: province, sex, age_band, proj_year, scenario, n_persons, per_person, contrib_total.
    """
    plan_s = plan[plan["scenario"] == scenario].set_index("year").loc[years]
    mpe = plan_s["max_pensionable_earnings"].to_numpy(dtype=float)
    rate = plan_s["contribution_rate_ee"].to_numpy(dtype=float)
    steps = np.asarray(years, dtype=float) - RECORD_YEAR

    mean_2025 = groups["mean_total_earn"].to_numpy(dtype=float)[:, None]
    head_count = groups["n"].to_numpy(dtype=float)[:, None]
    mean_y = mean_2025 * growth ** steps[None, :]
    base = np.maximum(np.minimum(mean_y, mpe[None, :]) - basic_exemption, 0.0)
    per_person = round_half_up(rate[None, :] * base, 2)
    total = round_half_up(head_count * per_person, 2)

    gcount, ycount = total.shape
    return pd.DataFrame(
        {
            "province": np.repeat(groups["province"].to_numpy(), ycount),
            "sex": np.repeat(groups["sex"].to_numpy(), ycount),
            "age_band": np.repeat(groups["age_band"].to_numpy(), ycount),
            "proj_year": np.tile(np.asarray(years), gcount),
            "scenario": scenario,
            "n_persons": np.repeat(groups["n"].to_numpy(), ycount),
            "per_person": per_person.reshape(-1),
            "contrib_total": total.reshape(-1),
        }
    )
