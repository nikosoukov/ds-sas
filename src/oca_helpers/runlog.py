"""Stage logging. Each stage writes one row to a run-log table through a sink callable."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable


def log_stage(
    stage: str,
    rows: int,
    seconds: float,
    sink: Callable[[dict], None],
    *,
    run_id: str = "n/a",
) -> dict:
    """Build one run-log record, pass it to `sink`, and return it.

    In Spark notebooks use `spark_sink`. In Python notebooks use `delta_sink`.
    """
    record = {
        "stage": stage,
        "rows": int(rows),
        "seconds": round(float(seconds), 3),
        "run_id": run_id,
        "logged_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    sink(record)
    return record


def list_sink(target: list[dict]) -> Callable[[dict], None]:
    """Sink that appends to a Python list. Useful in tests."""
    return target.append


def spark_sink(spark, table: str) -> Callable[[dict], None]:
    """Sink that appends one row to a Spark table (for example `oca.run_log`)."""

    def _write(record: dict) -> None:
        spark.createDataFrame([record]).write.mode("append").format("delta").saveAsTable(table)

    return _write


def delta_sink(table_path: str) -> Callable[[dict], None]:
    """Sink that appends one row to a Delta table at a filesystem path (Python notebooks)."""

    def _write(record: dict) -> None:
        import pandas as pd

        from oca_helpers.lakeio import write_deltalake

        write_deltalake(table_path, pd.DataFrame([record]), mode="append")

    return _write
