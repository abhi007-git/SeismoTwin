
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

INPUT = ROOT / "experiments/regional_feature_combinations"
OUTPUT = INPUT

CLASSES = [1, 2, 3, 4]

COMPARISONS = [
    "dem_pgv",
    "dem_pgv_lithology",
    "all_five_features",
]


def metrics_from_confusion(matrix):
    matrix = np.asarray(matrix, dtype=float)

    tp = np.diag(matrix)
    support = matrix.sum(axis=1)
    predicted = matrix.sum(axis=0)

    recall = np.divide(
        tp,
        support,
        out=np.zeros_like(tp),
        where=support != 0,
    )

    precision = np.divide(
        tp,
        predicted,
        out=np.zeros_like(tp),
        where=predicted != 0,
    )

    f1 = np.divide(
        2 * precision * recall,
        precision + recall,
        out=np.zeros_like(tp),
        where=(precision + recall) != 0,
    )

    total = matrix.sum()

    return {
        "total_buildings": int(total),
        "accuracy": float(tp.sum() / total) if total else 0.0,
        "balanced_accuracy": float(recall.mean()),
        "macro_f1": float(f1.mean()),
        "weighted_f1": (
            float(np.average(f1, weights=support))
            if total else 0.0
        ),
    }, precision, recall, f1, support


def main():

    print("[1/4] Loading existing experiment results...")

    fold_metrics = pd.read_csv(
        INPUT / "fold_metrics.csv"
    )

    confusion = pd.read_csv(
        INPUT / "confusion_matrices.csv"
    )

    required = {
        "region",
        "fold",
        "feature_set",
        "actual_class",
        "predicted_class",
        "count",
    }

    if not required.issubset(confusion.columns):
        raise ValueError("Unexpected confusion matrix schema")

    print("[2/4] Calculating aggregate out-of-fold metrics...")

    aggregate_rows = []
    classwise_rows = []

    for (region, feature_set), group in confusion.groupby(
        ["region", "feature_set"]
    ):

        matrix = np.zeros((4, 4), dtype=float)

        for row in group.itertuples(index=False):
            actual_index = CLASSES.index(row.actual_class)
            predicted_index = CLASSES.index(row.predicted_class)

            matrix[actual_index, predicted_index] += row.count

        metrics, precision, recall, f1, support = (
            metrics_from_confusion(matrix)
        )

        aggregate_rows.append({
            "region": region,
            "feature_set": feature_set,
            **metrics,
        })

        for i, class_label in enumerate(CLASSES):
            classwise_rows.append({
                "region": region,
                "feature_set": feature_set,
                "damage_level": class_label,
                "precision": precision[i],
                "recall": recall[i],
                "f1": f1[i],
                "support": int(support[i]),
            })

    aggregate = pd.DataFrame(aggregate_rows)
    classwise = pd.DataFrame(classwise_rows)

    aggregate.to_csv(
        OUTPUT / "aggregate_oof_metrics.csv",
        index=False,
    )

    classwise.to_csv(
        OUTPUT / "aggregate_oof_classwise.csv",
        index=False,
    )

    print("[3/4] Calculating paired fold differences...")

    paired_rows = []

    for region in sorted(fold_metrics["region"].unique()):

        region_df = fold_metrics[
            fold_metrics["region"] == region
        ]

        for metric in [
            "accuracy",
            "balanced_accuracy",
            "macro_f1",
            "weighted_f1",
        ]:

            pivot = region_df.pivot(
                index="fold",
                columns="feature_set",
                values=metric,
            )

            if "all_five_features" not in pivot.columns:
                continue

            reference = pivot["all_five_features"]

            for feature_set in COMPARISONS:

                if feature_set not in pivot.columns:
                    continue

                delta = pivot[feature_set] - reference

                paired_rows.append({
                    "region": region,
                    "metric": metric,
                    "comparison": feature_set,
                    "reference": "all_five_features",
                    "mean_delta": delta.mean(),
                    "std_delta": delta.std(),
                    "folds_improved": int((delta > 0).sum()),
                    "folds_equal": int((delta == 0).sum()),
                    "folds_worse": int((delta < 0).sum()),
                    "number_of_folds": int(delta.notna().sum()),
                })

    paired = pd.DataFrame(paired_rows)

    paired.to_csv(
        OUTPUT / "paired_feature_comparison.csv",
        index=False,
    )

    print("[4/4] Analysis complete.")

    print("\n" + "=" * 90)
    print("AGGREGATE OUT-OF-FOLD METRICS")
    print("=" * 90)

    print(
        aggregate.round(4).to_string(index=False)
    )

    print("\n" + "=" * 90)
    print("PAIRED FOLD DIFFERENCES")
    print("=" * 90)

    print(
        paired[
            paired["metric"] == "macro_f1"
        ].round(4).to_string(index=False)
    )

    print("\nSaved:")
    print(OUTPUT / "aggregate_oof_metrics.csv")
    print(OUTPUT / "aggregate_oof_classwise.csv")
    print(OUTPUT / "paired_feature_comparison.csv")


if __name__ == "__main__":
    main()
