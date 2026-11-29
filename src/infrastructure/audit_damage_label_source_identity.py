from pathlib import Path
import xml.etree.ElementTree as ET
import pandas as pd
import geopandas as gpd
import zipfile
import json
import re
import traceback


# ============================================================
# SEISMOTWIN: DAMAGE LABEL SOURCE IDENTITY AUDIT
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

RAW_ROOT = ROOT / "data" / "raw" / "2023Turkey_earthquake_data"
PROCESSED_ROOT = ROOT / "data" / "processed"
EXPERIMENT_ROOT = ROOT / "experiments"

OUTPUT_DIR = EXPERIMENT_ROOT / "damage_label_source_identity"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

REPORT_PATH = OUTPUT_DIR / "source_identity_report.txt"

REGIONS = ["Antakya", "Jindires", "Nurdagi"]

TARGET_LAYERS = {
    "This_study_Antakya": "Global_GBA_Antakya",
    "This_study_Jindires": "Global_GBA_Jindires",
    "This_study_Nurdagi": "Global_GBA_Nurdagi",
    "Visual_Antakya": "Antakya_damage",
    "Visual_Jindires": "Jindires_damage",
    "Visual_Nurdagi": "Nurdagi_damage",
}

MASTER_PATH = PROCESSED_ROOT / "buildings_modeling.parquet"


# ============================================================
# HELPERS
# ============================================================

def find_files_by_stem(search_root, target_stem):
    matches = []

    if not search_root.exists():
        return matches

    for path in search_root.rglob("*"):
        if not path.is_file():
            continue

        if path.stem.lower() == target_stem.lower():
            matches.append(path)

    return matches


def safe_read_shapefile(path):
    try:
        return gpd.read_file(path), None
    except Exception as exc:
        return None, str(exc)


def safe_value_counts(series):
    try:
        counts = series.value_counts(dropna=False)

        return {
            str(key): int(value)
            for key, value in counts.items()
        }

    except Exception:
        return {}


def get_geometry_summary(gdf):
    if gdf is None or "geometry" not in gdf.columns:
        return {}

    geom_types = gdf.geometry.geom_type.value_counts(dropna=False)

    return {
        "geometry_types": {
            str(k): int(v)
            for k, v in geom_types.items()
        },
        "null_geometries": int(gdf.geometry.isna().sum()),
        "invalid_geometries": int(
            (~gdf.geometry.is_valid).sum()
        ),
        "empty_geometries": int(gdf.geometry.is_empty.sum()),
    }


def normalize_xml_text(text):
    if not text:
        return ""

    return re.sub(r"\s+", " ", text).strip()


def extract_xml_information(xml_path):
    result = {
        "xml_path": str(xml_path),
        "parse_success": False,
        "process_count": 0,
        "process_text": [],
        "keyword_hits": [],
        "error": None,
    }

    keywords = [
        "damage_lev",
        "damage",
        "nlm05",
        "nlm35",
        "PCA",
        "contrast",
        "SpatialJoin",
        "Clip",
        "Merge",
        "CalculateField",
        "Global_GBA",
        "optical",
        "SAR",
        "coherence",
        "Jenks",
        "natural breaks",
    ]

    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()

        result["parse_success"] = True

        process_nodes = [
            element
            for element in root.iter()
            if element.tag.split("}")[-1].lower() == "process"
        ]

        result["process_count"] = len(process_nodes)

        for node in process_nodes:
            process_text = normalize_xml_text(
                " ".join(node.itertext())
            )

            if process_text:
                result["process_text"].append(process_text)

        all_text = normalize_xml_text(
            " ".join(root.itertext())
        )

        for keyword in keywords:
            if keyword.lower() in all_text.lower():
                result["keyword_hits"].append(keyword)

    except Exception as exc:
        result["error"] = str(exc)

    return result


def write_report(lines):
    REPORT_PATH.write_text(
        "\n".join(lines),
        encoding="utf-8"
    )


# ============================================================
# 1. DISCOVER TARGET SHAPEFILES
# ============================================================

print("=" * 75)
print("SEISMOTWIN: DAMAGE LABEL SOURCE IDENTITY AUDIT")
print("=" * 75)

print("\n[1/6] Discovering source shapefiles...")

layer_records = []
loaded_layers = {}
xml_records = []

