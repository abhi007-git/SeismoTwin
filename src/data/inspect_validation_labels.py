
from pathlib import Path

import geopandas as gpd
import pandas as pd

# =========================================================
# 1. PATHS
# =========================================================

ROOT = Path(r"C:\Projects\SeismoTwin")

DATA_ROOT = (
    ROOT
    / "data"
    / "raw"
    / "2023Turkey_earthquake_data"
    / "2023Turkey_earthquake_data"
    / "Building_damage_data"
    / "Visual_interpretation"
)

OUTPUT_DIR = ROOT / "data" / "processed"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FILES = {
    "Antakya": "Antakya_damage.shp",
    "Jindires": "Jindires_damage.shp",
    "Nurdagi": "Nurdagi_damage.shp",
}

# =========================================================
# 2. INSPECTION
# =========================================================

print("\n" + "=" * 70)
print("SEISMOTWIN - INDEPENDENT VALIDATION LABEL INSPECTION")
print("=" * 70)

report_lines = []

all_schemas = []

for region, filename in FILES.items():

    path = DATA_ROOT / filename

    print("\n" + "-" * 70)
    print(f"REGION: {region}")
    print("-" * 70)

    if not path.exists():
        raise FileNotFoundError(
            f"File not found: {path}"
        )

    gdf = gpd.read_file(path)

    print(f"File: {filename}")
    print(f"Records: {len(gdf):,}")
    print(f"CRS: {gdf.crs}")
    print(f"Columns: {list(gdf.columns)}")

    print("\nColumn data types:")
    print(gdf.dtypes.to_string())

    print("\nMissing values:")
    print(gdf.isna().sum().to_string())

    print("\nGeometry types:")
    print(gdf.geometry.geom_type.value_counts().to_string())

    print("\nInvalid geometries:")
    print((~gdf.geometry.is_valid).sum())

    print("\nEmpty geometries:")
    print(gdf.geometry.is_empty.sum())

    print("\nBounds:")
    print(gdf.total_bounds)

    report_lines.append(
        f"\nREGION: {region}\n"
        f"Records: {len(gdf)}\n"
        f"CRS: {gdf.crs}\n"
        f"Columns: {list(gdf.columns)}\n"
    )

    # Examine non-geometry attributes.
    for column in gdf.columns:

        if column == gdf.geometry.name:
            continue

        series = gdf[column]

        unique_count = series.nunique(dropna=True)

        print(
            f"\nColumn: {column} "
            f"| Unique values: {unique_count}"
        )

        # Display category frequencies for fields
        # with manageable numbers of unique values.
        if unique_count <= 30:

            print(
                series.value_counts(
                    dropna=False
                ).to_string()
            )

        # Preserve field-level metadata.
        all_schemas.append({
            "region": region,
            "column": column,
            "dtype": str(series.dtype),
            "unique_values": unique_count,
            "missing_values": int(series.isna().sum()),
        })

    print("\nFirst five records:")
    print(
        gdf.drop(
            columns=[gdf.geometry.name]
        ).head().to_string(index=False)
    )

# =========================================================
# 3. SAVE SCHEMA REPORT
# =========================================================

schema_df = pd.DataFrame(all_schemas)

schema_output = (
    OUTPUT_DIR / "validation_label_schema.csv"
)

schema_df.to_csv(
    schema_output,
    index=False,
)

text_output = (
    OUTPUT_DIR / "validation_label_inspection.txt"
)

with open(
    text_output,
    "w",
    encoding="utf-8",
) as file:

    file.write(
        "SEISMOTWIN - VALIDATION LABEL INSPECTION\n"
    )

    file.write("=" * 70 + "\n")

    for line in report_lines:
        file.write(line)

# =========================================================
# 4. COMPLETION
# =========================================================

print("\n" + "=" * 70)
print("VALIDATION LABEL INSPECTION COMPLETED")
print("=" * 70)

print("\nSaved:")
print(schema_output)
print(text_output)

print("\nNo original dataset was modified.")
