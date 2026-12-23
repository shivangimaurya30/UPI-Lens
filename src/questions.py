"""Print each portfolio question and its SQL result without a separate SQLite app."""
from pathlib import Path
import sqlite3
import pandas as pd

root = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    database = (root / "outputs" / "upi.sqlite").as_uri() + "?mode=ro"
    with sqlite3.connect(database, uri=True) as db:
        sql = ""
        for line in (root / "sql" / "questions.sql").read_text(encoding="utf-8").splitlines(True):
            if line.startswith("-- Q"):
                print("\n" + line[3:].strip())
            sql += line
            if sqlite3.complete_statement(sql):
                print(pd.read_sql_query(sql, db).to_string(index=False))
                sql = ""
