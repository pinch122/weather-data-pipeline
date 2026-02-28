import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from ingestion.producer import main as run_ingestion
from processing.bronze_to_silver import transform_and_load
from processing.silver_to_gold import run_gold


def run_pipeline(cities: list[str] | None = None):
    print("[1/3] Running ingestion (raw -> bronze)...")
    ingestion_ok = run_ingestion(cities=cities)
    if not ingestion_ok:
        print("Pipeline stopped: ingestion failed.")
        return 1

    print("[2/3] Running transformation (bronze -> silver)...")
    transform_and_load()

    print("[3/3] Running aggregation (silver -> gold)...")
    run_gold()

    print("Pipeline completed successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_pipeline())
