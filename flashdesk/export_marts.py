"""Export the dbt marts to exports/*.csv (the Power BI data source, also browsable on GitHub).

    python -m flashdesk.export_marts
"""
from __future__ import annotations

import duckdb

from .config import EXPORTS, WAREHOUSE


def main() -> None:
    EXPORTS.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(WAREHOUSE), read_only=True)
    tables = [r[0] for r in con.execute(
        "select table_name from information_schema.tables where table_schema = 'marts' order by 1").fetchall()]
    for t in tables:
        path = EXPORTS / f"{t}.csv"
        con.execute(f"copy (select * from marts.{t}) to '{path.as_posix()}' (header, delimiter ',')")
        n = con.execute(f"select count(*) from marts.{t}").fetchone()[0]
        print(f"  {t:<24} {n:>7} rows -> exports/{t}.csv")
    con.close()


if __name__ == "__main__":
    main()
