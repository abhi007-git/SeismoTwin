
from pathlib import Path

import pandas as pd

from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)


# ---------------------------------------------------------
# PATHS AND CONFIGURATION
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data" / "processed"

EXPERIMENT_DIR = PROJECT_ROOT / "experiments" / "baseline"
EXPERIMENT_DIR.mkdir(parents=True, exist_ok=True)

MODEL_DATA_PATH = DATA_DIR / "buildings_modeling.parquet"
FOLDS_PATH = DATA_DIR / "validation_folds.parquet"

RESULTS_PATH = EXPERIMENT_DIR / "baseline_metrics.csv"
PREDICTIONS_PATH = EXPERIMENT_DIR / "baseline_predictions.csv"
IMPORTANCE_PATH = EXPERIMENT_DIR / "random_forest_feature_importance.csv"
CONFUSION_PATH = EXPERIMENT_DIR / "baseline_confusion_matrices.csv"


# Only these five features are used as model inputs.
FEATURES = [
    "dem_raw",
    "epicenter_raw",
    "fault_raw",
    "lithology_raw",
    "pgv_raw",
]

TARGET = "damage_lev"

LABELS = [1, 2, 3, 4]


# ---------------------------------------------------------
# LOAD DATA
# ---------------------------------------------------------

print("=" * 75)
print("SEISMOTWIN BASELINE EXPERIMENT")
print("=" * 75)

data = pd.read_parquet(MODEL_DATA_PATH)
folds = pd.read_parquet(FOLDS_PATH)

if data["building_id"].duplicated().any():
    raise ValueError("Duplicate building IDs in modelling data.")

if folds["building_id"].duplicated().any():
    # Each building occurs three times in the fold file.
    pass

required = FEATURES + [TARGET, "building_id"]

if not set(required).issubset(data.columns):
    raise ValueError("Required modelling columns are missing.")

print("\nBuildings:", len(data))
print("Features:", FEATURES)
print("Target:", TARGET)


# ---------------------------------------------------------
# JOIN MODELLING DATA WITH FOLD DEFINITIONS
# ---------------------------------------------------------

# ---------------------------------------------------------
# JOIN MODELLING FEATURES WITH FOLD DEFINITIONS
# ---------------------------------------------------------

# The fold dataset already contains damage_lev.
# Therefore, merge only the five input features.

experiment_data = folds.merge(
    data[["building_id"] + FEATURES],
    on="building_id",
    how="left",
    validate="many_to_one",
)

# Verify that no feature values are missing.

if experiment_data[FEATURES].isna().any().any():
    raise ValueError("Missing modelling features after merge.")

# Verify that target labels were preserved correctly.

if experiment_data[TARGET].isna().any():
    raise ValueError("Missing target labels in validation folds.")

print("\nFold records:", len(experiment_data))
print("Feature and target merge: PASSED")




# ---------------------------------------------------------
# EXPERIMENT STORAGE
# ---------------------------------------------------------

all_metrics = []
all_predictions = []
all_importances = []
all_confusion = []


# ---------------------------------------------------------
# RUN THREE LEAVE-ONE-REGION-OUT FOLDS
# ---------------------------------------------------------