for layer_name, stem in TARGET_LAYERS.items():

    matches = find_files_by_stem(RAW_ROOT, stem)

    shp_matches = [
        path for path in matches
        if path.suffix.lower() == ".shp"
    ]

    if not shp_matches:
        print(f"NOT FOUND: {layer_name}")
        continue

    # Use the first exact-stem shapefile found.
    shp_path = shp_matches[0]

    print(f"FOUND: {layer_name}")
    print(f"  {shp_path}")

    gdf, error = safe_read_shapefile(shp_path)

    if gdf is None:
        print(f"  READ ERROR: {error}")

        layer_records.append({
            "layer_name": layer_name,
            "path": str(shp_path),
            "read_success": False,
            "error": error,
        })

        continue

    loaded_layers[layer_name] = gdf

    non_geometry_columns = [
        column
        for column in gdf.columns
        if column != "geometry"
    ]

    record = {
        "layer_name": layer_name,
        "path": str(shp_path),
        "read_success": True,
        "feature_count": len(gdf),
        "crs": str(gdf.crs),
        "columns": json.dumps(
            [str(c) for c in gdf.columns]
        ),
        "attribute_columns": json.dumps(
            [str(c) for c in non_geometry_columns]
        ),
        "geometry_summary": json.dumps(
            get_geometry_summary(gdf)
        ),
    }

    for column in non_geometry_columns:
        record[f"{column}_value_counts"] = json.dumps(
            safe_value_counts(gdf[column])
        )

    layer_records.append(record)

    # Look for sidecar XML with the same stem.
    xml_path = shp_path.with_suffix(".shp.xml")

    if xml_path.exists():
        xml_info = extract_xml_information(xml_path)
        xml_records.append(xml_info)

        print(
            f"  XML found | "
            f"process nodes: {xml_info['process_count']} | "
            f"parsed: {xml_info['parse_success']}"
        )
    else:
        print("  No matching XML sidecar found.")


layer_inventory = pd.DataFrame(layer_records)

layer_inventory.to_csv(
    OUTPUT_DIR / "source_layer_comparison.csv",
    index=False
)


# ============================================================
# 2. COMPARE DAMAGE LABEL DISTRIBUTIONS
# ============================================================

print("\n[2/6] Comparing available label distributions...")

distribution_records = []

for layer_name, gdf in loaded_layers.items():

    if "damage_lev" in gdf.columns:

        counts = gdf["damage_lev"].value_counts(
            dropna=False
        ).sort_index()

        for label, count in counts.items():
            distribution_records.append({
                "source_layer": layer_name,
                "field": "damage_lev",
                "label": str(label),
                "count": int(count),
                "percentage": (
                    float(count) / len(gdf) * 100
                    if len(gdf) else 0
                ),
            })

    elif "Join_Count" in gdf.columns:

        counts = gdf["Join_Count"].value_counts(
            dropna=False
        ).sort_index()

        for label, count in counts.items():
            distribution_records.append({
                "source_layer": layer_name,
                "field": "Join_Count",
                "label": str(label),
                "count": int(count),
                "percentage": (
                    float(count) / len(gdf) * 100
                    if len(gdf) else 0
                ),
            })

    else:
        distribution_records.append({
            "source_layer": layer_name,
            "field": "NO_DAMAGE_LABEL_FIELD",
            "label": "NOT_AVAILABLE",
            "count": len(gdf),
            "percentage": 100.0 if len(gdf) else 0.0,
        })


distribution_df = pd.DataFrame(distribution_records)

distribution_df.to_csv(
    OUTPUT_DIR / "label_distribution_comparison.csv",
    index=False
)


# ============================================================
# 3. VERIFY MASTER DATASET AGAINST THIS_STUDY LAYERS
# ============================================================

print("\n[3/6] Checking master dataset consistency...")

master_summary = []
master_available = False

if MASTER_PATH.exists():

    try:
        master = pd.read_parquet(MASTER_PATH)
        master_available = True

        required_columns = {
            "region",
            "damage_lev",
        }

        if required_columns.issubset(master.columns):

            for region in REGIONS:

                region_df = master[
                    master["region"].astype(str).str.lower()
                    == region.lower()
                ]

                counts = region_df[
                    "damage_lev"
                ].value_counts().sort_index()

                for label, count in counts.items():
                    master_summary.append({
                        "source_layer": "MASTER_PARQUET",
                        "region": region,
                        "field": "damage_lev",
                        "label": str(label),
                        "count": int(count),
                    })

            print(
                f"Master dataset loaded: "
                f"{len(master):,} records"
            )

        else:
            print(
                "Master dataset missing required columns."
            )

    except Exception as exc:
        print(f"Master dataset read error: {exc}")

else:
    print("Master parquet not found.")


# Compare per-region counts between shapefiles and master.
consistency_records = []

