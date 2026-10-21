"""Reconciliation: compare two frames or two files and report exactly where they differ."""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd


def compare_frames(
    a: pd.DataFrame,
    b: pd.DataFrame,
    keys: list[str],
    rtol: float = 1e-9,
    atol: float = 0.005,
) -> dict:
    """Compare two frames on `keys`.

    Returns keys present only in `a`, keys present only in `b`, and one row per value mismatch
    (`column`, `a`, `b`, `abs_diff`). Numeric columns use `np.isclose(rtol, atol)`; others must match exactly.
    An empty report means the frames agree within tolerance.
    """
    merged = a.merge(b, on=keys, how="outer", suffixes=("__a", "__b"), indicator=True)
    only_a = merged.loc[merged["_merge"] == "left_only", keys].reset_index(drop=True)
    only_b = merged.loc[merged["_merge"] == "right_only", keys].reset_index(drop=True)
    both = merged.loc[merged["_merge"] == "both"]

    mismatches = []
    for column in [c for c in a.columns if c not in keys and c in b.columns]:
        x, y = both[f"{column}__a"], both[f"{column}__b"]
        if pd.api.types.is_numeric_dtype(a[column]) and pd.api.types.is_numeric_dtype(b[column]):
            close = np.isclose(x.astype(float), y.astype(float), rtol=rtol, atol=atol, equal_nan=True)
            diff = (x.astype(float) - y.astype(float)).abs()
        else:
            close = (x == y) | (x.isna() & y.isna())
            diff = pd.Series(np.nan, index=x.index)
        bad = both.loc[~np.asarray(close, dtype=bool), keys].copy()
        if len(bad):
            bad.insert(len(keys), "column", column)
            bad["a"] = x[bad.index]
            bad["b"] = y[bad.index]
            bad["abs_diff"] = diff[bad.index]
            mismatches.append(bad)
    value_mismatches = (
        pd.concat(mismatches, ignore_index=True)
        if mismatches
        else pd.DataFrame(columns=[*keys, "column", "a", "b", "abs_diff"])
    )
    return {
        "rows_a": len(a),
        "rows_b": len(b),
        "only_in_a": only_a,
        "only_in_b": only_b,
        "value_mismatches": value_mismatches,
        "identical": only_a.empty and only_b.empty and value_mismatches.empty,
    }


def _sha256(path: Path, block: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(block), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compare_files(a: str | Path, b: str | Path, block: int = 1 << 20) -> dict:
    """Byte-level comparison of two files, with SHA-256 for each and the first differing offset.

    `first_diff_offset` is None when the files are identical. If one file is a prefix of the other,
    the offset is the length of the shorter file.
    """
    a, b = Path(a), Path(b)
    size_a, size_b = a.stat().st_size, b.stat().st_size
    first: int | None = None
    if size_a != size_b:
        first = min(size_a, size_b)
    else:
        offset = 0
        with open(a, "rb") as fa, open(b, "rb") as fb:
            while True:
                chunk_a, chunk_b = fa.read(block), fb.read(block)
                if not chunk_a and not chunk_b:
                    break
                if chunk_a != chunk_b:
                    index = next(i for i, (x, y) in enumerate(zip(chunk_a, chunk_b)) if x != y)
                    first = offset + index
                    break
                offset += len(chunk_a)
    return {
        "equal": first is None,
        "size_a": size_a,
        "size_b": size_b,
        "sha256_a": _sha256(a),
        "sha256_b": _sha256(b),
        "first_diff_offset": first,
    }
