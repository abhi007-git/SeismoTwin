
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = PROJECT_ROOT / "data" / "processed" / "buildings_modeling.parquet"
FOLDS_PATH = PROJECT_ROOT / "data" / "processed" / "validation_folds.parquet"

OUTPUT_DIR = PROJECT_ROOT / "experiments" / "baseline"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FEATURES = [
    "dem_raw",
    "epicenter_raw",
    "fault_raw",
    "lithology_raw",
    "pgv_raw",
]

# ---------------------------------------------------------
# LOAD DATA
# ---------------------------------------------------------

data = pd.read_parquet(DATA_PATH)
folds = pd.read_parquet(FOLDS_PATH)

print("=" * 75)
print("SEISMOTWIN TRAIN-TEST DISTRIBUTION AUDIT")
print("=" * 75)

print("\nFold columns:", folds.columns.tolist())
print("Fold split values:", folds["split"].unique())

# Merge only the five predictor features.
experiment_data = folds.merge(
    data[["building_id"] + FEATURES],
    on="building_id",
    how="left",
    validate="many_to_one",
)

if experiment_data[FEATURES].isna().any().any():
    raise ValueError("Missing features after merge.")

# ---------------------------------------------------------
# COMPARE TRAINING AND TEST FEATURE DISTRIBUTIONS
# ---------------------------------------------------------

results = []

for fold_number in sorted(experiment_data["fold"].unique()):

    fold_data = experiment_data[
        experiment_data["fold"] == fold_number
    ]

    train = fold_data[
        fold_data["split"].astype(str).str.lower() == "train"
    ]

    test = fold_data[
        fold_data["split"].astype(str).str.lower() == "test"
    ]

    held_out_region = test["region"].iloc[0]

    print("\n" + "=" * 75)
    print(f"FOLD {fold_number}: HELD-OUT REGION = {held_out_region}")
    print("=" * 75)

    print("Training rows:", len(train))
    print("Testing rows:", len(test))

    print("\nTraining label distribution:")
    print(train["damage_lev"].value_counts().sort_index())

    print("\nTesting label distribution:")
    print(test["damage_lev"].value_counts().sort_index())

    for feature in FEATURES:

        train_values = train[feature].astype(float)
        test_values = test[feature].astype(float)

        train_mean = train_values.mean()
        test_mean = test_values.mean()

        train_std = train_values.std()
        test_std = test_values.std()

        # Standardized mean difference.
        pooled_std = np.sqrt(
            (train_std ** 2 + test_std ** 2) / 2
        )

        if pooled_std > 0:
            standardized_difference = (
                test_mean - train_mean
            ) / pooled_std
        else:
            standardized_difference = np.nan

        # Percentage of test values outside training range.
        train_min = train_values.min()
        train_max = train_values.max()

        outside_range = (
            (test_values < train_min)
            | (test_values > train_max)
        ).mean() * 100

        results.append({
            "fold": fold_number,
            "held_out_region": held_out_region,
            "feature": feature,
            "train_mean": train_mean,
            "test_mean": test_mean,
            "train_std": train_std,
            "test_std": test_std,
            "train_min": train_min,
            "train_max": train_max,
            "test_min": test_values.min(),
            "test_max": test_values.max(),
            "standardized_mean_difference": standardized_difference,
            "test_percent_outside_train_range": outside_range,
        })

        print(f"\nFeature: {feature}")
        print(f"  Train mean: {train_mean:.4f}")
        print(f"  Test mean:  {test_mean:.4f}")
        print(f"  Train range: {train_min:.4f} to {train_max:.4f}")
        print(
            f"  Test range:  {test_values.min():.4f}"
            f" to {test_values.max():.4f}"
        )
        print(
            "  Standardized mean difference: "
            f"{standardized_difference:.4f}"
        )
        print(
            "  Test values outside training range: "
            f"{outside_range:.2f}%"
        )

# ---------------------------------------------------------
# SAVE RESULTS
# ---------------------------------------------------------

results_df = pd.DataFrame(results)

output_path = OUTPUT_DIR / "train_test_distribution_audit.csv"

results_df.to_csv(output_path, index=False)

print("\n" + "=" * 75)
print("DISTRIBUTION AUDIT COMPLETED")
print("=" * 75)

print("\nSaved:", output_path)