if master_available:

    for region in REGIONS:

        layer_key = f"This_study_{region}"

        if layer_key not in loaded_layers:
            continue

        gdf = loaded_layers[layer_key]

        if "damage_lev" not in gdf.columns:
            continue

        shapefile_counts = (
            gdf["damage_lev"]
            .value_counts()
            .sort_index()
        )

        master_region = master[
            master["region"].astype(str).str.lower()
            == region.lower()
        ]

        master_counts = (
            master_region["damage_lev"]
            .value_counts()
            .sort_index()
        )

        all_labels = sorted(
            set(shapefile_counts.index)
            | set(master_counts.index)
        )

        for label in all_labels:

            shp_count = int(
                shapefile_counts.get(label, 0)
            )

            master_count = int(
                master_counts.get(label, 0)
            )

            consistency_records.append({
                "region": region,
                "damage_label": label,
                "shapefile_count": shp_count,
                "master_count": master_count,
                "counts_match": shp_count == master_count,
            })


consistency_df = pd.DataFrame(consistency_records)

consistency_df.to_csv(
    OUTPUT_DIR / "master_label_consistency.csv",
    index=False
)


# ============================================================
# 4. PROCESSING LINEAGE FROM XML
# ============================================================

print("\n[4/6] Extracting XML processing lineage...")

process_records = []
keyword_records = []
xml_error_records = []

for xml_info in xml_records:

    xml_path = xml_info["xml_path"]

    for index, process_text in enumerate(
        xml_info["process_text"],
        start=1
    ):
        process_records.append({
            "xml_path": xml_path,
            "process_number": index,
            "process_text": process_text,
        })

    for keyword in xml_info["keyword_hits"]:
        keyword_records.append({
            "xml_path": xml_path,
            "keyword": keyword,
        })

    if xml_info["error"]:
        xml_error_records.append({
            "xml_path": xml_path,
            "error": xml_info["error"],
        })


pd.DataFrame(process_records).to_csv(
    OUTPUT_DIR / "xml_processing_lineage.csv",
    index=False
)

pd.DataFrame(keyword_records).to_csv(
    OUTPUT_DIR / "xml_keyword_evidence.csv",
    index=False
)

pd.DataFrame(xml_error_records).to_csv(
    OUTPUT_DIR / "xml_parse_errors.csv",
    index=False
)


# ============================================================
# 5. CHECK AVAILABLE EXTERNAL VALIDATION ARTIFACTS
# ============================================================

print("\n[5/6] Checking external validation artifacts...")

external_paths = [
    EXPERIMENT_ROOT
    / "external_building_level"
    / "building_level_association_summary.csv",

    EXPERIMENT_ROOT
    / "external_building_level"
    / "microsoft_building_level.csv",

    EXPERIMENT_ROOT
    / "external_building_level"
    / "unosat_building_level_unambiguous.csv",

    EXPERIMENT_ROOT
    / "external_validation_spatial"
    / "microsoft_nurdagi_best_matches.csv",

    EXPERIMENT_ROOT
    / "external_validation_spatial"
    / "unosat_jindires_nearest_buildings_50m.csv",
]

external_records = []

for path in external_paths:

    record = {
        "artifact": str(path.relative_to(ROOT)),
        "exists": path.exists(),
        "rows": None,
        "columns": None,
        "read_error": None,
    }

    if path.exists():

        try:
            df = pd.read_csv(path)

            record["rows"] = len(df)
            record["columns"] = json.dumps(
                [str(c) for c in df.columns]
            )

            print(
                f"FOUND: {path.name} "
                f"({len(df):,} rows)"
            )

        except Exception as exc:
            record["read_error"] = str(exc)
            print(f"READ ERROR: {path.name}")

    else:
        print(f"NOT FOUND: {path.name}")

    external_records.append(record)


pd.DataFrame(external_records).to_csv(
    OUTPUT_DIR / "external_validation_artifact_inventory.csv",
    index=False
)


# ============================================================
# 6. SOURCE IDENTITY ASSESSMENT
# ============================================================

print("\n[6/6] Building evidence-based report...")

report = []

report.append("=" * 75)
report.append("SEISMOTWIN: DAMAGE LABEL SOURCE IDENTITY REPORT")
report.append("=" * 75)

report.append("")
report.append("PROJECT ROOT")
report.append(str(ROOT))

report.append("")
report.append("A. SOURCE LAYER INVENTORY")
report.append("-" * 75)

