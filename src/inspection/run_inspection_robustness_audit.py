
from pathlib import Path
from itertools import combinations
import json
import math

import numpy as np
import pandas as pd


# ============================================================
# 1. PROJECT CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

CANDIDATE_PATH = (
    ROOT
    / "experiments"
    / "inspection_voi"
    / "inspection_voi_candidate_scores.csv"
)

EDGE_PATH = (
    ROOT
    / "data"
    / "processed"
    / "building_graph_edges_50m.parquet"
)

OUTPUT_DIR = (
    ROOT
    / "experiments"
    / "inspection_voi_robustness"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

EXPECTED_BUILDINGS = 30122

BUDGETS = [0.01, 0.05, 0.10]

RELIABILITIES = [60, 75, 90]


# ============================================================
# 2. STRATEGY DEFINITIONS
# ============================================================

STRATEGIES = {
    "random": {
        "global": "rank_global_random",
        "regional": "rank_region_random",
    },

    "highest_uncertainty": {
        "global": "rank_global_highest_uncertainty",
        "regional": "rank_region_highest_uncertainty",
    },

    "highest_spatial_degree": {
        "global": "rank_global_highest_spatial_degree",
        "regional": "rank_region_highest_spatial_degree",
    },

    "uncertainty_x_connectivity": {
        "global": "rank_global_uncertainty_x_connectivity",
        "regional": "rank_region_uncertainty_x_connectivity",
    },
}

for q in RELIABILITIES:

    STRATEGIES[f"voi_unweighted_q{q}"] = {
        "global": f"rank_global_voi_unweighted_q{q}",
        "regional": f"rank_region_voi_unweighted_q{q}",
    }

    STRATEGIES[f"voi_spatial_weighted_q{q}"] = {
        "global": f"rank_global_voi_spatial_weighted_q{q}",
        "regional": f"rank_region_voi_spatial_weighted_q{q}",
    }


# ============================================================
# 3. GENERAL VALIDATION
# ============================================================

def require(condition, message):

    if not condition:
        raise ValueError(message)


def validate_rank_column(data, column, regional=False):

    require(
        column in data.columns,
        f"Missing ranking column: {column}",
    )

    values = pd.to_numeric(
        data[column],
        errors="coerce",
    )

    require(
        values.notna().all(),
        f"Missing ranking values: {column}",
    )

    require(
        np.isfinite(values.to_numpy(dtype=float)).all(),
        f"Non-finite ranking values: {column}",
    )

    if regional:

        for region, group in data.groupby("region"):

            ranks = group[column].to_numpy(dtype=float)

            require(
                len(np.unique(ranks)) == len(group),
                (
                    f"Duplicate regional ranks in "
                    f"{column}, region={region}"
                ),
            )

    else:

        ranks = values.to_numpy(dtype=float)

        require(
            len(np.unique(ranks)) == len(data),
            f"Duplicate global ranks: {column}",
        )


# ============================================================
# 4. LOAD DATA
# ============================================================

def load_data():

    print("\n[1/7] Loading candidate scores and graph edges...")

    require(
        CANDIDATE_PATH.exists(),
        f"Candidate file missing: {CANDIDATE_PATH}",
    )

    require(
        EDGE_PATH.exists(),
        f"Graph edge file missing: {EDGE_PATH}",
    )

    data = pd.read_csv(CANDIDATE_PATH)

    edges = pd.read_parquet(EDGE_PATH)

    print("Candidate buildings:", len(data))
    print("Graph edges:", len(edges))

    require(
        len(data) == EXPECTED_BUILDINGS,
        "Unexpected candidate count.",
    )

    required_columns = {
        "building_id",
        "region",
        "node_index",
        "fold",
        "spatial_degree",
        "uncertainty_priority_score",
        "normalized_entropy",
    }

    require(
        required_columns.issubset(data.columns),
        "Candidate file is missing required columns.",
    )

    require(
        data["building_id"].is_unique,
        "Duplicate building IDs.",
    )

    require(
        data["node_index"].is_unique,
        "Duplicate node indices.",
    )

    require(
        data["region"].notna().all(),
        "Missing region values.",
    )

    node_indices = data["node_index"].to_numpy(dtype=int)

    require(
        np.array_equal(
            np.sort(node_indices),
            np.arange(len(data)),
        ),
        "Node indices are not a contiguous 0-based range.",
    )

    required_edge_columns = {
        "source_node",
        "target_node",
    }

    require(
        required_edge_columns.issubset(edges.columns),
        "Graph edge file is missing required columns.",
    )

    source = edges["source_node"].to_numpy(dtype=int)

    target = edges["target_node"].to_numpy(dtype=int)

    require(
        np.all((source >= 0) & (source < len(data))),
        "Invalid source node index.",
    )

    require(
        np.all((target >= 0) & (target < len(data))),
        "Invalid target node index.",
    )

    require(
        np.all(source != target),
        "Self-loop detected in graph.",
    )

    # Canonical undirected edge representation.

    edge_pairs = np.column_stack([
        np.minimum(source, target),
        np.maximum(source, target),
    ])

    edge_pairs = np.unique(
        edge_pairs,
        axis=0,
    )

    source = edge_pairs[:, 0]
    target = edge_pairs[:, 1]

    print("Unique undirected edges:", len(source))

    require(
        len(source) > 0,
        "No graph edges found.",
    )

    # Validate every ranking column.

    for strategy, columns in STRATEGIES.items():

        validate_rank_column(
            data,
            columns["global"],
            regional=False,
        )

        validate_rank_column(
            data,
            columns["regional"],
            regional=True,
        )

    print("Candidate identity validation: PASSED")
    print("Graph index validation: PASSED")
    print("Ranking column validation: PASSED")

    return data, source, target


# ============================================================
# 5. REGIONAL QUOTAS
# ============================================================

def calculate_region_quotas(data, budget_count):

    region_sizes = (
        data["region"]
        .value_counts()
        .sort_index()
    )

    raw_quotas = (
        region_sizes / len(data)
    ) * budget_count

    quotas = np.floor(
        raw_quotas
    ).astype(int)

    remaining = (
        budget_count - quotas.sum()
    )

    fractional = (
        raw_quotas - quotas
    ).sort_values(
        ascending=False,
        kind="stable",
    )

    for region in fractional.index[:remaining]:

        quotas.loc[region] += 1

    require(
        quotas.sum() == budget_count,
        "Regional quota total does not match budget.",
    )

    return quotas.to_dict()


# ============================================================
# 6. BUILD SELECTIONS
# ============================================================

def select_buildings(
    data,
    strategy,
    allocation,
    budget_fraction,
):

    budget_count = int(
        math.ceil(
            len(data) * budget_fraction
        )
    )

    columns = STRATEGIES[strategy]

    if allocation == "global":

        selected = (
            data.sort_values(
                columns["global"],
                ascending=True,
            )
            .head(budget_count)
            .copy()
        )

    elif allocation == "region_stratified":

        quotas = calculate_region_quotas(
            data,
            budget_count,
        )

        parts = []

        for region, quota in quotas.items():

            region_data = data[
                data["region"] == region
            ]

            part = (
                region_data.sort_values(
                    columns["regional"],
                    ascending=True,
                )
                .head(quota)
                .copy()
            )

            parts.append(part)

        selected = pd.concat(
            parts,
            ignore_index=True,
        )

    else:

        raise ValueError(
            f"Unknown allocation: {allocation}"
        )

    require(
        len(selected) == budget_count,
        (
            f"Selection count mismatch for "
            f"{strategy}, {allocation}, {budget_fraction}"
        ),
    )

    require(
        selected["building_id"].is_unique,
        "Duplicate buildings in selection.",
    )

    return selected


# ============================================================
# 7. SPATIAL REDUNDANCY METRICS
# ============================================================

def calculate_spatial_metrics(
    selected,
    source,
    target,
    total_buildings,
    total_edges,
):

    selected_indices = selected[
        "node_index"
    ].to_numpy(dtype=int)

    mask = np.zeros(
        total_buildings,
        dtype=bool,
    )

    mask[selected_indices] = True

    internal_mask = (
        mask[source] & mask[target]
    )

    internal_source = source[internal_mask]

    internal_target = target[internal_mask]

    internal_edges = len(internal_source)

    if internal_edges > 0:

        connected_nodes = np.unique(
            np.concatenate([
                internal_source,
                internal_target,
            ])
        )

        connected_fraction = (
            len(connected_nodes)
            / len(selected)
        )

    else:

        connected_fraction = 0.0

    mean_internal_degree = (
        2 * internal_edges / len(selected)
    )

    # Expected internal edges for a uniformly random
    # selection of the same size.

    n = len(selected)
    N = total_buildings

    expected_random_edges = (
        total_edges
        * n
        * (n - 1)
        / (N * (N - 1))
    )

    redundancy_ratio = (
        internal_edges / expected_random_edges
        if expected_random_edges > 0
        else np.nan
    )

    return {
        "internal_graph_edges": internal_edges,

        "selected_nodes_with_selected_neighbor_fraction":
            connected_fraction,

        "mean_internal_degree":
            mean_internal_degree,

        "expected_random_internal_edges":
            expected_random_edges,

        "spatial_redundancy_ratio":
            redundancy_ratio,
    }


# ============================================================
# 8. SELECTION METRICS
# ============================================================

def calculate_selection_metrics(
    selected,
    data,
    source,
    target,
    strategy,
    allocation,
    budget,
    reliability,
):

    q = reliability

    unweighted_column = (
        f"evsi_unweighted_q{q}"
    )

    weighted_column = (
        f"evsi_spatial_weighted_q{q}"
    )

    unweighted_gain = selected[
        unweighted_column
    ].sum()

    weighted_gain = selected[
        weighted_column
    ].sum()

    spatial_metrics = calculate_spatial_metrics(
        selected,
        source,
        target,
        len(data),
        len(source),
    )

    population_shares = (
        data["region"].value_counts(normalize=True)
    )

    selected_counts = (
        selected["region"].value_counts()
    )

    selected_shares = (
        selected_counts / len(selected)
    )

    all_regions = sorted(
        data["region"].unique()
    )

    regional_deviations = []

    regional_counts = {}

    for region in all_regions:

        population_share = float(
            population_shares.get(region, 0)
        )

        selected_share = float(
            selected_shares.get(region, 0)
        )

        regional_deviations.append(
            abs(selected_share - population_share)
        )

        regional_counts[region] = int(
            selected_counts.get(region, 0)
        )

    return {
        "reliability": q,

        "strategy": strategy,

        "allocation": allocation,

        "budget_fraction": budget,

        "budget_buildings": len(selected),

        "expected_total_unweighted_gain":
            float(unweighted_gain),

        "expected_total_spatial_weighted_gain":
            float(weighted_gain),

        "mean_unweighted_evsi":
            float(selected[unweighted_column].mean()),

        "mean_spatial_weighted_evsi":
            float(selected[weighted_column].mean()),

        "mean_uncertainty":
            float(selected["uncertainty_priority_score"].mean()),

        "mean_spatial_degree":
            float(selected["spatial_degree"].mean()),

        "max_regional_share_deviation":
            float(max(regional_deviations)),

        "regional_counts":
            json.dumps(regional_counts),

        **spatial_metrics,
    }


# ============================================================
# 9. PAIRWISE STRATEGY OVERLAP
# ============================================================

def calculate_strategy_overlap(selections):

    print("\n[4/7] Calculating strategy overlap...")

    records = []

    for scenario, strategy_sets in selections.items():

        reliability, allocation, budget = scenario

        for strategy_a, strategy_b in combinations(
            sorted(strategy_sets.keys()),
            2,
        ):

            set_a = strategy_sets[strategy_a]
            set_b = strategy_sets[strategy_b]

            intersection = set_a & set_b
            union = set_a | set_b

            jaccard = (
                len(intersection) / len(union)
                if union else 0.0
            )

            smaller_overlap = (
                len(intersection)
                / min(len(set_a), len(set_b))
            )

            records.append({
                "reliability": reliability,
                "allocation": allocation,
                "budget_fraction": budget,
                "strategy_a": strategy_a,
                "strategy_b": strategy_b,
                "intersection_count": len(intersection),
                "union_count": len(union),
                "jaccard_similarity": jaccard,
                "smaller_selection_overlap": smaller_overlap,
            })

    return pd.DataFrame(records)


# ============================================================
# 10. RELIABILITY STABILITY
# ============================================================

def calculate_reliability_stability(selections):

    print("\n[5/7] Calculating reliability stability...")

    records = []

    for allocation in [
        "global",
        "region_stratified",
    ]:

        for budget in BUDGETS:

            for family in [
                "voi_unweighted",
                "voi_spatial_weighted",
            ]:

                for q_a, q_b in combinations(
                    RELIABILITIES,
                    2,
                ):

                    strategy_a = f"{family}_q{q_a}"
                    strategy_b = f"{family}_q{q_b}"

                    set_a = selections[
                        (q_a, allocation, budget)
                    ][strategy_a]

                    set_b = selections[
                        (q_b, allocation, budget)
                    ][strategy_b]

                    intersection = set_a & set_b
                    union = set_a | set_b

                    records.append({
                        "allocation": allocation,
                        "budget_fraction": budget,
                        "strategy_family": family,
                        "reliability_a": q_a,
                        "reliability_b": q_b,
                        "intersection_count": len(intersection),
                        "jaccard_similarity": (
                            len(intersection) / len(union)
                            if union else 0.0
                        ),
                        "selection_overlap_fraction": (
                            len(intersection) / len(set_a)
                        ),
                    })

    return pd.DataFrame(records)


# ============================================================
# 11. BUDGET STABILITY
# ============================================================

def calculate_budget_stability(selections):

    print("\n[6/7] Calculating budget stability...")

    records = []

    for reliability in RELIABILITIES:

        for allocation in [
            "global",
            "region_stratified",
        ]:

            for strategy in STRATEGIES:

                for budget_a, budget_b in combinations(
                    BUDGETS,
                    2,
                ):

                    set_a = selections[
                        (reliability, allocation, budget_a)
                    ][strategy]

                    set_b = selections[
                        (reliability, allocation, budget_b)
                    ][strategy]

                    smaller = (
                        set_a
                        if len(set_a) <= len(set_b)
                        else set_b
                    )

                    larger = (
                        set_b
                        if len(set_a) <= len(set_b)
                        else set_a
                    )

                    intersection = set_a & set_b
                    union = set_a | set_b

                    records.append({
                        "reliability": reliability,
                        "allocation": allocation,
                        "strategy": strategy,
                        "budget_a": budget_a,
                        "budget_b": budget_b,
                        "intersection_count": len(intersection),
                        "jaccard_similarity": (
                            len(intersection) / len(union)
                            if union else 0.0
                        ),
                        "smaller_budget_containment": (
                            len(smaller & larger) / len(smaller)
                        ),
                    })

    return pd.DataFrame(records)


# ============================================================
# 12. MAIN EXPERIMENT
# ============================================================

def main():

    data, source, target = load_data()

    print("\n[2/7] Validating EVSI inputs...")

    for q in RELIABILITIES:

        for column in [
            f"evsi_unweighted_q{q}",
            f"evsi_spatial_weighted_q{q}",
        ]:

            require(
                column in data.columns,
                f"Missing EVSI column: {column}",
            )

            values = data[column].to_numpy(dtype=float)

            require(
                np.isfinite(values).all(),
                f"Non-finite EVSI values in {column}.",
            )

            require(
                (values >= -1e-10).all(),
                f"Negative EVSI values in {column}.",
            )

    print("EVSI validation: PASSED")

    print("\n[3/7] Generating inspection selections...")

    allocations = [
        "global",
        "region_stratified",
    ]

    selections = {}

    metric_records = []

    for reliability in RELIABILITIES:

        for allocation in allocations:

            for budget in BUDGETS:

                scenario = (
                    reliability,
                    allocation,
                    budget,
                )

                selections[scenario] = {}

                for strategy in STRATEGIES:

                    selected = select_buildings(
                        data,
                        strategy,
                        allocation,
                        budget,
                    )

                    selected_ids = set(
                        selected["node_index"].astype(int)
                    )

                    selections[scenario][strategy] = (
                        selected_ids
                    )

                    metrics = calculate_selection_metrics(
                        selected,
                        data,
                        source,
                        target,
                        strategy,
                        allocation,
                        budget,
                        reliability,
                    )

                    metric_records.append(metrics)

    metrics_df = pd.DataFrame(metric_records)

    print(
        "Selection scenarios:",
        len(metrics_df),
    )

    print(
        "Selection generation: PASSED"
    )

    overlap_df = calculate_strategy_overlap(
        selections
    )

    reliability_df = calculate_reliability_stability(
        selections
    )

    budget_df = calculate_budget_stability(
        selections
    )

    # ========================================================
    # 13. SAVE OUTPUTS
    # ========================================================

    print("\n[7/7] Saving robustness audit outputs...")

    outputs = {
        "inspection_voi_robustness_metrics.csv":
            metrics_df,

        "inspection_voi_strategy_overlap.csv":
            overlap_df,

        "inspection_voi_reliability_stability.csv":
            reliability_df,

        "inspection_voi_budget_stability.csv":
            budget_df,
    }

    for filename, frame in outputs.items():

        frame.to_csv(
            OUTPUT_DIR / filename,
            index=False,
        )

        print("Saved:", filename)

    config = {
        "project": "SeismoTwin",

        "audit": "Inspection prioritization robustness",

        "candidate_count": len(data),

        "unique_undirected_edges": len(source),

        "budgets": BUDGETS,

        "reliabilities": RELIABILITIES,

        "strategy_count": len(STRATEGIES),

        "allocation_policies": allocations,

        "spatial_redundancy_definition": (
            "Observed selected-induced graph edges "
            "divided by expected edges under uniform "
            "random selection of equal size."
        ),

        "limitations": [
            "Robustness metrics are based on the existing "
            "hypothetical inspection observation model.",

            "Spatial edges represent nearby-building "
            "connectivity, not verified infrastructure dependencies.",

            "Spatial redundancy is a graph-proximity diagnostic, "
            "not a physical damage correlation model.",

            "Budget stability measures nested ranking selections "
            "and does not independently validate ranking quality.",

            "Regional representation is measured against "
            "the observed dataset composition.",

            "No real inspection outcomes or emergency-response "
            "utility measurements are available.",
        ],
    }

    with open(
        OUTPUT_DIR / "inspection_voi_robustness_config.json",
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            config,
            file,
            indent=4,
        )

    # ========================================================
    # 14. FINAL REPORT
    # ========================================================

    print("\n" + "=" * 85)

    print("SEISMOTWIN: INSPECTION VOI ROBUSTNESS AUDIT")

    print("=" * 85)

    print("\n5% BUDGET: GLOBAL ALLOCATION, 75% RELIABILITY")

    report = metrics_df[
        (
            metrics_df["budget_fraction"] == 0.05
        )
        &
        (
            metrics_df["allocation"] == "global"
        )
        &
        (
            metrics_df["reliability"] == 75
        )
    ].sort_values(
        "expected_total_unweighted_gain",
        ascending=False,
    )

    report_columns = [
        "strategy",
        "expected_total_unweighted_gain",
        "expected_total_spatial_weighted_gain",
        "mean_spatial_degree",
        "internal_graph_edges",
        "spatial_redundancy_ratio",
        "max_regional_share_deviation",
    ]

    print(
        report[report_columns]
        .round(5)
        .to_string(index=False)
    )

    print("\nSTRATEGY OVERLAP RECORDS:", len(overlap_df))

    print(
        "RELIABILITY STABILITY RECORDS:",
        len(reliability_df),
    )

    print(
        "BUDGET STABILITY RECORDS:",
        len(budget_df),
    )

    print("\nOUTPUT DIRECTORY:")
    print(OUTPUT_DIR)

    print(
        "\nINSPECTION VOI ROBUSTNESS AUDIT: PASSED"
    )


if __name__ == "__main__":
    main()