for fold_number in sorted(experiment_data["fold"].unique()):

    current = experiment_data[
        experiment_data["fold"] == fold_number
    ]

    train = current[current["split"] == "train"].copy()
    test = current[current["split"] == "test"].copy()

    held_out_region = test["held_out_region"].iloc[0]

    X_train = train[FEATURES]
    y_train = train[TARGET]

    X_test = test[FEATURES]
    y_test = test[TARGET]

    # Verify that the test region is completely held out.
    if set(train["region"]) & set(test["region"]):
        raise ValueError("Training and test regions overlap.")

    print("\n" + "=" * 75)
    print(f"FOLD {fold_number}: TEST REGION = {held_out_region}")
    print("=" * 75)

    print("Training rows:", len(train))
    print("Testing rows:", len(test))

    print("\nTraining label distribution:")
    print(y_train.value_counts().sort_index().to_string())

    print("\nTesting label distribution:")
    print(y_test.value_counts().sort_index().to_string())

    # -----------------------------------------------------
    # MODEL 1: MAJORITY-CLASS BASELINE
    # -----------------------------------------------------

    dummy = DummyClassifier(strategy="most_frequent")

    dummy.fit(X_train, y_train)

    dummy_predictions = dummy.predict(X_test)

    # -----------------------------------------------------
    # MODEL 2: RANDOM FOREST
    # -----------------------------------------------------

    random_forest = RandomForestClassifier(
        n_estimators=300,
        max_features="sqrt",
        min_samples_leaf=3,
        class_weight="balanced_subsample",
        random_state=42,
        n_jobs=-1,
    )

    random_forest.fit(X_train, y_train)

    rf_predictions = random_forest.predict(X_test)

    # -----------------------------------------------------
    # EVALUATE BOTH MODELS
    # -----------------------------------------------------

    model_outputs = {
        "MajorityBaseline": dummy_predictions,
        "RandomForest": rf_predictions,
    }

    for model_name, predictions in model_outputs.items():

        accuracy = accuracy_score(y_test, predictions)

        balanced_accuracy = balanced_accuracy_score(
            y_test,
            predictions
        )

        macro_f1 = f1_score(
            y_test,
            predictions,
            labels=LABELS,
            average="macro",
            zero_division=0,
        )

        weighted_f1 = f1_score(
            y_test,
            predictions,
            labels=LABELS,
            average="weighted",
            zero_division=0,
        )

        print(f"\n{model_name}")
        print("-" * 50)

        print(f"Accuracy:          {accuracy:.4f}")
        print(f"Balanced accuracy: {balanced_accuracy:.4f}")
        print(f"Macro F1:          {macro_f1:.4f}")
        print(f"Weighted F1:       {weighted_f1:.4f}")

        print("\nClassification report:")

        report = classification_report(
            y_test,
            predictions,
            labels=LABELS,
            output_dict=True,
            zero_division=0,
        )

        print(
            classification_report(
                y_test,
                predictions,
                labels=LABELS,
                zero_division=0,
            )
        )

        all_metrics.append({
            "fold": fold_number,
            "held_out_region": held_out_region,
            "model": model_name,
            "train_size": len(train),
            "test_size": len(test),
            "accuracy": accuracy,
            "balanced_accuracy": balanced_accuracy,
            "macro_f1": macro_f1,
            "weighted_f1": weighted_f1,
        })

        # Store per-building predictions.
        for building_id, actual, predicted in zip(
            test["building_id"],
            y_test,
            predictions,
        ):
            all_predictions.append({
                "building_id": building_id,
                "fold": fold_number,
                "held_out_region": held_out_region,
                "model": model_name,
                "actual": actual,
                "predicted": predicted,
            })

        # Store confusion matrix.
        matrix = confusion_matrix(
            y_test,
            predictions,
            labels=LABELS,
        )

        for actual_index, actual_label in enumerate(LABELS):
            for predicted_index, predicted_label in enumerate(LABELS):

                all_confusion.append({
                    "fold": fold_number,
                    "held_out_region": held_out_region,
                    "model": model_name,
                    "actual_label": actual_label,
                    "predicted_label": predicted_label,
                    "count": int(
                        matrix[actual_index, predicted_index]
                    ),
                })

    # -----------------------------------------------------
    # RANDOM FOREST FEATURE IMPORTANCE
    # -----------------------------------------------------

    for feature, importance in zip(
        FEATURES,
        random_forest.feature_importances_,
    ):
        all_importances.append({
            "fold": fold_number,
            "held_out_region": held_out_region,
            "feature": feature,
            "importance": importance,
        })


# ---------------------------------------------------------
# SAVE EXPERIMENT RESULTS
# ---------------------------------------------------------

metrics_df = pd.DataFrame(all_metrics)
predictions_df = pd.DataFrame(all_predictions)
importance_df = pd.DataFrame(all_importances)
confusion_df = pd.DataFrame(all_confusion)

metrics_df.to_csv(RESULTS_PATH, index=False)
predictions_df.to_csv(PREDICTIONS_PATH, index=False)
importance_df.to_csv(IMPORTANCE_PATH, index=False)
confusion_df.to_csv(CONFUSION_PATH, index=False)


# ---------------------------------------------------------
# POOLED OUT-OF-REGION PERFORMANCE
# ---------------------------------------------------------

print("\n" + "=" * 75)
print("POOLED OUT-OF-REGION PERFORMANCE")
print("=" * 75)

for model_name in ["MajorityBaseline", "RandomForest"]:

    subset = predictions_df[
        predictions_df["model"] == model_name
    ]

    actual = subset["actual"]
    predicted = subset["predicted"]

    print(f"\n{model_name}")
    print("-" * 50)

    print(
        "Accuracy:",
        round(accuracy_score(actual, predicted), 4)
    )

    print(
        "Balanced accuracy:",
        round(balanced_accuracy_score(actual, predicted), 4)
    )

    print(
        "Macro F1:",
        round(
            f1_score(
                actual,
                predicted,
                labels=LABELS,
                average="macro",
                zero_division=0,
            ),
            4,
        )
    )

    print(
        "Weighted F1:",
        round(
            f1_score(
                actual,
                predicted,
                labels=LABELS,
                average="weighted",
                zero_division=0,
            ),
            4,
        )
    )


# ---------------------------------------------------------
# FEATURE IMPORTANCE SUMMARY
# ---------------------------------------------------------

print("\n" + "=" * 75)
print("AVERAGE RANDOM FOREST FEATURE IMPORTANCE")
print("=" * 75)

average_importance = (
    importance_df
    .groupby("feature")["importance"]
    .mean()
    .sort_values(ascending=False)
)

print(average_importance.to_string())


# ---------------------------------------------------------
# COMPLETION
# ---------------------------------------------------------

print("\n" + "=" * 75)
print("BASELINE EXPERIMENT COMPLETED")
print("=" * 75)

print("\nSaved experiment files:")
print(RESULTS_PATH)
print(PREDICTIONS_PATH)
print(IMPORTANCE_PATH)
print(CONFUSION_PATH)

print("\nTotal predictions:", len(predictions_df))

print("\nExpected predictions per model:", len(data))
print(
    "Actual Random Forest predictions:",
    len(predictions_df[
        predictions_df["model"] == "RandomForest"
    ])
)

print("\nALL BASELINE EXPERIMENTS COMPLETED.")
