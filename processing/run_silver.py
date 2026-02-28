import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from processing.bronze_to_silver import transform_and_load

if __name__ == "__main__":
    transform_and_load()
    print("Silver layer updated")
