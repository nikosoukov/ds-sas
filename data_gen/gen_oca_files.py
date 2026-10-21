"""Synthetic actuarial-style files and reference outputs for Part II (SAS to Python) demos.

SYNTHETIC DATA · for training only · no OSFI or OCA data.

Everything here is invented. The plan parameters are illustrative and are never official CPP, EI or OAS values.
Reference outputs are stand-ins for SAS output. In a real migration they would come from the SAS program
running on the legacy server.

Two implementations are kept apart on purpose:
- The Python notebooks (nb_sas_01..05) compute the outputs with NumPy, pandas and the helpers.
- The reference files here use DuckDB SQL (statistics) and pure-Python Decimal arithmetic (projection).
Reconciliation proves the two agree.
"""

from __future__ import annotations

import argparse
from decimal import ROUND_HALF_UP, Decimal, getcontext
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pyreadstat

from data_gen.gen_loan_book import PROVINCE_WEIGHTS
from oca_helpers import fixed_width
from oca_helpers.layout import load_layout

SEED = 20261022
RECORD_YEAR = 2025
N_EARNINGS = 1_000_000
N_CRA = 200_000
BASIC_EXEMPTION = 3_500
MPE_2016 = 55_000
PLAN_YEARS = range(2016, 2036)
PROJECTION_YEARS = range(2026, 2036)
EARNINGS_GROWTH = Decimal("1.03")  # illustrative
RATE_A = Decimal("0.0495")  # illustrative employee contribution rate, base scenario
RATE_B_UPLIFT = Decimal("0.005")  # scenario B adds this from 2026 on
RATE_B_START = 2026

# Anomalies seeded into the earnings file. Each set is disjoint, so every rule's count is exact.
ANOMALY_COUNTS = {
    "neg_empl_earn": 3_000,  # 0.3 percent
    "missing_empl_earn": 4_000,  # 0.4 percent, blank field
    "birth_year_range": 2_000,  # 0.2 percent
    "invalid_province": 2_000,  # 0.2 percent, code XX
    "contrib_above_max": 2_000,  # 0.2 percent
    "dup_person_year": 2_000,  # 0.2 percent, later occurrence of a duplicate key
}

PROVINCES = pd.DataFrame(
    [
        ("AB", "Alberta", "Alberta"),
        ("BC", "British Columbia", "Colombie-Britannique"),
        ("MB", "Manitoba", "Manitoba"),
        ("NB", "New Brunswick", "Nouveau-Brunswick"),
        ("NL", "Newfoundland and Labrador", "Terre-Neuve-et-Labrador"),
        ("NS", "Nova Scotia", "Nouvelle-Écosse"),
        ("NT", "Northwest Territories", "Territoires du Nord-Ouest"),
        ("NU", "Nunavut", "Nunavut"),
        ("ON", "Ontario", "Ontario"),
        ("PE", "Prince Edward Island", "Île-du-Prince-Édouard"),
        ("QC", "Quebec", "Québec"),
        ("SK", "Saskatchewan", "Saskatchewan"),
        ("YT", "Yukon", "Yukon"),
    ],
    columns=["code", "name_en", "name_fr"],
)


def plan_parameters() -> pd.DataFrame:
    """Illustrative plan parameters, one row per year and scenario (A = base, B = +0.005 from 2026).

    Maximum pensionable earnings start at 55,000 in 2016, grow 3 percent a year, and round to the nearest 100.
    """
    rows = []
    for year in PLAN_YEARS:
        raw = Decimal(MPE_2016) * EARNINGS_GROWTH ** (year - 2016)
        mpe = int((raw / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)) * 100
        for scenario in ("A", "B"):
            uplift = RATE_B_UPLIFT if scenario == "B" and year >= RATE_B_START else Decimal(0)
            rows.append(
                {
                    "year": year,
                    "scenario": scenario,
                    "max_pensionable_earnings": mpe,
                    "basic_exemption": BASIC_EXEMPTION,
                    "contribution_rate_ee": float(RATE_A + uplift),
                    "is_illustrative": True,
                }
            )
    return pd.DataFrame(rows)


def _age_band(birth_year: np.ndarray) -> np.ndarray:
    age = RECORD_YEAR - birth_year
    return np.select(
        [age <= 24, age <= 34, age <= 44, age <= 54, age <= 64],
        ["01", "02", "03", "04", "05"],
        default="06",
    )


