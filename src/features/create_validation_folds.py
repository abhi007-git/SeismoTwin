
from pathlib import Path

import pandas as pd


# ---------------------------------------------------------
# PATHS
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data" / "processed"

INPUT_PATH = DATA_DIR / "buildings_modeling.parquet"

OUTPUT_PARQUET = DATA_DIR / "validation_folds.parquet"
OUTPUT_CSV = DATA_DIR / "validation_folds.csv"


# ---------------------------------------------------------
# LOAD DATA
# ---------------------------------------------------------

print("=" * 75)
print("SEISMOTWIN: LEAVE-ONE-REGION-OUT VALIDATION")
print("=" * 75)

df = pd.read_parquet(INPUT_PATH)

required = {
    "building_id",
    "region",
    "damage_lev",
    "latitude",
    "longitude",
}

if not required.issubset(df.columns):
    raise ValueError(
        f"Missing columns: {required - set(df.columns)}"
    )

regions = sorted(df["region"].unique())

if len(regions) != 3:
    raise ValueError(
        f"Expected exactly 3 regions, found {len(regions)}"
    )

if df["building_id"].duplicated().any():
    raise ValueError("Duplicate building IDs found.")

print("\nRegions:", regions)
print("Total buildings:", len(df))


# ---------------------------------------------------------
# CREATE THREE FOLDS
# ---------------------------------------------------------

folds = []

for fold_number, test_region in enumerate(regions, start=1):

    test_mask = df["region"] == test_region

    train_df = df.loc[~test_mask].copy()
    test_df = df.loc[test_mask].copy()

    # Verify that training and testing are disjoint.

    train_ids = set(train_df["building_id"])
    test_ids = set(test_df["building_id"])

    if train_ids & test_ids:
        raise ValueError("Training/test ID overlap detected.")

    if len(train_df) + len(test_df) != len(df):
        raise ValueError("Unexpected row count in fold.")

    train_df["fold"] = fold_number
    train_df["held_out_region"] = test_region
    train_df["split"] = "train"

    test_df["fold"] = fold_number
    test_df["held_out_region"] = test_region
    test_df["split"] = "test"

    folds.extend([train_df, test_df])

    print("\n" + "-" * 65)
    print(f"FOLD {fold_number}: TEST REGION = {test_region}")
    print("-" * 65)

    print("Training buildings:", len(train_df))
    print("Testing buildings:", len(test_df))

    print("\nTraining regions:")
    print(train_df["region"].value_counts().to_string())

    print("\nTest region:")
    print(test_df["region"].value_counts().to_string())

    print("\nTraining damage distribution:")
    print(
        train_df["damage_lev"]
        .value_counts()
        .sort_index()
        .to_string()
    )

    print("\nTesting damage distribution:")
    print(
        test_df["damage_lev"]
        .value_counts()
        .sort_index()
        .to_string()
    )

    print("\nTraining/test overlap:", len(train_ids & test_ids))


# ---------------------------------------------------------
# COMBINE AND SAVE
# ---------------------------------------------------------

fold_df = pd.concat(folds, ignore_index=True)

fold_df = fold_df[
    [
        "building_id",
        "region",
        "damage_lev",
        "latitude",
        "longitude",
        "fold",
        "held_out_region",
        "split",
    ]
]

fold_df.to_parquet(OUTPUT_PARQUET, index=False)
fold_df.to_csv(OUTPUT_CSV, index=False)


# ---------------------------------------------------------
# FINAL VALIDATION
# ---------------------------------------------------------

print("\n" + "=" * 75)
print("FINAL VALIDATION CHECKS")
print("=" * 75)

test_counts = (
    fold_df[fold_df["split"] == "test"]
    ["building_id"]
    .value_counts()
)

train_counts = (
    fold_df[fold_df["split"] == "train"]
    ["building_id"]
    .value_counts()
)

print("Total fold records:", len(fold_df))
print("Unique buildings:", fold_df["building_id"].nunique())

print(
    "Buildings tested exactly once:",
    int((test_counts == 1).sum())
)

print(
    "Buildings used for training exactly twice:",
    int((train_counts == 2).sum())
)

assert len(fold_df) == len(df) * 3
assert fold_df["building_id"].nunique() == len(df)
assert (test_counts == 1).all()
assert (train_counts == 2).all()

for fold_number in [1, 2, 3]:

    current = fold_df[fold_df["fold"] == fold_number]

    train_ids = set(
        current.loc[current["split"] == "train", "building_id"]
    )

    test_ids = set(
        current.loc[current["split"] == "test", "building_id"]
    )

    assert train_ids.isdisjoint(test_ids)

print("\nAll three folds passed.")
print("No building appears in both training and testing.")
print("Every building is tested exactly once.")

print("\nSaved:")
print(OUTPUT_PARQUET)
print(OUTPUT_CSV)

print("\nALL VALIDATION FOLD CHECKS PASSED.")