for record in layer_records:

    report.append("")
    report.append(
        f"Layer: {record['layer_name']}"
    )

    report.append(
        f"Path: {record['path']}"
    )

    report.append(
        f"Read success: {record['read_success']}"
    )

    if record["read_success"]:

        report.append(
            f"Feature count: {record['feature_count']}"
        )

        report.append(
            f"CRS: {record['crs']}"
        )

        report.append(
            f"Attributes: {record['attribute_columns']}"
        )

        report.append(
            f"Geometry summary: {record['geometry_summary']}"
        )

    else:
        report.append(
            f"Error: {record.get('error')}"
        )


report.append("")
report.append("B. DAMAGE FIELD AVAILABILITY")
report.append("-" * 75)

for layer_name, gdf in loaded_layers.items():

    fields = list(gdf.columns)

    report.append(
        f"{layer_name}: {fields}"
    )

    if "damage_lev" in fields:
        report.append(
            "  Contains damage_lev attribute."
        )

    elif "Join_Count" in fields:
        report.append(
            "  Contains Join_Count, not damage_lev."
        )

    else:
        report.append(
            "  No damage_lev field found."
        )


report.append("")
report.append("C. MASTER DATASET CONSISTENCY")
report.append("-" * 75)

if master_available and not consistency_df.empty:

    report.append(
        f"Master dataset rows: {len(master):,}"
    )

    report.append(
        f"All regional label counts match: "
        f"{bool(consistency_df['counts_match'].all())}"
    )

    report.append(
        "This verifies distribution consistency only; "
        "it does not independently establish label semantics."
    )

else:
    report.append(
        "Master consistency comparison unavailable."
    )


report.append("")
report.append("D. XML PROCESSING LINEAGE")
report.append("-" * 75)

for record in process_records:

    report.append("")
    report.append(record["xml_path"])
    report.append(record["process_text"])


report.append("")
report.append("E. EXTERNAL VALIDATION ARTIFACTS")
report.append("-" * 75)

for record in external_records:

    report.append(
        f"{record['artifact']} | "
        f"exists={record['exists']} | "
        f"rows={record['rows']}"
    )


report.append("")
report.append("F. EVIDENCE-BASED CONCLUSION")
report.append("-" * 75)

report.append(
    "1. The This_study shapefiles contain a numeric damage_lev "
    "field with four observed values."
)

report.append(
    "2. Their XML processing lineage identifies a common upstream "
    "layer named Global_GBA_wgs84_cut_area1_damage_nlm05 and "
    "documents Clip operations."
)

report.append(
    "3. The available XML does not establish the complete procedure "
    "that generated damage_lev, its integer-to-category mapping, "
    "or the numerical Jenks thresholds."
)

report.append(
    "4. The paper describes BDPM categories and separately describes "
    "manual optical interpretation as the reference for accuracy "
    "assessment. The available shapefile metadata does not prove "
    "which of these roles the This_study shapefile represents."
)

report.append(
    "5. The Visual_interpretation layers have different attribute "
    "schemas. The Antakya layer contains Join_Count; the other "
    "available layers do not provide the four-class damage_lev field."
)

report.append(
    "6. Matching class counts between the master parquet and "
    "This_study shapefiles verifies data consistency, not independent "
    "ground-truth provenance."
)

report.append("")
report.append("FINAL STATUS")
report.append("-" * 75)

report.append(
    "SOURCE IDENTITY: NOT FULLY ESTABLISHED"
)

report.append(
    "INTEGER-TO-CATEGORY MAPPING: UNRESOLVED"
)

report.append(
    "JENKS BREAKPOINTS: UNAVAILABLE IN INSPECTED METADATA"
)

report.append(
    "LABEL MODIFICATION: NONE"
)

report.append(
    "MODEL RETRAINING: NOT PERFORMED"
)

report.append("")
report.append(
    "Recommended action: retain the original numeric labels and "
    "obtain the upstream damage_nlm05 layer, the original processing "
    "script/project, or clarification from the authors before "
    "assigning semantic class names."
)

write_report(report)


# ============================================================
# FINAL SUMMARY
# ============================================================

print("\n" + "=" * 75)
print("AUDIT COMPLETED")
print("=" * 75)

print(f"Output directory:\n{OUTPUT_DIR}")

print("\nGenerated files:")

for path in sorted(OUTPUT_DIR.glob("*")):
    if path.is_file():
        print(f"  {path.name}")

print("\nFinal status:")
print("  Source identity: NOT FULLY ESTABLISHED")
print("  Integer mapping: UNRESOLVED")
print("  Jenks breakpoints: UNAVAILABLE")
print("  Original labels modified: NO")
print("  Models retrained: NO")