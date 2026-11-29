
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]

PREDICTIONS_PATH = (
    PROJECT_ROOT
    / "experiments"
    / "baseline"
    / "baseline_predictions.csv"
)

OUTPUT_DIR = PROJECT_ROOT / "experiments" / "baseline"

df = pd.read_csv(PREDICTIONS_PATH)

print("=" * 75)
print("SEISMOTWIN BASELINE PREDICTION DIAGNOSTICS")
print("=" * 75)

# ---------------------------------------------------------
# 1. Basic validation
# ---------------------------------------------------------

print("\nDATASET SHAPE:", df.shape)
print("\nCOLUMNS:")
print(df.columns.tolist())

print("\nMODELS:")
print(df["model"].value_counts())

print("\nHELD-OUT REGIONS:")
print(df["held_out_region"].value_counts())

# ---------------------------------------------------------
# 2. Predicted label distribution
# ---------------------------------------------------------

print("\n" + "=" * 75)
print("PREDICTED LABEL DISTRIBUTION")
print("=" * 75)

for model in df["model"].unique():

    print(f"\nMODEL: {model}")

    for region in df["held_out_region"].unique():

        subset = df[
            (df["model"] == model)
            & (df["held_out_region"] == region)
        ]

        print(f"\nRegion: {region}")
        print("Predicted counts:")
        print(subset["predicted"].value_counts().sort_index())

        print("\nPredicted percentages:")
        print(
            (
                subset["predicted"]
                .value_counts(normalize=True)
                .sort_index()
                * 100
            ).round(2)
        )

# ---------------------------------------------------------
# 3. Actual versus predicted confusion tables
# ---------------------------------------------------------

print("\n" + "=" * 75)
print("ACTUAL VS PREDICTED LABELS")
print("=" * 75)

for model in df["model"].unique():

    print(f"\nMODEL: {model}")

    for region in df["held_out_region"].unique():

        subset = df[
            (df["model"] == model)
            & (df["held_out_region"] == region)
        ]

        matrix = pd.crosstab(
            subset["actual"],
            subset["predicted"],
            rownames=["Actual"],
            colnames=["Predicted"],
            dropna=False,
        )

        matrix = matrix.reindex(
            index=[1, 2, 3, 4],
            columns=[1, 2, 3, 4],
            fill_value=0,
        )

        print(f"\nRegion: {region}")
        print(matrix)

# ---------------------------------------------------------
# 4. Save prediction distribution
# ---------------------------------------------------------

distribution = (
    df.groupby(
        ["model", "held_out_region", "predicted"]
    )
    .size()
    .reset_index(name="count")
)

distribution["percentage"] = (
    distribution.groupby(
        ["model", "held_out_region"]
    )["count"]
    .transform(lambda x: x / x.sum() * 100)
)

distribution.to_csv(
    OUTPUT_DIR / "prediction_distribution.csv",
    index=False,
)

print("\nSaved:")
print(OUTPUT_DIR / "prediction_distribution.csv")

print("\n" + "=" * 75)
print("DIAGNOSTICS COMPLETED")
print("=" * 75)
