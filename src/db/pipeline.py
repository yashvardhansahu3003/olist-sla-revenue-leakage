from pathlib import Path
from typing import Dict, Any
from psycopg2.extras import RealDictCursor

from src.config import RAW_CSV_TABLE_MAP, RAW_DATA_DIR, SQL_DIR
from src.db.connection import get_pg_connection


def _execute_sql_file(conn, sql_path: Path) -> None:
    sql_text = sql_path.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql_text)
    conn.commit()


def _copy_csv_to_table(conn, csv_path: Path, table_name: str) -> int:
    if not csv_path.exists():
        raise FileNotFoundError(f"Required Olist CSV missing: {csv_path}")

    with conn.cursor() as cur:
        cur.execute(f"TRUNCATE TABLE {table_name};")
        copy_sql = (
            f"COPY {table_name} FROM STDIN WITH (FORMAT csv, HEADER true, DELIMITER ',', QUOTE '\"', NULL '');"
        )
        with csv_path.open("r", encoding="utf-8") as fh:
            cur.copy_expert(copy_sql, fh)
        cur.execute(f"SELECT COUNT(*) FROM {table_name};")
        row_count = cur.fetchone()[0]
    conn.commit()
    return int(row_count)


def run_db_pipeline() -> Dict[str, Any]:
    results: Dict[str, Any] = {"raw_counts": {}, "dq_checks": {}, "anomalies": []}

    with get_pg_connection() as conn:
        _execute_sql_file(conn, SQL_DIR / "01_raw_schema.sql")

        for filename, table_name in RAW_CSV_TABLE_MAP:
            count = _copy_csv_to_table(conn, RAW_DATA_DIR / filename, table_name)
            results["raw_counts"][table_name] = count

        _execute_sql_file(conn, SQL_DIR / "02_normalized_schema.sql")
        _execute_sql_file(conn, SQL_DIR / "03_etl_transform.sql")
        _execute_sql_file(conn, SQL_DIR / "04_analytics_views.sql")

        dq_sql = (SQL_DIR / "05_data_quality_checks.sql").read_text(encoding="utf-8")
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(dq_sql)
            results["dq_checks"] = dict(cur.fetchone())

            cur.execute(
                "SELECT anomaly_code, table_name, severity, affected_rows, resolution_rule "
                "FROM audit.dq_anomaly_log ORDER BY anomaly_id;"
            )
            results["anomalies"] = [dict(r) for r in cur.fetchall()]

    return results


if __name__ == "__main__":
    summary = run_db_pipeline()
    print("Raw ingestion counts:")
    for tbl, cnt in summary["raw_counts"].items():
        print(f"  {tbl}: {cnt:,}")
    print("\nData quality reconciliation:")
    for k, v in summary["dq_checks"].items():
        print(f"  {k}: {v}")
    print("\nAnomaly audit log:")
    for row in summary["anomalies"]:
        print(f"  [{row['severity']}] {row['anomaly_code']}: {row['affected_rows']:,} -> {row['resolution_rule']}")
