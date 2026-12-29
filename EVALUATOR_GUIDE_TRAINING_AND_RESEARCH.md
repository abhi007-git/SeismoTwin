# SeismoTwin — Evaluator Guide (Part 2): How We Built & Trained the Research System

> **Who this guide is for:** Evaluators who want to understand the **science, data pipeline, model training, uncertainty math, inspection prioritisation, simulation engine, and statistical testing**—explained clearly without needing to read 90 Python scripts.
> **Companion guide:** Read [EVALUATOR_GUIDE_WEBSITE.md](./EVALUATOR_GUIDE_WEBSITE.md) for the website tour and 5-minute demo script.

---

## 1. The Big Picture Pipeline

SeismoTwin is built in **7 reproducible Python stages** located under `src/`:

```mermaid
flowchart LR
    S1["1. Data & Raster\nIntegration\n(src/data/)"] --> S2["2. Spatial Graph\n50m Radius\n(EPSG:32637)"]
    S2 --> S3["3. Spatial Block\n5-Fold CV Splits\n(no random leak)"]
    S3 --> S4["4. Model Training\nMLP & GCN + Ablations\n(90 .pt checkpoints)"]
    S4 --> S5["5. Uncertainty &\nDisagreement\n(Entropy / MAD)"]
    S5 --> S6["6. Inspection\nPrioritisation\n(VOI / EVSI)"]
    S6 --> S7["7. Disruption Sim\n& Max-T Stats\n(79,920 runs · 720 tests)"]
```

Every single output is saved in `data/processed/`, `models/`, `experiments/`, and `reports/`, and served live by FastAPI (`src/api/dashboard_api.py` + `observatory_routes.py`).

---

## 2. The Dataset & Input Features

### Building Inventory (`30,122` total buildings)
- **Antakya:** `23,167` buildings (`23,165 Polygon`, `2 MultiPolygon` footprints)
- **Jindires:** `6,081` buildings (`6,081 Polygon` footprints)
- **Nurdagi:** `874` buildings (`874 Polygon` footprints)
- Each building has a unique canonical identifier (e.g., `NURDAGI_000026`), verified geometry matched to the integrated dataset, and a numeric damage category **`damage_lev` from `1` to `4`** (minor/intact → collapse risk).

