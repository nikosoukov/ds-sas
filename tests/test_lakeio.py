"""Round trip through oca_helpers.lakeio on a local path (the Fabric abfss branch needs notebookutils)."""
import pandas as pd

from oca_helpers import lakeio


def test_local_tables_root_is_a_plain_path(tmp_path, monkeypatch):
    monkeypatch.setenv("OSFI_LAKE_ROOT", str(tmp_path))
    root = lakeio.tables_root(tmp_path)
    assert root == tmp_path / "Tables"


def test_write_and_read_delta_locally(tmp_path, monkeypatch):
    monkeypatch.setenv("OSFI_LAKE_ROOT", str(tmp_path))
    uri = lakeio.tables_root(tmp_path) / "oca" / "t"
    lakeio.write_deltalake(uri, pd.DataFrame({"a": [1, 2]}), mode="overwrite")
    assert len(lakeio.DeltaTable(uri).to_pyarrow_table()) == 2


def test_fabric_uri_building():
    root = lakeio.TablesRoot("abfss://ws@onelake.dfs.fabric.microsoft.com/lh/Tables")
    assert str(root / "oca" / "x") == "abfss://ws@onelake.dfs.fabric.microsoft.com/lh/Tables/oca/x"
