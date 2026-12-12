
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_FILE = BASE_DIR / "data" / "product_returns.db"
SQL_FILE = BASE_DIR / "sql" / "analysis_queries.sql"

connection = sqlite3.connect(DB_FILE)

try:
    sql_content = SQL_FILE.read_text(encoding="utf-8")

    statements = []
    current_statement = ""

    for line in sql_content.splitlines():
        current_statement += line + "\n"

        if sqlite3.complete_statement(current_statement):
            if current_statement.strip():
                statements.append(current_statement)

            current_statement = ""

    query_number = 0

    print("\n========== SQL QUERY EXECUTION ==========")

    for statement in statements:
        cursor = connection.execute(statement)

        # Ignore comment-only statements
        if cursor.description is None:
            continue

        query_number += 1

        columns = [column[0] for column in cursor.description]
        rows = cursor.fetchall()

        print(f"\nQUERY {query_number}: PASS")
        print("Columns:", columns)
        print("Total rows returned:", len(rows))
        print("Sample results (first 5 rows):")

        for row in rows[:5]:
            print(row)

    print("\n========================================")
    print(f"Successfully executed {query_number} queries.")

    if query_number == 14:
        print("PASS: All 14 SQL queries executed successfully.")
    else:
        print("WARNING: Expected 14 queries.")

except Exception as error:
    print("\nSQL EXECUTION FAILED")
    print("Error:", error)
    raise

finally:
    connection.close()

