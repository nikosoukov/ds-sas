"""Delta I/O for Fabric Python notebooks (and local tests).

In a Fabric Python notebook the default lakehouse is mounted at /lakehouse/default, which is fine for reading
but a Delta *write* through the mount fails ("Unable to rename file"). Writes and reads therefore go through
OneLake (abfss) with the notebook's own Entra token from `notebookutils` (no secret, no hard-coded IDs: the
workspace and lakehouse come from the notebook runtime context). Locally (OSFI_LAKE_ROOT set, or no
`notebookutils`), plain paths are used so pytest and nbclient runs are unchanged.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import deltalake as _dl


def _fabric_context() -> tuple[Any, dict] | None:
    if os.environ.get("OSFI_LAKE_ROOT"):
        return None
    try:
        import notebookutils  # type: ignore
    except ImportError:
        return None
    return notebookutils, dict(notebookutils.runtime.context)


class TablesRoot:
    """Path-like root of the default lakehouse's Tables folder; `/` appends a segment, `str()` gives the URI."""

    def __init__(self, base: str):
        self.base = base.rstrip("/")

    def __truediv__(self, other: str) -> "TablesRoot":
        return TablesRoot(f"{self.base}/{other}")

    def __str__(self) -> str:
        return self.base

    __repr__ = __str__


def tables_root(lake: Path) -> Path | TablesRoot:
    """`<lake>/Tables` locally; the OneLake abfss URI of the default lakehouse's Tables folder in Fabric."""
    ctx = _fabric_context()
    if ctx is None:
        return lake / "Tables"
    _, c = ctx
    ws = c.get("defaultLakehouseWorkspaceId") or c.get("currentWorkspaceId")
    lh = c.get("defaultLakehouseId")
    return TablesRoot(f"abfss://{ws}@onelake.dfs.fabric.microsoft.com/{lh}/Tables")


def _storage_options(uri: str) -> dict | None:
    if not uri.startswith("abfss://"):
        return None
    nbu, _ = _fabric_context() or (None, None)
    return {"bearer_token": nbu.credentials.getToken("storage"), "use_fabric_endpoint": "true"}


def _version() -> tuple[int, int]:
    major, minor, *_ = _dl.__version__.split(".")
    return int(major), int(minor)


def write_deltalake(uri: Any, data: Any, **kw: Any) -> None:
    uri = str(uri)
    opts = _storage_options(uri)
    if opts:
        kw.setdefault("storage_options", opts)
    if "predicate" in kw and _version() < (0, 20):
        kw.setdefault("engine", "rust")  # delta-rs before 0.20 needs the rust engine for replaceWhere-style overwrites
    _dl.write_deltalake(uri, data, **kw)


def DeltaTable(uri: Any, **kw: Any) -> "_dl.DeltaTable":  # noqa: N802 (mirrors the deltalake class name)
    uri = str(uri)
    opts = _storage_options(uri)
    if opts:
        kw.setdefault("storage_options", opts)
    return _dl.DeltaTable(uri, **kw)
