"""Synthetic Canadian retail loan book for Part I (Data Science) demos.

SYNTHETIC DATA · for training only · no OSFI or OCA data.

Every value is drawn from invented distributions with a fixed seed. Nothing here comes from a real portfolio.
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261022
DEFAULT_ROWS = 500_000
CUSTOMER_POOL = 660_000  # gives about 350,000 distinct customers from 500,000 loans
ORIGINATION_START = date(2018, 1, 1)
ORIGINATION_END = date(2025, 6, 30)
AS_OF_DATE = date(2025, 12, 31)
TRAIN_CUTOFF = date(2024, 1, 1)

PROVINCE_WEIGHTS = {
    "ON": 0.385, "QC": 0.222, "BC": 0.137, "AB": 0.118, "MB": 0.036, "SK": 0.030, "NS": 0.027,
    "NB": 0.021, "NL": 0.014, "PE": 0.004, "YT": 0.002, "NT": 0.002, "NU": 0.002,
}
PRODUCT_WEIGHTS = {"mortgage": 0.30, "heloc": 0.12, "auto": 0.18, "card": 0.28, "personal": 0.12}
EMPLOYMENT_WEIGHTS = {"salaried": 0.62, "self_employed": 0.14, "retired": 0.14, "other": 0.10}

# Product rules. Revolving products (card, heloc) draw a credit limit and a utilisation ratio.
PRODUCTS = {
    "mortgage": {"balance_median": 320_000, "balance_sigma": 0.45, "rate": (3.0, 7.0), "rate_type": True, "ltv": True, "product_effect": -0.4},
    "heloc": {"revolving": True, "limit_median": 120_000, "limit_sigma": 0.40, "u_alpha": 2.2, "u_beta": 2.0, "rate": (5.0, 9.0), "rate_type": True, "ltv": True, "product_effect": -0.2},
    "auto": {"balance_median": 28_000, "balance_sigma": 0.50, "rate": (5.0, 11.0), "rate_type": False, "ltv": False, "product_effect": 0.0},
    "card": {"revolving": True, "limit_median": 9_000, "limit_sigma": 0.50, "u_alpha": 2.2, "u_beta": 2.0, "rate": (19.99, 22.99), "rate_type": False, "ltv": False, "product_effect": 0.5},
    "personal": {"balance_median": 15_000, "balance_sigma": 0.60, "rate": (7.0, 14.0), "rate_type": True, "ltv": False, "product_effect": 0.3},
}

INTERCEPT_NOMINAL = -3.6  # the brief's starting intercept; recalibrated below so the base rate is about 3 percent
TARGET_BASE_RATE = 0.03
DIRTY_EMPLOYMENT_RATE = 0.03
DUPLICATE_RATE = 0.005
NEGATIVE_BALANCE_RATE = 0.001
MISSING_INCOME_RATE = 0.02
# Tuned against the brief's acceptance checks. Noise keeps baseline AUC in the intentionally imperfect
# 0.70-0.85 range. The threshold weights are stronger than the brief's 0.5 and 0.4 so the engineered
# indicators (high_utilization, high_ltv) add a measurable lift over the raw features.
NOISE_SD = 2.0
UTIL_FLAG_COEF = 2.0
LTV_FLAG_COEF = 1.2


def _normalise(weights: dict) -> tuple[list[str], np.ndarray]:
    keys = list(weights)
    probs = np.asarray([weights[k] for k in keys], dtype=float)
    return keys, probs / probs.sum()


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def _calibrate_intercept(linear: np.ndarray, target: float) -> float:
    """Bisection on the intercept so the mean predicted probability equals `target`."""
    lo, hi = -20.0, 20.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if _sigmoid(linear + mid).mean() > target:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def generate_loan_book(
    n: int = DEFAULT_ROWS,
    seed: int = SEED,
    customer_ids: np.ndarray | None = None,
) -> pd.DataFrame:
    """Build the synthetic loan book.

    Args:
        n: number of rows before the seeded duplicates are copied in (the count is unchanged).
        seed: NumPy seed. The default is the demo seed 20261022.
        customer_ids: optional array of real-looking customer IDs to sample from (for example from
            lh_silver.silver.customers, so the join works). When None, IDs are generated as C + 8 digits.

    Returns:
        A pandas DataFrame with the columns listed in section 2.1 of the build brief.
    """
    rng = np.random.default_rng(seed)

    province_keys, province_p = _normalise(PROVINCE_WEIGHTS)
    product_keys, product_p = _normalise(PRODUCT_WEIGHTS)
    province = rng.choice(province_keys, size=n, p=province_p)
    product = rng.choice(product_keys, size=n, p=product_p)

    balance = np.zeros(n)
    credit_limit = np.full(n, np.nan)
    utilization = np.full(n, np.nan)
    interest_rate = np.zeros(n)
    rate_type = np.full(n, None, dtype=object)
    ltv = np.full(n, np.nan)
    product_effect = np.zeros(n)
    for name, spec in PRODUCTS.items():
        m = product == name
        k = int(m.sum())
        if spec.get("revolving"):
            limit = rng.lognormal(np.log(spec["limit_median"]), spec["limit_sigma"], k)
            u = rng.beta(spec["u_alpha"], spec["u_beta"], k)
            balance[m] = limit * u
            credit_limit[m] = np.round(limit, 2)
        else:
            balance[m] = rng.lognormal(np.log(spec["balance_median"]), spec["balance_sigma"], k)
        interest_rate[m] = np.round(rng.uniform(*spec["rate"], k), 2)
        if spec["rate_type"]:
            rate_type[m] = rng.choice(["fixed", "variable"], size=k, p=[0.6, 0.4])
        if spec["ltv"]:
            ltv[m] = np.round(rng.uniform(0.20, 0.95, k), 4)
        product_effect[m] = spec["product_effect"]
    balance = np.round(balance, 2)

    negative_idx = rng.choice(n, size=int(round(NEGATIVE_BALANCE_RATE * n)), replace=False)
    balance[negative_idx] = -balance[negative_idx]

    utilization = np.where(np.isnan(credit_limit), np.nan, np.clip(balance / np.where(np.isnan(credit_limit), 1.0, credit_limit), 0.0, 1.2))
    utilization = np.round(utilization, 4)

    credit_score = np.clip(np.round(rng.normal(720, 70, n)), 300, 900).astype(int)
    z_credit = (credit_score - 720) / 70.0

    annual_income = np.round(rng.lognormal(np.log(78_000), 0.55, n), 2)
    annual_income[rng.random(n) < MISSING_INCOME_RATE] = np.nan

    dti = np.round(rng.uniform(0.05, 0.65, n), 4)
    z_dti = (dti - 0.35) / 0.173
    delinquencies = rng.poisson(np.maximum(0.35 * np.exp(-0.25 * z_credit), 0.02)).astype(int)

    employment_base = rng.choice(list(EMPLOYMENT_WEIGHTS), size=n, p=_normalise(EMPLOYMENT_WEIGHTS)[1])
    employment = employment_base.astype(object)
    dirty = rng.random(n) < DIRTY_EMPLOYMENT_RATE
    salaried_variant = np.where(rng.random(n) < 0.5, "Salaried ", "SALARIED")
    employment = np.where(dirty & (employment_base == "salaried"), salaried_variant, employment)
    employment = np.where(dirty & (employment_base == "self_employed"), "Self-Employed", employment)
    employment = np.where(dirty & (employment_base == "retired"), "Retired ", employment)
    employment = np.where(dirty & (employment_base == "other"), "OTHER", employment)

    span_days = (ORIGINATION_END - ORIGINATION_START).days
    origination = [ORIGINATION_START + timedelta(days=int(d)) for d in rng.integers(0, span_days + 1, n)]
    months_on_book = [
        (AS_OF_DATE.year - d.year) * 12 + (AS_OF_DATE.month - d.month) for d in origination
    ]

    util_flag = np.nan_to_num(utilization, nan=0.0) > 0.9
    ltv_flag = np.nan_to_num(ltv, nan=0.0) > 0.85
    self_employed = employment_base == "self_employed"
    noise = rng.normal(0.0, NOISE_SD, n)
    linear = (
        0.9 * z_dti
        - 1.4 * z_credit
        + 0.6 * delinquencies
        + UTIL_FLAG_COEF * util_flag
        + LTV_FLAG_COEF * ltv_flag
        + 0.3 * self_employed
        + product_effect
        + noise
    )
    intercept = _calibrate_intercept(linear, TARGET_BASE_RATE)
    probability = _sigmoid(linear + intercept)
    default_12m = (rng.random(n) < probability).astype(int)

    if customer_ids is None:
        customer_numbers = rng.integers(0, CUSTOMER_POOL, n)
        customer = [f"C{value:08d}" for value in customer_numbers]
    else:
        customer = np.asarray(customer_ids)[rng.integers(0, len(customer_ids), n)]

    frame = pd.DataFrame(
        {
            "loan_id": [f"L{i:09d}" for i in range(1, n + 1)],
            "customer_id": customer,
            "province": province,
            "product_type": product,
            "origination_date": origination,
            "as_of_date": [AS_OF_DATE] * n,
            "months_on_book": np.asarray(months_on_book, dtype=int),
            "balance": balance,
            "credit_limit": credit_limit,
            "utilization": utilization,
            "interest_rate": interest_rate,
            "rate_type": rate_type,
            "credit_score": credit_score,
            "annual_income": annual_income,
            "dti": dti,
            "ltv": ltv,
            "delinquencies_12m": delinquencies,
            "employment_type": employment,
            "default_12m": default_12m,
        }
    )

    # Seeded duplicates: copy k rows over other rows. The row count stays n; drop_duplicates removes k rows.
    k = int(round(DUPLICATE_RATE * n))
    destinations = rng.choice(n, size=k, replace=False)
    sources = rng.choice(np.setdiff1d(np.arange(n), destinations), size=k, replace=False)
    order = np.arange(n)
    order[destinations] = sources
    return frame.iloc[order].reset_index(drop=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Write the synthetic loan book to Parquet (local use).")
    parser.add_argument("--rows", type=int, default=DEFAULT_ROWS)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--out", type=Path, default=Path("local_lake/loan_book.parquet"))
    args = parser.parse_args()
    frame = generate_loan_book(args.rows, args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(args.out, index=False)
    print(f"wrote {len(frame):,} rows to {args.out}")


if __name__ == "__main__":
    main()