def generate_earnings(n: int = N_EARNINGS, seed: int = SEED):
    """Build the earnings file and the clean truth.

    Returns (raw, truth, counts):
    - raw: one row per file line, with anomalies applied, in file order.
    - truth: the clean rows only (line_no, earnings in cents, contributions in cents, age_band).
    - counts: rows, each anomaly count, and clean_rows.

    Contributions are computed exactly in integer cents with half-up rounding, from the illustrative 2025 parameters.
    """
    rng = np.random.default_rng(seed)
    plan = plan_parameters().set_index(["year", "scenario"])
    mpe_cents = int(plan.loc[(RECORD_YEAR, "A"), "max_pensionable_earnings"]) * 100
    be_cents = BASIC_EXEMPTION * 100
    rate_dec = Decimal(str(plan.loc[(RECORD_YEAR, "A"), "contribution_rate_ee"]))
    rate_num = int(rate_dec * 10_000)
    assert rate_num == rate_dec * 10_000, "rate must have at most 4 decimals"

    person_ids = np.array([f"P{i:09d}" for i in range(1, n + 1)], dtype=object)
    birth_year = rng.integers(1940, 2008, n)
    sex = rng.choice(np.array(["M", "F"], dtype=object), n)
    province_keys = list(PROVINCE_WEIGHTS)
    province_p = np.array(list(PROVINCE_WEIGHTS.values()), dtype=float)
    province = rng.choice(np.array(province_keys, dtype=object), n, p=province_p / province_p.sum())
    status = rng.choice(np.array(["A", "R", "D", " "], dtype=object), n, p=[0.85, 0.10, 0.01, 0.04])

    empl = np.round(rng.lognormal(np.log(52_000), 0.6, n) * 100).astype(np.int64)
    empl[rng.random(n) < 0.10] = 0
    self_e = np.round(rng.lognormal(np.log(30_000), 0.7, n) * 100).astype(np.int64)
    self_e[rng.random(n) < 0.85] = 0

    total = empl + self_e
    base = np.maximum(np.minimum(total, mpe_cents) - be_cents, 0)
    contrib = (rate_num * base + 5_000) // 10_000  # half-up in cents
    max_contrib = (rate_num * (mpe_cents - be_cents) + 5_000) // 10_000

    # Disjoint anomaly sets drawn from one permutation.
    perm = rng.permutation(n)
    cursor = 0
    sets = {}
    for name in ["neg_empl_earn", "missing_empl_earn", "birth_year_range", "invalid_province", "contrib_above_max"]:
        k = ANOMALY_COUNTS[name]
        sets[name] = perm[cursor : cursor + k]
        cursor += k
    k = ANOMALY_COUNTS["dup_person_year"]
    dup_a, dup_b = perm[cursor : cursor + k], perm[cursor + k : cursor + 2 * k]
    dup_later = np.maximum(dup_a, dup_b)  # later line in file order: the row the rule rejects
    dup_earlier = np.minimum(dup_a, dup_b)

    empl_dollars = empl / 100.0
    empl_dollars[sets["neg_empl_earn"]] = -rng.integers(100, 2_000_000, len(sets["neg_empl_earn"])) / 100.0
    empl_missing = np.zeros(n, dtype=bool)
    empl_missing[sets["missing_empl_earn"]] = True

    birth_out = birth_year.copy()
    birth_out[sets["birth_year_range"]] = rng.choice(
        np.concatenate([np.arange(1900, 1925), np.arange(2010, 2016)]), len(sets["birth_year_range"])
    )
    province_out = province.copy()
    province_out[sets["invalid_province"]] = "XX"
    contrib_out = contrib.copy()
    contrib_out[sets["contrib_above_max"]] = max_contrib + 100
    person_out = person_ids.copy()
    person_out[dup_later] = person_ids[dup_earlier]

    excluded = np.zeros(n, dtype=bool)
    for name in sets:
        excluded[sets[name]] = True
    excluded[dup_later] = True
    clean = ~excluded

    raw = pd.DataFrame(
        {
            "person_id": person_out,
            "birth_year": birth_out,
            "sex": sex,
            "province": province_out,
            "record_year": np.full(n, RECORD_YEAR),
            "empl_earn": np.where(empl_missing, np.nan, empl_dollars),
            "self_earn": self_e / 100.0,
            "contrib_ee": contrib_out / 100.0,
            "status": status,
        }
    )
    truth = pd.DataFrame(
        {
            "line_no": np.arange(1, n + 1)[clean],
            "person_id": person_ids[clean],
            "birth_year": birth_year[clean],
            "sex": sex[clean],
            "province": province[clean],
            "record_year": RECORD_YEAR,
            "empl_cents": empl[clean],
            "self_cents": self_e[clean],
            "total_cents": total[clean],
            "contrib_cents": contrib[clean],
            "status": status[clean],
        }
    )
    truth["age_band"] = _age_band(truth["birth_year"].to_numpy())

    counts = {"rows": int(n), **ANOMALY_COUNTS, "clean_rows": int(clean.sum())}
    if counts["clean_rows"] != n - sum(ANOMALY_COUNTS.values()):
        raise AssertionError("anomaly sets are not disjoint")
    return raw, truth, counts


