
from pathlib import Path

import numpy as np
import pandas as pd

from pyproj import Transformer

from sklearn.ensemble import RandomForestClassifier
from sklearn.dummy import DummyClassifier
from sklearn.model_selection import GroupKFold
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "buildings_modeling.parquet"
)

OUTPUT_DIR = PROJECT_ROOT / "experiments" / "spatial_block"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FEATURES = [
    "dem_raw",
    "epicenter_raw",
    "fault_raw",
    "lithology_raw",
    "pgv_raw",
]

TARGET = "damage_lev"

BLOCK_SIZE_METRES = 500
N_SPLITS = 5
RANDOM_STATE = 42

# ---------------------------------------------------------
# LOAD DATA
# ---------------------------------------------------------

data = pd.read_parquet(DATA_PATH).copy()

print("=" * 75)
print("SEISMOTWIN SPATIAL-BLOCK BASELINE")
print("=" * 75)

print("\nBuildings:", len(data))
print("Regions:", data["region"].unique().tolist())
print("Features:", FEATURES)

if data[FEATURES + [TARGET]].isna().any().any():
    raise ValueError("Missing features or target values.")

# ---------------------------------------------------------
# PROJECT GEOGRAPHIC COORDINATES
# ---------------------------------------------------------

# Convert longitude/latitude into metric coordinates.
# EPSG:32637 is UTM Zone 37N.

transformer = Transformer.from_crs(
    "EPSG:4326",
    "EPSG:32637",
    always_xy=True,
)

x, y = transformer.transform(
    data["longitude"].to_numpy(),
    data["latitude"].to_numpy(),
)

data["x_m"] = x
data["y_m"] = y

# ---------------------------------------------------------
# CREATE SPATIAL BLOCKS
# ---------------------------------------------------------

data["block_x"] = np.floor(
    data["x_m"] / BLOCK_SIZE_METRES
).astype(int)

data["block_y"] = np.floor(
    data["y_m"] / BLOCK_SIZE_METRES
).astype(int)

# Include region in the group ID so blocks from
# different regions can never be treated as identical.

data["spatial_block"] = (
    data["region"].astype(str)
    + "_"
    + data["block_x"].astype(str)
    + "_"
    + data["block_y"].astype(str)
)

print("\nBlock size:", BLOCK_SIZE_METRES, "metres")

print("\nSpatial blocks per region:")
print(
    data.groupby("region")["spatial_block"]
    .nunique()
)

# ---------------------------------------------------------
# RUN GROUPED VALIDATION SEPARATELY PER REGION
# ---------------------------------------------------------

all_predictions = []
all_metrics = []

