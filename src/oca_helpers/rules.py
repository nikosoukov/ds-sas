"""Validation rules stored as data (config/validation_rules.json).

Three rule kinds are supported:
- "expr": `pandas_expr` is evaluated against `df`; True means the row fails.
- "not_in_reference": the value in `column` must appear in `references[reference]`.
- "duplicate": later occurrences of `keys` fail; the first in line order is kept.

A row that fails two rules appears twice in rejects, but once in the distinct count.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

RULE_KINDS = {"expr", "not_in_reference", "duplicate"}
DEFAULT_MAX_REJECT_RATE = 0.01


def load_rules(path: str | Path) -> list[dict]:
    """Load the rule list from a JSON file and check each rule has the keys its kind needs."""
    rules = json.loads(Path(path).read_text(encoding="utf-8"))["rules"]
    names: set[str] = set()
    for rule in rules:
        if rule["rule_name"] in names:
            raise ValueError(f"duplicate rule_name {rule['rule_name']}")
        names.add(rule["rule_name"])
        kind = rule["kind"]
        if kind not in RULE_KINDS:
            raise ValueError(f"{rule['rule_name']}: unknown kind {kind}")
        required = {
            "expr": ["pandas_expr"],
            "not_in_reference": ["column", "reference", "reference_column"],
            "duplicate": ["keys"],
        }[kind]
        missing = [key for key in required if key not in rule]
        if missing:
            raise ValueError(f"{rule['rule_name']}: missing {missing}")
    return rules


def _expr_mask(expr: str, df: pd.DataFrame, context: dict) -> pd.Series:
    # Expressions come from the repo's own config file, so eval runs with no builtins.
    result = eval(expr, {"__builtins__": {}}, {"df": df, "pd": pd, "np": np, **context})
    if not isinstance(result, pd.Series):
        result = pd.Series(result, index=df.index)
    return result.fillna(False).astype(bool)


def _rule_mask(rule: dict, df: pd.DataFrame, context: dict, references: dict) -> pd.Series:
    kind = rule["kind"]
    if kind == "expr":
        return _expr_mask(rule["pandas_expr"], df, context)
    if kind == "not_in_reference":
        allowed = set(references[rule["reference"]][rule["reference_column"]])
        return ~df[rule["column"]].isin(allowed)
    return df.duplicated(subset=rule["keys"], keep="first")


def apply_rules(
    df: pd.DataFrame,
    rules: list[dict],
    context: dict | None = None,
    references: dict[str, pd.DataFrame] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Apply every rule and return (clean, rejects).

    `context` supplies named values used by expressions, such as `max_contrib_ee`.
    `references` maps reference names to DataFrames, such as `{"provinces": ref_provinces}`.
    Rows are processed in `line_no` order when that column exists. Rejects carry a `rule_name` column.
    """
    context = dict(context or {})
    references = references or {}
    work = df.sort_values("line_no", kind="stable") if "line_no" in df.columns else df
    failed = pd.Series(False, index=work.index)
    parts: list[pd.DataFrame] = []
    for rule in rules:
        mask = _rule_mask(rule, work, context, references)
        failed |= mask
        if mask.any():
            part = work.loc[mask].copy()
            part.insert(0, "rule_name", rule["rule_name"])
            parts.append(part)
    if parts:
        rejects = pd.concat(parts, ignore_index=True)
    else:
        rejects = pd.DataFrame(columns=["rule_name", *work.columns])
    clean = work.loc[~failed]
    return clean, rejects


def summarize_rules(rejects: pd.DataFrame, rules: list[dict], row_count: int) -> pd.DataFrame:
    """One row per rule, including rules with zero rejects, with PASS or FAIL against its threshold."""
    counts = rejects.groupby("rule_name").size() if len(rejects) else pd.Series(dtype="int64")
    rows = []
    for rule in rules:
        rejected = int(counts.get(rule["rule_name"], 0))
        threshold = float(rule.get("max_reject_rate", DEFAULT_MAX_REJECT_RATE))
        rate = rejected / row_count if row_count else 0.0
        rows.append(
            {
                "rule_name": rule["rule_name"],
                "description": rule.get("description", ""),
                "rows_rejected": rejected,
                "reject_rate": rate,
                "threshold": threshold,
                "status": "PASS" if rate <= threshold else "FAIL",
            }
        )
    return pd.DataFrame(rows)


def control_totals(bronze_rows: int, clean: pd.DataFrame, rejects: pd.DataFrame) -> dict:
    """Check that bronze rows equal silver rows plus distinct rejected rows.

    Returns the three counts and a `balanced` flag. The notebooks assert on it.
    """
    distinct_rejects = int(rejects["line_no"].nunique()) if len(rejects) else 0
    return {
        "bronze_rows": int(bronze_rows),
        "silver_rows": int(len(clean)),
        "distinct_rejected_rows": distinct_rejects,
        "balanced": int(bronze_rows) == int(len(clean)) + distinct_rejects,
    }