def generate_cra(truth: pd.DataFrame, n: int = N_CRA, seed: int = SEED + 1) -> pd.DataFrame:
    """CRA-style person-year file. About 70 percent of PERSONIDs also appear in the earnings file."""
    rng = np.random.default_rng(seed)
    n_matched = int(round(0.7 * n))
    matched_idx = rng.choice(len(truth), size=n_matched, replace=False)
    matched_ids = truth["person_id"].to_numpy()[matched_idx]
    matched_prov = truth["province"].to_numpy()[matched_idx]

    n_other = n - n_matched
    numbers = np.unique(rng.integers(1, 1_000_000_000, size=n_other * 2))
    rng.shuffle(numbers)
    other_ids = np.array([f"R{value:09d}" for value in numbers[:n_other]], dtype=object)
    province_keys = list(PROVINCE_WEIGHTS)
    province_p = np.array(list(PROVINCE_WEIGHTS.values()), dtype=float)
    other_prov = rng.choice(np.array(province_keys, dtype=object), n_other, p=province_p / province_p.sum())

    totinc = np.round(rng.lognormal(np.log(60_000), 0.8, n), 2)
    netinc = np.round(totinc * 0.78, 2)
    frame = pd.DataFrame(
        {
            "PERSONID": np.concatenate([matched_ids.astype(object), other_ids]),
            "RECYEAR": np.full(n, RECORD_YEAR, dtype=float),
            "TOTINC": totinc,
            "NETINC": netinc,
            "PROV": np.concatenate([matched_prov.astype(object), other_prov]),
        }
    )
    return frame.sample(frac=1.0, random_state=seed).reset_index(drop=True)


def _money(cents: int) -> str:
    return format(Decimal(int(cents)).scaleb(-2), ".2f")


def build_reference_stats(truth: pd.DataFrame) -> pd.DataFrame:
    """Statistics by province and sex, computed with DuckDB SQL in integer cents.

    Rounding is SAS-style (half up): floor(value + 0.5) on cents. Medians of even-count groups can
    land on a half-cent. That is the case the reconciliation demo shows.
    """
    con = duckdb.connect()
    con.register("truth", truth)
    result = con.execute(
        """
        SELECT province, sex, record_year,
               count(*) AS n,
               CAST(floor(avg(total_cents) + 0.5) AS BIGINT) AS mean_cents,
               CAST(floor(median(contrib_cents) + 0.5) AS BIGINT) AS median_cents,
               CAST(sum(contrib_cents) AS BIGINT) AS sum_cents
        FROM truth
        GROUP BY province, sex, record_year
        ORDER BY province, sex, record_year
        """
    ).df()
    con.close()
    return pd.DataFrame(
        {
            "province": result["province"],
            "sex": result["sex"],
            "record_year": result["record_year"].astype(int),
            "n": result["n"].astype(int),
            "mean_total_earn": [_money(c) for c in result["mean_cents"]],
            "median_contrib_ee": [_money(c) for c in result["median_cents"]],
            "sum_contrib_ee": [_money(c) for c in result["sum_cents"]],
        }
    )


