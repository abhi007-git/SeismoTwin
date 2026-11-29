
"""
SEISMOTWIN — DAMAGE LABEL PROVENANCE AUDIT

Purpose:
1. Inspect the original This_study damage shapefiles.
2. Record shapefile fields, data types, and class distributions.
3. Search XML metadata for damage class definitions.
4. Inventory source files.
5. Generate reproducible provenance audit reports.

Important:
- Does NOT modify source data.
- Does NOT relabel damage_lev.
- Does NOT assume that classes 1–4 represent increasing severity.
- Does NOT require Fiona to be imported directly.
"""

from pathlib import Path
import re
import xml.etree.ElementTree as ET

import geopandas as gpd
import pandas as pd


# ============================================================
# 1. PROJECT PATHS
# ============================================================

ROOT = Path(r"C:\Projects\SeismoTwin")

DAMAGE_ROOT = (
    ROOT
    / "data"
    / "raw"
    / "2023Turkey_earthquake_data"
    / "2023Turkey_earthquake_data"
    / "Building_damage_data"
)

THIS_STUDY_DIR = DAMAGE_ROOT / "This_study"

OUTPUT_DIR = (
    ROOT
    / "experiments"
    / "damage_label_provenance"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


SHAPEFILES = {
    "Antakya": THIS_STUDY_DIR / "Global_GBA_Antakya.shp",
    "Jindires": THIS_STUDY_DIR / "Global_GBA_Jindires.shp",
    "Nurdagi": THIS_STUDY_DIR / "Global_GBA_Nurdagi.shp",
}


# Keywords used to search XML metadata.
KEYWORDS = [
    "damage_lev",
    "damage level",
    "damage_level",
    "damage class",
    "classification",
    "class",
    "threshold",
    "destroyed",
    "collapsed",
    "severe damage",
    "major damage",
    "moderate damage",
    "slight damage",
    "minor damage",
    "no damage",
    "undamaged",
    "methodology",
    "proxy map",
    "damage density",
    "damage grade",
    "damage assessment",
    "building damage",
    "field validation",
]


# ============================================================
# 2. REPORT STORAGE
# ============================================================

report_lines = []

field_inventory = []
class_count_records = []
metadata_records = []
file_inventory_records = []
region_summary_records = []


def log(message=""):
    """Print a message and add it to the text report."""

    print(message)
    report_lines.append(str(message))


def section(title):
    """Print a formatted section heading."""

    log()
    log("=" * 75)
    log(title)
    log("=" * 75)


# ============================================================
# 3. START AUDIT
# ============================================================

section("SEISMOTWIN DAMAGE LABEL PROVENANCE AUDIT")

log("Project root:")
log(ROOT)

log("\nDamage data directory:")
log(DAMAGE_ROOT)

log("\nThis_study directory:")
log(THIS_STUDY_DIR)


if not DAMAGE_ROOT.exists():
    raise FileNotFoundError(
        f"Damage data directory does not exist:\n{DAMAGE_ROOT}"
    )

if not THIS_STUDY_DIR.exists():
    raise FileNotFoundError(
        f"This_study directory does not exist:\n{THIS_STUDY_DIR}"
    )


# ============================================================
# 4. INSPECT ORIGINAL DAMAGE SHAPEFILES
# ============================================================

section("ORIGINAL THIS_STUDY SHAPEFILE INSPECTION")


for region, shp_path in SHAPEFILES.items():

    section(f"REGION: {region}")

    # --------------------------------------------------------
    # Check shapefile availability
    # --------------------------------------------------------

    if not shp_path.exists():

        log(f"WARNING: Shapefile not found: {shp_path}")

        region_summary_records.append({
            "region": region,
            "status": "MISSING",
            "feature_count": None,
            "crs": None,
            "damage_lev_unique_values": None,
            "damage_lev_missing": None,
        })

        continue

    log(f"Shapefile: {shp_path}")

    # --------------------------------------------------------
    # Read shapefile exactly once
    # --------------------------------------------------------

    try:

        gdf = gpd.read_file(shp_path)

    except Exception as exc:

        log("ERROR: Could not read shapefile.")
        log(str(exc))

        region_summary_records.append({
            "region": region,
            "status": f"READ ERROR: {exc}",
            "feature_count": None,
            "crs": None,
            "damage_lev_unique_values": None,
            "damage_lev_missing": None,
        })

        continue

    feature_count = len(gdf)
    crs = str(gdf.crs)

    geometry_column = gdf.geometry.name

    # GeoPandas field schema.
    schema = {
        column: str(dtype)
        for column, dtype in gdf.dtypes.items()
    }

    log(f"\nFeature count: {feature_count}")
    log(f"CRS: {crs}")
    log(f"Geometry column: {geometry_column}")

    log("\nColumns:")
    log(gdf.columns.tolist())

    log("\nField schema:")

    for column, dtype in schema.items():

        log(f"  {column}: {dtype}")

        if column == geometry_column:
            continue

        series = gdf[column]

        non_null = int(series.notna().sum())
        unique_count = int(series.nunique(dropna=True))

        sample_values = (
            series.dropna()
            .drop_duplicates()
            .head(20)
            .tolist()
        )

        field_inventory.append({
            "region": region,
            "field": column,
            "dtype": dtype,
            "non_null_count": non_null,
            "missing_count": int(series.isna().sum()),
            "unique_count": unique_count,
            "sample_values": repr(sample_values),
        })

    # --------------------------------------------------------
    # Inspect damage_lev
    # --------------------------------------------------------

    if "damage_lev" not in gdf.columns:

        log("\nWARNING: damage_lev field does not exist.")

        region_summary_records.append({
            "region": region,
            "status": "MISSING DAMAGE FIELD",
            "feature_count": feature_count,
            "crs": crs,
            "damage_lev_unique_values": None,
            "damage_lev_missing": None,
        })

        continue

    damage = gdf["damage_lev"]

    unique_values = sorted(
        damage.dropna().unique().tolist()
    )

    missing_count = int(damage.isna().sum())

    log("\nUnique damage_lev values:")
    log(unique_values)

    log("\nMissing damage_lev values:")
    log(missing_count)

    log("\nDamage label distribution:")

    counts = (
        damage.value_counts(dropna=False)
        .sort_index()
    )

    log(counts.to_string())

    log("\nDamage label percentages:")

    percentages = (
        damage.value_counts(normalize=True, dropna=False)
        .sort_index() * 100
    )

    log(percentages.round(3).to_string())

    log("\nDamage label descriptive statistics:")

    log(damage.describe().to_string())

    # Save class distributions.
    for label, count in counts.items():

        class_count_records.append({
            "region": region,
            "damage_lev": label,
            "count": int(count),
            "percentage": (
                float(count) / feature_count * 100
                if feature_count > 0
                else 0
            ),
        })

    # --------------------------------------------------------
    # Geometry information
    # --------------------------------------------------------

    log("\nGeometry type distribution:")

    geometry_counts = (
        gdf.geometry.geom_type
        .value_counts(dropna=False)
    )

    log(geometry_counts.to_string())

    log("\nInvalid geometries:")

    try:

        invalid_count = int(
            (~gdf.geometry.is_valid).sum()
        )

        log(invalid_count)

    except Exception as exc:

        invalid_count = None
        log(f"Could not check geometry validity: {exc}")

    region_summary_records.append({
        "region": region,
        "status": "SUCCESS",
        "feature_count": feature_count,
        "crs": crs,
        "damage_lev_unique_values": repr(unique_values),
        "damage_lev_missing": missing_count,
        "invalid_geometry_count": invalid_count,
    })


# ============================================================
# 5. SEARCH ALL XML METADATA
# ============================================================

section("XML METADATA SEARCH")

xml_files = sorted(
    DAMAGE_ROOT.rglob("*.xml")
)

log(f"XML files discovered: {len(xml_files)}")


for xml_path in xml_files:

    try:

        raw_text = xml_path.read_text(
            encoding="utf-8",
            errors="ignore"
        )

        # Extract readable XML text.
        try:

            xml_root = ET.fromstring(raw_text)

            parsed_text = " ".join(
                text.strip()
                for text in xml_root.itertext()
                if text and text.strip()
            )

        except ET.ParseError:

            parsed_text = raw_text

        searchable_text = (
            raw_text + "\n" + parsed_text
        )

        # Search each keyword.
        for keyword in KEYWORDS:

            pattern = re.compile(
                re.escape(keyword),
                flags=re.IGNORECASE
            )

            matches = list(
                pattern.finditer(searchable_text)
            )

            for match in matches:

                start = max(
                    0,
                    match.start() - 250
                )

                end = min(
                    len(searchable_text),
                    match.end() + 500
                )

                context = searchable_text[start:end]

                context = re.sub(
                    r"\s+",
                    " ",
                    context
                ).strip()

                metadata_records.append({
                    "file": str(xml_path),
                    "keyword": keyword,
                    "context": context,
                })

    except Exception as exc:

        log(f"Could not inspect XML: {xml_path}")
        log(str(exc))


metadata_df = pd.DataFrame(metadata_records)

log(f"\nTotal metadata keyword matches: {len(metadata_df)}")


if not metadata_df.empty:

    log("\nMetadata matches grouped by file and keyword:")

    grouped = (
        metadata_df.groupby(["file", "keyword"])
        .size()
        .reset_index(name="match_count")
    )

    log(grouped.to_string(index=False))

    log("\nFirst 40 metadata matches:")

    for _, row in metadata_df.head(40).iterrows():

        log("\nFILE:")
        log(row["file"])

        log("KEYWORD:")
        log(row["keyword"])

        log("CONTEXT:")
        log(row["context"])

else:

    log("\nNo matching keywords were found in XML metadata.")


# ============================================================
# 6. INVENTORY ALL THIS_STUDY FILES
# ============================================================

section("THIS_STUDY SOURCE FILE INVENTORY")

for path in sorted(THIS_STUDY_DIR.rglob("*")):

    if not path.is_file():
        continue

    file_inventory_records.append({
        "file": str(path),
        "filename": path.name,
        "extension": path.suffix.lower(),
        "size_bytes": path.stat().st_size,
    })


file_inventory_df = pd.DataFrame(
    file_inventory_records
)

if not file_inventory_df.empty:

    log(
        file_inventory_df.to_string(index=False)
    )

else:

    log("No files found.")


# ============================================================
# 7. CREATE DATAFRAMES
# ============================================================

field_inventory_df = pd.DataFrame(
    field_inventory
)

class_counts_df = pd.DataFrame(
    class_count_records
)

region_summary_df = pd.DataFrame(
    region_summary_records
)


# ============================================================
# 8. SAVE AUDIT OUTPUTS
# ============================================================

section("SAVING AUDIT OUTPUTS")


outputs = {
    "shapefile_field_inventory.csv": field_inventory_df,
    "damage_lev_class_counts.csv": class_counts_df,
    "metadata_keyword_hits.csv": metadata_df,
    "this_study_file_inventory.csv": file_inventory_df,
    "region_shapefile_summary.csv": region_summary_df,
}


for filename, dataframe in outputs.items():

    output_path = OUTPUT_DIR / filename

    dataframe.to_csv(
        output_path,
        index=False
    )

    log(f"Saved: {output_path}")


# Save complete text report.
report_path = (
    OUTPUT_DIR
    / "damage_label_provenance_report.txt"
)

report_path.write_text(
    "\n".join(report_lines),
    encoding="utf-8"
)

log(f"\nSaved complete report: {report_path}")


# ============================================================
# 9. FINAL SUMMARY
# ============================================================

section("PROVENANCE AUDIT COMPLETED")

log(f"Regions configured: {len(SHAPEFILES)}")
log(f"Regions successfully inspected: {sum(r['status'] == 'SUCCESS' for r in region_summary_records)}")
log(f"XML files inspected: {len(xml_files)}")
log(f"Metadata keyword matches: {len(metadata_df)}")
log(f"Shapefile fields recorded: {len(field_inventory_df)}")

log("\nOutput directory:")
log(OUTPUT_DIR)

log("\nGenerated files:")

for path in sorted(OUTPUT_DIR.iterdir()):

    if path.is_file():
        log(f"  {path.name}")

log("\nIMPORTANT:")
log("No damage labels were changed.")
log("No severity mapping was assumed.")
log("The original source shapefiles remain untouched.")

print("\nAUDIT FINISHED.")
