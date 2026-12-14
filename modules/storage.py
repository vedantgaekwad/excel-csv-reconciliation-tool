"""
storage.py - Stores reconciliation history in an SQLite database.
"""
import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
import pandas as pd
from modules.config import DATABASE_PATH


def get_connection(db_path=None):
    """Open the database (the folder is created if needed)."""
    path = Path(db_path or DATABASE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(str(path))


def init_db(db_path=None):
    """Create the tables if they do not exist."""
    with closing(get_connection(db_path)) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_date TEXT, file_a TEXT, file_b TEXT, key_columns TEXT,
                records_a INTEGER, records_b INTEGER, matched INTEGER,
                discrepancies INTEGER, missing_records INTEGER, duplicate_records INTEGER,
                match_rate REAL, summary_json TEXT, report_path TEXT
            )""")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS run_details (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER, category TEXT, record_key TEXT,
                column_name TEXT, value_a TEXT, value_b TEXT
            )""")
        conn.commit()


def _detail_rows(run_id, results, key_columns):
    """Turn the discrepancy tables into rows for the run_details table."""
    rows = []
    for r in results["mismatches"].to_dict("records"):
        rows.append((run_id, "Value Mismatch", r["Key"], r["Column"], r["File A Value"], r["File B Value"]))
    for category, key in (("Only in File A", "only_a"), ("Only in File B", "only_b"),
                          ("Duplicate in File A", "dup_a"), ("Duplicate in File B", "dup_b")):
        for r in results[key].to_dict("records"):
            rows.append((run_id, category, " | ".join(str(r[c]) for c in key_columns), "", "", ""))
    return rows


def save_run(file_a, file_b, config, results, report_path, db_path=None):
    """Save one reconciliation run. Returns the new run id."""
    init_db(db_path)
    s = results["stats"]
    with closing(get_connection(db_path)) as conn:
        cursor = conn.execute(
            """INSERT INTO runs (run_date, file_a, file_b, key_columns, records_a, records_b, matched,
                                 discrepancies, missing_records, duplicate_records, match_rate,
                                 summary_json, report_path)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), file_a, file_b, ", ".join(config.key_columns),
             s["total_a"], s["total_b"], s["matched_records"], s["total_discrepancies"],
             s["missing_records"], s["duplicate_records"], s["match_rate"],
             json.dumps(s), str(report_path)),
        )
        run_id = cursor.lastrowid
        conn.executemany(
            "INSERT INTO run_details (run_id, category, record_key, column_name, value_a, value_b) VALUES (?,?,?,?,?,?)",
            _detail_rows(run_id, results, config.key_columns),
        )
        conn.commit()
    return run_id


def get_history(db_path=None):
    """Return all previous runs (newest first) as a DataFrame."""
    init_db(db_path)
    with closing(get_connection(db_path)) as conn:
        return pd.read_sql_query(
            """SELECT id, run_date, file_a, file_b, key_columns, records_a, records_b, matched,
                      discrepancies, missing_records, duplicate_records, match_rate, report_path
               FROM runs ORDER BY id DESC""", conn)


def get_run_details(run_id, db_path=None):
    """Return the stored discrepancy details of one run."""
    init_db(db_path)
    with closing(get_connection(db_path)) as conn:
        return pd.read_sql_query(
            "SELECT category, record_key, column_name, value_a, value_b FROM run_details WHERE run_id = ?",
            conn, params=(int(run_id),))


def delete_all_history(db_path=None):
    """Remove every stored run."""
    init_db(db_path)
    with closing(get_connection(db_path)) as conn:
        conn.execute("DELETE FROM run_details")
        conn.execute("DELETE FROM runs")
        conn.commit()