def build_reference_projection(truth: pd.DataFrame, plan: pd.DataFrame) -> str:
    """Scenario B interface file, written as text with Decimal arithmetic. Used as the byte-level reference.

    For each province, sex and age band:
      mean_2025 = half-up mean of total earnings (cents, then dollars)
      mean_y    = mean_2025 * 1.03 ** (y - 2025)
      per_person_y = half-up(rate_y * max(0, min(mean_y, MPE_y) - BE), 2)
      total_y   = n * per_person_y
    Layout: config/interface_layout.json. A trailer carries the detail record count and the grand total.
    """
    getcontext().prec = 60
    plan_idx = plan.set_index(["year", "scenario"])
    detail_lines: list[str] = []
    grand_total = Decimal("0.00")
    for (province, sex, band), group in truth.groupby(["province", "sex", "age_band"], sort=True):
        n = len(group)
        sum_cents = int(group["total_cents"].sum())
        mean_cents = (2 * sum_cents + n) // (2 * n)  # half-up integer division
        mean_2025 = Decimal(mean_cents).scaleb(-2)
        for year in PROJECTION_YEARS:
            k = year - RECORD_YEAR
            mean_y = mean_2025 * EARNINGS_GROWTH**k
            mpe = Decimal(int(plan_idx.loc[(year, "B"), "max_pensionable_earnings"]))
            rate = Decimal(str(plan_idx.loc[(year, "B"), "contribution_rate_ee"]))
            base = max(Decimal(0), min(mean_y, mpe) - BASIC_EXEMPTION)
            per_person = (rate * base).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            total = (n * per_person).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            grand_total += total
            detail_lines.append(
                "D"
                + province.ljust(2)
                + sex.ljust(1)
                + band.ljust(2)
                + str(year).rjust(4)
                + "B"
                + str(n).rjust(9)
                + format(total, "f").rjust(14)
                + " " * 6
            )
    trailer = (
        "T"
        + " " * 2
        + " "
        + " " * 2
        + " " * 4
        + " "
        + str(len(detail_lines)).rjust(9)
        + format(grand_total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f").rjust(14)
        + " " * 6
    )
    return "\n".join(detail_lines + [trailer]) + "\n"


REFERENCE_README = """Stand-in for SAS output. In a real migration this is the output of the SAS program on HQOCASAS1.

stats_2025_reference.csv
  Statistics by province and sex, computed with DuckDB SQL on the clean rows, in integer cents,
  rounded half up to 2 decimals (SAS ROUND semantics).
  Columns: province, sex, record_year, n, mean_total_earn, median_contrib_ee, sum_contrib_ee.

projection_input_2025_B_reference.txt
  Scenario B interface file (40-character records), written with Decimal arithmetic in pure Python.
  Detail records (D) then a trailer (T). Layout: config/interface_layout.json.

All plan parameters are illustrative and are not official CPP, EI or OAS values.
"""


def build_all(
    lake_root: str | Path,
    config_dir: str | Path,
    n_earnings: int = N_EARNINGS,
    n_cra: int = N_CRA,
    seed: int = SEED,
) -> dict:
    """Write every Part II file under `lake_root/Files` and return the reference tables and expected counts.

    Files written:
      Files/raw/esdc/earnings_2025.txt
      Files/raw/cra/cra_2025.xpt            (SAS transport, version 5)
      Files/reference/stats_2025_reference.csv
      Files/reference/projection_input_2025_B_reference.txt
      Files/reference/README.txt
    """
    lake = Path(lake_root)
    layout = load_layout(Path(config_dir) / "earnings_layout.json")
    raw_esdc = lake / "Files" / "raw" / "esdc"
    raw_cra = lake / "Files" / "raw" / "cra"
    reference = lake / "Files" / "reference"
    for folder in (raw_esdc, raw_cra, reference):
        folder.mkdir(parents=True, exist_ok=True)

    plan = plan_parameters()
    raw, truth, counts = generate_earnings(n_earnings, seed)
    earnings_path = raw_esdc / "earnings_2025.txt"
    lines = fixed_width.write(raw, layout, earnings_path)

    cra = generate_cra(truth, n_cra, seed + 1)
    cra_path = raw_cra / "cra_2025.xpt"
    pyreadstat.write_xport(cra, str(cra_path), file_format_version=5, table_name="CRA2025")

    stats = build_reference_stats(truth)
    stats.to_csv(reference / "stats_2025_reference.csv", index=False, lineterminator="\n")

    projection_text = build_reference_projection(truth, plan)
    (reference / "projection_input_2025_B_reference.txt").write_text(projection_text, encoding="ascii", newline="")
    (reference / "README.txt").write_text(REFERENCE_README, encoding="utf-8")

    return {
        "provinces": PROVINCES.copy(),
        "plan_parameters": plan,
        "expected_counts": counts,
        "earnings_lines": lines,
        "earnings_path": str(earnings_path),
        "cra_path": str(cra_path),
        "reference_stats_rows": len(stats),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate the Part II synthetic files (local use).")
    parser.add_argument("--lake", type=Path, default=Path("local_lake"))
    parser.add_argument("--config", type=Path, default=Path("config"))
    parser.add_argument("--rows", type=int, default=N_EARNINGS)
    args = parser.parse_args()
    summary = build_all(args.lake, args.config, n_earnings=args.rows)
    print(summary["expected_counts"])
    print(f"earnings lines: {summary['earnings_lines']:,}")


if __name__ == "__main__":
    main()
