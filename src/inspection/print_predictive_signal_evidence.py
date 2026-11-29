from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

OUTPUT_DIR = (
    ROOT
    / "experiments"
    / "within_region_predictive_signal"
)

FILES = [
    "predictive_signal_confusion_matrices.csv",
]

for filename in FILES:
    path = OUTPUT_DIR / filename

    print("\n" + "=" * 100)
    print(f"FILE: {filename}")

    if not path.exists():
        print("FILE NOT FOUND")
        continue

    df = pd.read_csv(path)

    print(f"Shape: {df.shape}")
    print(f"Columns: {df.columns.tolist()}")
    print("\nContents:")

    print(
        df.to_string(index=False, max_rows=100)
    )