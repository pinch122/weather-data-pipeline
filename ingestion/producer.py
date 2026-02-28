import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from psycopg2 import OperationalError
from ingestion.weather_api_client import CITY as DEFAULT_CITY
from ingestion.weather_api_client import fetch_weather
from database.db_connection import get_connection
from database.db_writer import insert_bronze
from database.schema_runner import apply_schema
from datetime import datetime
import os


def parse_cities(raw_value: str) -> list[str]:
    return [city.strip() for city in raw_value.split(",") if city.strip()]


def get_target_cities(cities: list[str] | None = None) -> list[str]:
    if cities:
        return cities

    raw_cities = os.getenv("WEATHER_CITIES", "")
    parsed = parse_cities(raw_cities)

    if parsed:
        return parsed

    return [DEFAULT_CITY]

def main(cities: list[str] | None = None):
    target_cities = get_target_cities(cities)

    try:
        conn = get_connection()
    except OperationalError as exc:
        print("Postgres connection failed. Start the DB or set DB_* env vars.")
        print(f"Details: {exc}")
        return False

    ingested = 0

    try:
        apply_schema(conn)
        for city in target_cities:
            try:
                record = {
                    "city": city,
                    "ingestion_time": datetime.utcnow(),
                    "raw_payload": fetch_weather(city),
                }
                insert_bronze(record, conn)
                ingested += 1
                print(f"Ingested city: {city}")
            except Exception as exc:
                print(f"Ingestion failed for city '{city}': {exc}")
    finally:
        conn.close()

    if ingested == 0:
        print("No city ingestion succeeded.")
        return False

    return True

if __name__ == "__main__":
    main()
