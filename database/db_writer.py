import json

def ensure_bronze_table(conn):
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS bronze_weather (
                id SERIAL PRIMARY KEY,
                city TEXT,
                ingestion_time TIMESTAMP,
                raw_payload JSONB
            )
            """
        )
    conn.commit()

def insert_bronze(record,conn):
    ensure_bronze_table(conn)
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO bronze_weather (city, ingestion_time, raw_payload)
            VALUES (%s,%s,%s)
            """,
            (
                record["city"],
                record["ingestion_time"],
                json.dumps(record["raw_payload"])
            )
        )
    conn.commit()