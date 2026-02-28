import os
import time
from datetime import datetime, timezone

from run_pipeline import run_pipeline
from ingestion.producer import get_target_cities


def run_forever() -> int:
    interval_seconds = int(os.getenv("WEATHER_POLL_SECONDS", "300"))
    tracked_cities = get_target_cities()

    if interval_seconds <= 0:
        raise ValueError("WEATHER_POLL_SECONDS must be greater than 0")

    print(f"Starting real-time weather pipeline (interval: {interval_seconds}s)")
    print(f"Tracking cities: {', '.join(tracked_cities)}")

    while True:
        started_at = datetime.now(timezone.utc)
        print(f"\n[{started_at.isoformat()}] Triggering pipeline run...")

        exit_code = run_pipeline()
        if exit_code != 0:
            print("Pipeline run failed. Retrying on next interval.")

        finished_at = datetime.now(timezone.utc)
        elapsed_seconds = int((finished_at - started_at).total_seconds())
        sleep_for = max(1, interval_seconds - elapsed_seconds)

        print(
            f"[{finished_at.isoformat()}] Run complete. "
            f"Sleeping for {sleep_for} second(s)..."
        )
        time.sleep(sleep_for)


if __name__ == "__main__":
    try:
        raise SystemExit(run_forever())
    except KeyboardInterrupt:
        print("\nStopped by user.")
        raise SystemExit(0)