### Five Raw Hazard & Site Features
Both AI models receive the exact same 5 input features (standardized using **only the training fold's mean and standard deviation** to prevent data leakage):

| Feature | Plain-Language Meaning |
| --- | --- |
| `dem_raw` | Ground elevation from the Digital Elevation Model (DEM) |
| `epicenter_raw` | Distance from the earthquake epicenter |
| `fault_raw` | Distance from the mapped fault rupture |
| `lithology_raw` | Local rock / soil / geological category |
| `pgv_raw` | Peak Ground Velocity (how fast the ground shook) |

### Two Coordinate Systems (Why Both?)
- **`EPSG:4326`** (latitude/longitude degrees) for web maps, GeoJSON files, and public coordinates.
- **`EPSG:32637`** (UTM Zone 37N, **meters**) for accurate physical distance calculations when constructing the 50m neighbor graph.

---

## 3. Building the 50m Spatial Proximity Graph

Real cities are spatially clustered—neighboring buildings often share soil conditions, shaking intensity, and urban density. We constructed a proximity graph connecting **two buildings inside the same region if their centroids are within 50 meters** (Euclidean distance in `EPSG:32637`):

- **Nodes:** `30,122` buildings
- **Undirected edges:** `351,434` connections
- **Directed edges (symmetric CSR format for fast GPU/API lookup):** `702,868`
- **Isolated nodes (0 neighbors within 50m):** `87`
- **Cross-region edges:** `0` (Antakya, Jindires, and Nurdagi are never linked together)

> **Honest Meaning:** These edges represent **geographic closeness only**—they are *not* verified roads, water/power lines, or structural load-bearing links.

---

## 4. How We Prevented Data Leakage (Spatial Block Cross-Validation)

A common mistake in geospatial ML is using a **random train/test split**. If Building A is in training and Building B next door is in testing, the model "cheats" by memorizing the neighborhood instead of genuinely generalizing.

Instead, SeismoTwin uses **5-fold spatially blocked cross-validation per region** (`src/infrastructure/prepare_gnn_spatial_folds.py`):
- Each region is divided into geographic spatial folds (`antakya_fold_1..5`, `jindires_fold_1..5`, `nurdagi_fold_1..5`).
- Feature normalization (`mean`, `std`) is computed **strictly from each training fold** and saved inside that fold's `.pt` checkpoint.
- Every number shown in the website's Overview and Research pages is an **out-of-fold** prediction—meaning each building was evaluated by a model that did **not** train on it.

---

## 5. The Two Model Families & Saved Checkpoints (`90` total `.pt` files)

We compared a **non-spatial baseline** against a **spatial graph neural network** with identical input features and hidden capacity so the comparison is fair:

### Model A — `SpatialMLP` (Tabular Baseline)
- **Architecture:** `Linear(5 → 64) → ReLU → Dropout(0.3) → Linear(64 → 4)`
- **Uses neighbor edges?** **No** — looks strictly at the single building's 5 features.
- **Checkpoints saved:** `15` (`3 regions × 5 folds`) in `models/baselines/spatial_mlp_50m/`.

### Model B — `SeismoGCN` (50m Spatial Graph Convolutional Network)
- **Architecture:** `GCNConv(5 → 64) → ReLU → Dropout(0.3) → GCNConv(64 → 4)`
- **Uses neighbor edges?** **Yes** — aggregates information across each building's **2-hop 50m neighborhood** (matching the exact 2-layer message passing used live during `POST /api/v1/models/predict`).
- **Checkpoints saved:** `15` primary (`models/gnn/spatial_gcn_50m/`) + **`60` class-weighting loss-ablation checkpoints** (`models/gnn/gcn_loss_ablation_50m/{effective, inverse, sqrt, unweighted}/`) = **75 GCN checkpoints** (90 checkpoints total across MLP + GCN).

### What Happened During Training? (Honest Findings)
- **Out-of-fold Macro-F1:** **MLP ≈ `31.29%`**, **GCN ≈ `31.15%`**.
- **Why are scores modest?** Two real scientific reasons:
  1. Only 5 coarse site/hazard features are available (no structural drawings, building age, floor count, construction quality, or soft-story indicators).
  2. Damage classes `1`–`4` are imbalanced, and spatially blocked splits remove artificial neighborhood memorization.
- **Key scientific takeaway:** Adding a 50m proximity graph **did not magically jump Macro-F1** on these 5 features—which is why SeismoTwin highlights **uncertainty, disagreement, and rigorous loss-ablation audits** rather than claiming unrealistic 95% accuracy.

---

## 6. Uncertainty & Model Disagreement

Instead of blindly trusting a single predicted class, SeismoTwin computes:
- **Normalized Predictive Entropy** (`0` = completely sure on 1 class; `1` = equally unsure across all 4 classes).
- **Model Disagreement Flag:** True whenever `mlp_predicted ≠ gcn_predicted` (for example, `66` of `874` buildings in Nurdagi).
- **Probability Mean Absolute Difference:** How far apart the MLP and GCN probability vectors are.

These signals are **honest review triggers**—telling human teams where predictions are shaky.

---

## 7. Inspection Prioritisation & Value of Information (VOI)

When you can only inspect a small budget (e.g., `5%` of buildings = `1,506` buildings across the dataset), which ones should you pick?

SeismoTwin evaluates **6 strategies** under both **Global** (pool all 3 regions) and **Region-Stratified** (proportional quotas per region) allocations, across inspection reliability levels **`q ∈ {60%, 75%, 90%}`**:

1. **`random`** — Baseline random selection.
2. **`highest_uncertainty`** — Pick buildings with the highest normalized entropy.
3. **`highest_spatial_degree`** — Pick the most densely connected buildings (most 50m neighbors).
4. **`uncertainty_x_connectivity`** — Multiply uncertainty by spatial connectivity.
5. **`voi_unweighted`** — Expected Value of Sample Information (**EVSI**): estimates how much learning a building's true state improves decisions without neighbor weighting.
6. **`voi_spatial_weighted`** — **EVSI weighted by 50m spatial connectivity**: prioritizes uncertain buildings whose inspection resolves the greatest neighborhood-level decision risk.

---

## 8. Conditional Disruption Simulations & Statistical Testing

To test whether ranking strategies actually matter in a stylized disruption setting, we built a **discrete-time stochastic propagation model** over the exact 50m CSR spatial graph (`src/simulation/` & `observatory_service.py`):

- **How each trial works (paired Monte Carlo):**
  1. Start with the exact same random seed buildings for both the **inspected policy** and a **no-inspection baseline**.
  2. Selected (inspected) buildings can contain/block onward propagation with probability **`q`** (*containment success probability*).
  3. Over discrete time steps up to a corrected horizon (so runs finish cleanly without artificial truncation), uncontained active nodes propagate across 50m edges with probability `p_trans` for `infectious_duration` steps.
  4. Compare **affected buildings** (policy vs. baseline) to compute **absolute reduction** and **relative reduction**.
- **Archive scale & audit verification:**
  - `horizon_corrected_run_metrics.csv`: **`79,920` completed simulation runs** (**`0` truncated runs** after horizon extension!).
  - `horizon_corrected_overall_summary.csv`: `432` summary rows.
  - `horizon_corrected_scenario_summary.csv`: `3,996` scenario rows.
  - `horizon_corrected_best_policy.csv`: `72` best-policy rows.
  - Independent verification checks: **`54 passed / 0 failed`**.
- **Statistical rigor (`repeated_transmission_paired_max_t_results.csv`):**
  - **`720` paired simultaneous max-T bootstrap comparisons** (`5,000` bootstrap replicates per family).
  - Each row reports **`mean_paired_difference`**, **`simultaneous_ci95_lower`**, **`simultaneous_ci95_upper`**, and whether the simultaneous interval **includes zero** (so we never cherry-pick unadjusted p-values!).

---

## 9. External Validation & Key Research Limitations

Always share these limitations transparently with evaluators:

1. **Unresolved ground-truth provenance:** The supplied `damage_lev` labels (`1`–`4`) lack independent field-verified ground-truth provenance in this repository; external comparisons (`microsoft_nurdagi_*`, `unosat_jindires_*` in `data/processed/external_matching/`) are preserved strictly as supporting evidence.
2. **Proximity graph ≠ real infrastructure:** 50m edges reflect Euclidean centroid proximity only—not actual road networks, utility lifelines, or structural pounding risk.
3. **Conditional simulations:** Simulation reductions depend entirely on the assumed transmission/containment parameters; they are **not** measured real-world earthquake loss reductions.
4. **No structural certification:** Predictions, entropy scores, and the optional 3D twin preview cannot substitute for licensed field engineers.

---

## 10. Quick Map of Key Repository Code

| Folder | What Lives There |
| --- | --- |
| `src/data/` | Ingestion, raster sampling, external matching, dataset validation |
| `src/features/` | Modeling dataset prep, spatial block baseline & fold audits |
| `src/infrastructure/` | 50m graph builder, `train_spatial_mlp.py`, `train_spatial_gcn.py`, `run_gcn_loss_ablation.py`, leakage audits |
| `src/uncertainty/` | Entropy, model disagreement, feature separability & confusion analyses |
| `src/inspection/` | Candidate scoring, robustness audit, VOI/EVSI simulation, spatial ablation |
| `src/simulation/` | Disruption simulation, horizon correction, repeated transmission, max-T statistics |
| `src/api/` | Live FastAPI backend (`dashboard_api.py`, `observatory_routes.py`, `observatory_service.py`) |
| `models/` | All 90 trained PyTorch `.pt` checkpoints |
| `experiments/` | Horizon-corrected simulation CSVs, ablation outputs, max-T statistics, uncertainty audits |

---

## 11. v3 Explainability, Strategy Comparison & Robustness Methods

Added in commit `7a1479f` without modifying any original datasets, checkpoints, or experiment outputs:

- **Building-level explainability (`POST /api/v1/models/explain`):**
  - Loads saved `SpatialMLP` `.pt` weights (`{region}_fold_{fold}_mlp.pt`) with training-fold mean/std standardization.
  - Computes **controlled baseline perturbation** (`ΔP_i = P(x)_{c*} - P(x_{-i})_{c*}` replacing feature `i` with training-fold mean `z_i = 0`), **±1 SD sensitivity**, and exact autograd **`Input × Gradient`** (`z_i · ∂logit_{c*} / ∂z_i`).
  - Explicitly distinguishes **local individual sensitivity** from **global feature ablation**, and warns that feature influence is **non-causal**.
- **Identical-constraint strategy comparison (`POST /api/v1/inspection/compare`):**
  - Evaluates 2–6 ranking strategies on the **exact same** building population, region, budget fraction, allocation rule, and reliability quantile `q`.
  - Returns exact pairwise **overlap counts**, **Jaccard similarity matrix** (`|A ∩ B| / |A ∪ B|`), **unique selections** (`|A \ ⋃_{B≠A} B|`), and top **consensus buildings** chosen by ≥2 strategies.
- **Robustness & sensitivity aggregation (`GET /api/v1/experiments/robustness`):**
  - Surfaces 7 real completed experiment artifacts: `spatial_feature_ablation` (`48` rows), `gcn_loss_ablation_50m` (`16` rows), `inspection_voi_budget_stability` (`180` rows), `inspection_voi_reliability_stability` (`36` rows), `inspection_voi_strategy_overlap` (`810` rows), `spatial_gcn_50m` fold variance (`18` rows), and `external_validation_confidence` (`Microsoft Nurdagi`: `834` total, `637 ≥90%` overlap; `UNOSAT Jindires`: `500` exact point matches, mean distance `1.056 m`).
- **Note on external comparison vs. validation:** Microsoft Nurdagi and UNOSAT Jindires matches remain **external comparison evidence**, not exhaustive independent field validation.
