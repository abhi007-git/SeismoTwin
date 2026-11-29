
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]

PREDICTIONS_PATH = (
    PROJECT_ROOT
    / "experiments"
    / "spatial_block"
    / "spatial_block_predictions.csv"
)

OUTPUT_DIR = PROJECT_ROOT / "experiments" / "spatial_block"

predictions = pd.read_csv(PREDICTIONS_PATH)

print("=" * 75)
print("SEISMOTWIN SPATIAL-BLOCK CLASS COVERAGE AUDIT")
print("=" * 75)

for region in sorted(predictions["region"].unique()):

    region_data = predictions[
        predictions["region"] == region
    ]

    print("\n" + "=" * 75)
    print("REGION:", region)
    print("=" * 75)

    for fold in sorted(region_data["fold"].unique()):

        fold_data = region_data[
            region_data["fold"] == fold
        ]

        # Actual labels are repeated for both models.
        actual = fold_data[
            fold_data["model"] == "RandomForest"
        ]["actual"]

        predicted = fold_data[
            fold_data["model"] == "RandomForest"
        ]["predicted"]

        actual_counts = actual.value_counts().reindex(
            [1, 2, 3, 4],
            fill_value=0,
        )

        predicted_counts = predicted.value_counts().reindex(
            [1, 2, 3, 4],
            fill_value=0,
        )

        print(f"\nFold {fold}")

        print("Actual label counts:")
        print(actual_counts.to_string())

        print("\nPredicted label counts:")
        print(predicted_counts.to_string())

        missing_actual = [
            label
            for label in [1, 2, 3, 4]
            if actual_counts[label] == 0
        ]

        missing_predicted = [
            label
            for label in [1, 2, 3, 4]
            if predicted_counts[label] == 0
        ]

        print("\nMissing actual classes:", missing_actual)
        print("Missing predicted classes:", missing_predicted)

print("\n" + "=" * 75)
print("CLASS COVERAGE AUDIT COMPLETED")
print("=" * 75)
