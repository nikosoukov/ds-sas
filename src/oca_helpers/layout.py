"""Fixed-width layouts stored as configuration.

Positions in the JSON files are SAS 1-based (`@11 birth_year 4.` is start=11, length=4).
`to_colspecs` converts them to pandas' 0-based, half-open colspecs.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

FIELD_TYPES = {"char", "int", "decimal"}


def load_layout(path: str | Path) -> dict:
    """Load and validate a layout JSON file."""
    layout = json.loads(Path(path).read_text(encoding="utf-8"))
    validate_layout(layout)
    return layout


def validate_layout(layout: dict) -> None:
    """Raise ValueError if fields overlap, fall outside the record, or have unknown types."""
    record_length = layout["record_length"]
    names: set[str] = set()
    spans: list[tuple[int, int, str]] = []
    for field in layout["fields"]:
        name, start, length = field["name"], field["start"], field["length"]
        if name in names:
            raise ValueError(f"duplicate field name: {name}")
        names.add(name)
        if start < 1 or length < 1:
            raise ValueError(f"{name}: start and length must be >= 1 (SAS positions are 1-based)")
        if start + length - 1 > record_length:
            raise ValueError(f"{name}: field runs past record length {record_length}")
        if field["type"] not in FIELD_TYPES:
            raise ValueError(f"{name}: unknown type {field['type']}")
        if field["type"] == "decimal" and "decimals" not in field:
            raise ValueError(f"{name}: decimal fields need 'decimals'")
        spans.append((start, start + length - 1, name))
    spans.sort()
    for (s1, e1, n1), (s2, _, n2) in zip(spans, spans[1:]):
        if s2 <= e1:
            raise ValueError(f"fields {n1} and {n2} overlap")


def to_colspecs(fields: list[dict]) -> list[tuple[int, int]]:
    """Convert SAS 1-based (start, length) pairs to pandas 0-based half-open colspecs.

    `@11 len 4` becomes `(10, 14)`.
    """
    return [(f["start"] - 1, f["start"] - 1 + f["length"]) for f in fields]


def field_table(layout: dict) -> pd.DataFrame:
    """Side-by-side table of SAS positions and Python colspecs, for display in a notebook."""
    rows = []
    for field, (begin, end) in zip(layout["fields"], to_colspecs(layout["fields"])):
        rows.append(
            {
                "field": field["name"],
                "type": field["type"],
                "sas_start": field["start"],
                "length": field["length"],
                "python_colspec": f"({begin}, {end})",
            }
        )
    return pd.DataFrame(rows)
