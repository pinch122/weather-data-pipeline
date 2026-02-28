import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from database.db_connection import get_connection
from database.schema_runner import apply_schema

def run_gold():
    conn = get_connection()
    with conn.cursor() as cur:
        apply_schema(conn)
        sql_path = Path(__file__).with_name("silver_to_gold.sql")
        with open(sql_path, "r", encoding="utf-8") as f:
            cur.execute(f.read())
    conn.commit()
    conn.close()
    print("Gold layer updated")

if __name__ == "__main__":
    run_gold()
