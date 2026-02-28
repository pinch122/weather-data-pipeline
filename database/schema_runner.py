from pathlib import Path

def apply_schema(conn, schema_path=None):
    if schema_path is None:
        schema_path = Path(__file__).with_name("schema.sql")

    sql = Path(schema_path).read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()
