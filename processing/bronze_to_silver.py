import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))
from database.db_connection import get_connection
from database.schema_runner import apply_schema

def transform_and_load():
    conn = get_connection()

    with conn.cursor() as cur:
        apply_schema(conn)
        cur.execute("""
            SELECT city, ingestion_time, raw_payload
            FROM bronze_weather
            WHERE ingestion_time >
                COALESCE(
                    (SELECT MAX(ingestion_time) FROM silver_weather),
                    '1970-01-01'
                )
        """)

        rows = cur.fetchall()

        for city, ingestion_time, raw in rows:
            cur.execute("""
                INSERT INTO silver_weather (
                    city,
                    temperature_celsius,
                    humidity,
                    pressure,
                    weather_description,
                    wind_speed,
                    event_time,
                    ingestion_time
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                city,
                raw["main"]["temp"] - 273.15,
                raw["main"]["humidity"],
                raw["main"]["pressure"],
                raw["weather"][0]["description"],
                raw["wind"]["speed"],
                datetime.utcfromtimestamp(raw["dt"]),
                ingestion_time
            ))

    conn.commit()
    conn.close()
    print("Bronze → Silver transformation complete")

if __name__ == "__main__":
    transform_and_load()
