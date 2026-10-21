"""Read and write fixed-width ASCII files described by a layout (see layout.py)."""

from __future__ import annotations

from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import numpy as np
import pandas as pd

from .layout import to_colspecs


def check_record_lengths(path: str | Path, record_length: int) -> Counter:
    """Count lines by length. A clean file has every line at `record_length` (newline excluded)."""
    counts: Counter = Counter()
    with open(path, encoding="ascii", newline="") as fh:
        for line in fh:
            counts[len(line.rstrip("\r\n"))] += 1
    return counts


def parse(path: str | Path, layout: dict, nrows: int | None = None) -> pd.DataFrame:
    """Parse a fixed-width file into typed columns.

    Blank fields become missing values. A `line_no` column (1-based) is added so rejects can be traced.
    Raises ValueError when any line is not exactly `record_length` long.
    """
    lengths = check_record_lengths(path, layout["record_length"])
    bad = {length: n for length, n in lengths.items() if length != layout["record_length"]}
    if bad:
        raise ValueError(f"{path}: lines with unexpected length {bad}; expected {layout['record_length']}")

    fields = layout["fields"]
    raw = pd.read_fwf(
        path,
        colspecs=to_colspecs(fields),
        names=[f["name"] for f in fields],
        header=None,
        dtype=str,
        keep_default_na=False,
        na_filter=False,
        nrows=nrows,
    )
    out = pd.DataFrame(index=raw.index)
    for field in fields:
        text = raw[field["name"]].str.strip()
        text = text.mask(text == "")
        if field["type"] == "char":
            out[field["name"]] = text
        elif field["type"] == "int":
            out[field["name"]] = pd.to_numeric(text)
        else:
            out[field["name"]] = pd.to_numeric(text).astype("float64")
    out.insert(0, "line_no", np.arange(1, len(out) + 1))
    return out


def _format_value(value, field: dict, line_no: int) -> str:
    width = field["length"]
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return " " * width
    if field["type"] == "char":
        text = str(value)
        align_right = False
    elif field["type"] == "int":
        text = str(int(value))
        align_right = True
    else:
        quantum = Decimal(1).scaleb(-field["decimals"])
        quantized = Decimal(str(value)).quantize(quantum, rounding=ROUND_HALF_UP)
        if quantized == 0:
            quantized = abs(quantized)
        text = format(quantized, "f")
        align_right = True
    if len(text) > width:
        raise OverflowError(
            f"line {line_no}: field {field['name']} value {text!r} does not fit in {width} characters"
        )
    return text.rjust(width) if align_right else text.ljust(width)


def write(df: pd.DataFrame, layout: dict, path: str | Path) -> int:
    """Write rows as fixed-width ASCII with LF line endings. Returns the number of lines written.

    Numerics are right-aligned with fixed decimals (half-up). Missing values become blanks.
    Raises OverflowError if a value does not fit its field. Every line is exactly `record_length` long.
    """
    record_length = layout["record_length"]
    fields = sorted(layout["fields"], key=lambda f: f["start"])
    columns = {
        field["name"]: df[field["name"]].tolist() for field in fields
    }
    line_numbers = range(1, len(df) + 1)
    with open(path, "w", encoding="ascii", newline="\n") as fh:
        for i, line_no in enumerate(line_numbers):
            pieces: list[str] = []
            cursor = 1
            for field in fields:
                if field["start"] > cursor:
                    pieces.append(" " * (field["start"] - cursor))
                pieces.append(_format_value(columns[field["name"]][i], field, line_no))
                cursor = field["start"] + field["length"]
            if cursor <= record_length:
                pieces.append(" " * (record_length - cursor + 1))
            line = "".join(pieces)
            if len(line) != record_length:
                raise ValueError(f"line {line_no} is {len(line)} characters, expected {record_length}")
            fh.write(line + "\n")
    return len(df)
