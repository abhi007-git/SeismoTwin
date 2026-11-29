
from pathlib import Path
import pandas as pd

ROOT = Path(r"C:\Projects\SeismoTwin\experiments")

OUTPUT = ROOT / "final_project_audit" / "FINAL_EVIDENCE_EXTRACT.txt"
OUTPUT.parent.mkdir(parents=True, exist_ok=True)

TEXT_FILES = [
    "damage_label_provenance/damage_label_provenance_report.txt",
    "damage_label_provenance/processing_lineage_remastered_report.txt",
    "damage_label_source_identity/source_identity_report.txt",
    "regional_feature_distribution_bias/audit_summary.txt",
]

CSV_FILES = [
    "damage_label_provenance/damage_lev_class_counts.csv",
    "damage_label_source_identity/label_distribution_comparison.csv",
    "damage_label_source_identity/master_label_consistency.csv",
    "external_building_level/building_level_association_summary.csv",
    "external_validation/external_label_association_results.csv",
    "external_validation/microsoft_confidence_results.csv",
    "external_validation/unosat_confidence_results.csv",
    "external_validation_confidence/external_matching_confidence_summary.csv",
    "external_validation_confidence/microsoft_overlap_thresholds.csv",
    "external_validation_confidence/unosat_distance_distribution.csv",
    "class_separability/feature_mutual_information.csv",
    "class_separability/feature_means_by_class.csv",
    "regional_feature_separability/feature_separability_summary.csv",
    "regional_feature_separability/regional_mutual_information.csv",
    "regional_feature_combinations/aggregate_oof_metrics.csv",
    "regional_feature_combinations/feature_combination_summary.csv",
    "regional_feature_combinations/selected_feature_set_comparison.csv",
    "gcn_probability_comparison/regional_probability_metrics.csv",
]

sections = []

def add(text):
    sections.append(str(text))

add("SEISMOTWIN FINAL EVIDENCE EXTRACTION")
add("=" * 75)

for relative in TEXT_FILES:
    path = ROOT / relative
    add("\n\n" + "=" * 75)
    add(f"TEXT REPORT: {relative}")
    add("=" * 75)

    if not path.is_file():
        add("FILE MISSING")
        continue

    content = path.read_text(encoding="utf-8", errors="replace")
    add(content[:18000])

    if len(content) > 18000:
        add(f"\n[TRUNCATED: original report has {len(content)} characters]")

for relative in CSV_FILES:
    path = ROOT / relative
    add("\n\n" + "=" * 75)
    add(f"CSV: {relative}")
    add("=" * 75)

    if not path.is_file():
        add("FILE MISSING")
        continue

    try:
        df = pd.read_csv(path)

        add(f"Shape: {df.shape}")
        add(f"Columns: {list(df.columns)}")

        if len(df) <= 60:
            add(df.to_string(index=False))
        else:
            add(df.head(25).to_string(index=False))
            add("\n[Only first 25 rows shown]")

    except Exception as exc:
        add(f"READ ERROR: {repr(exc)}")

content = "\n".join(sections)
OUTPUT.write_text(content, encoding="utf-8")

print("Evidence extraction complete.")
print(f"Output: {OUTPUT}")
print(f"Characters: {len(content):,}")
print(f"Size: {OUTPUT.stat().st_size:,} bytes")