for region in sorted(data["region"].unique()):

    region_data = data[
        data["region"] == region
    ].copy().reset_index(drop=True)

    groups = region_data["spatial_block"]

    unique_blocks = groups.nunique()

    print("\n" + "=" * 75)
    print("REGION:", region)
    print("=" * 75)

    print("Buildings:", len(region_data))
    print("Unique spatial blocks:", unique_blocks)

    if unique_blocks < N_SPLITS:
        print(
            "SKIPPED: Not enough unique spatial blocks "
            "for five-fold validation."
        )
        continue

    splitter = GroupKFold(n_splits=N_SPLITS)

    for fold_number, (train_idx, test_idx) in enumerate(
        splitter.split(
            region_data[FEATURES],
            region_data[TARGET],
            groups=groups,
        ),
        start=1,
    ):

        train = region_data.iloc[train_idx]
        test = region_data.iloc[test_idx]

        X_train = train[FEATURES]
        y_train = train[TARGET]

        X_test = test[FEATURES]
        y_test = test[TARGET]

        print("\nFold:", fold_number)
        print("Training buildings:", len(train))
        print("Testing buildings:", len(test))
        print(
            "Training blocks:",
            train["spatial_block"].nunique()
        )
        print(
            "Testing blocks:",
            test["spatial_block"].nunique()
        )

        if set(train["spatial_block"]) & set(test["spatial_block"]):
            raise ValueError("Spatial block leakage detected.")

        models = {
            "MajorityBaseline": DummyClassifier(
                strategy="most_frequent"
            ),
            "RandomForest": RandomForestClassifier(
                n_estimators=300,
                max_features="sqrt",
                min_samples_leaf=3,
                class_weight="balanced_subsample",
                random_state=RANDOM_STATE,
                n_jobs=-1,
            ),
        }

        for model_name, model in models.items():

            model.fit(X_train, y_train)
            predictions = model.predict(X_test)

            metrics = {
                "region": region,
                "fold": fold_number,
                "model": model_name,
                "train_rows": len(train),
                "test_rows": len(test),
                "train_blocks": train["spatial_block"].nunique(),
                "test_blocks": test["spatial_block"].nunique(),
                "accuracy": accuracy_score(
                    y_test, predictions
                ),
                "balanced_accuracy": balanced_accuracy_score(
                    y_test, predictions
                ),
                "macro_f1": f1_score(
                    y_test,
                    predictions,
                    labels=[1, 2, 3, 4],
                    average="macro",
                    zero_division=0,
                ),
                "weighted_f1": f1_score(
                    y_test,
                    predictions,
                    labels=[1, 2, 3, 4],
                    average="weighted",
                    zero_division=0,
                ),
            }

            all_metrics.append(metrics)

            print("\n", model_name)
            print("Accuracy:", round(metrics["accuracy"], 4))
            print(
                "Balanced accuracy:",
                round(metrics["balanced_accuracy"], 4)
            )
            print("Macro F1:", round(metrics["macro_f1"], 4))
            print(
                "Weighted F1:",
                round(metrics["weighted_f1"], 4)
            )

            fold_predictions = pd.DataFrame({
                "building_id": test["building_id"].to_numpy(),
                "region": region,
                "fold": fold_number,
                "model": model_name,
                "actual": y_test.to_numpy(),
                "predicted": predictions,
                "spatial_block": test["spatial_block"].to_numpy(),
            })

            all_predictions.append(fold_predictions)

# ---------------------------------------------------------
# SAVE RESULTS
# ---------------------------------------------------------

if not all_metrics:
    raise RuntimeError(
        "No regions completed validation. "
        "Check the number of spatial blocks."
    )

metrics_df = pd.DataFrame(all_metrics)
predictions_df = pd.concat(
    all_predictions,
    ignore_index=True,
)

metrics_df.to_csv(
    OUTPUT_DIR / "spatial_block_metrics.csv",
    index=False,
)

predictions_df.to_csv(
    OUTPUT_DIR / "spatial_block_predictions.csv",
    index=False,
)

# ---------------------------------------------------------
# POOLED OUT-OF-BLOCK PERFORMANCE
# ---------------------------------------------------------

print("\n" + "=" * 75)
print("POOLED SPATIAL-BLOCK PERFORMANCE")
print("=" * 75)

for model_name in predictions_df["model"].unique():

    subset = predictions_df[
        predictions_df["model"] == model_name
    ]

    print("\n", model_name)

    print(
        "Accuracy:",
        round(
            accuracy_score(
                subset["actual"],
                subset["predicted"],
            ),
            4,
        ),
    )

    print(
        "Balanced accuracy:",
        round(
            balanced_accuracy_score(
                subset["actual"],
                subset["predicted"],
            ),
            4,
        ),
    )

    print(
        "Macro F1:",
        round(
            f1_score(
                subset["actual"],
                subset["predicted"],
                labels=[1, 2, 3, 4],
                average="macro",
                zero_division=0,
            ),
            4,
        ),
    )

    print(
        "Weighted F1:",
        round(
            f1_score(
                subset["actual"],
                subset["predicted"],
                labels=[1, 2, 3, 4],
                average="weighted",
                zero_division=0,
            ),
            4,
        ),
    )

print("\nSaved files:")
print(OUTPUT_DIR / "spatial_block_metrics.csv")
print(OUTPUT_DIR / "spatial_block_predictions.csv")

print("\nSPATIAL-BLOCK EXPERIMENT COMPLETED.")
