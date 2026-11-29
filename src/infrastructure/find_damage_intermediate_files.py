
from pathlib import Path
import pandas as pd

ROOT = Path(r"C:\Projects\SeismoTwin")

DATA_ROOT = (
    ROOT
    / "data"
    / "raw"
    / "2023Turkey_earthquake_data"
)

OUTPUT_DIR = ROOT / "experiments" / "damage_label_provenance"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

SEARCH_TERMS = [
    "Global_GBA_wgs84_cut_area1_damage_nlm05",
    "All_2023Turkey_ds_his_cd_05std_nlm35_result_cut_1m",
    "damage_Ant4_PCA",
    "damage_Ant3_PCA",
    "damage_Ant2_PCA",
    "contrast_Antakya",
    "contrast_Jindires_area",
    "cut_area_Nurdagi",
    "nlm05",
    "nlm35",
]

EXTENSIONS = {
    ".shp", ".shx", ".dbf", ".prj", ".cpg",
    ".tif", ".tiff", ".img", ".gpkg",
    ".csv", ".parquet", ".xlsx", ".xls",
    ".gdb", ".xml", ".lyr", ".lyrx",
    ".zip", ".kmz", ".kml",
}

print("=" * 90)
print("SEISMOTWIN: INTERMEDIATE DAMAGE DATASET DISCOVERY")
print("=" * 90)

print(f"Search root: {DATA_ROOT}")

if not DATA_ROOT.exists():
    raise FileNotFoundError(DATA_ROOT)

all_files = [
    path for path in DATA_ROOT.rglob("*")
    if path.is_file()
]

print(f"Total files scanned: {len(all_files):,}")

records = []

for term in SEARCH_TERMS:

    matches = [
        path for path in all_files
        if term.lower() in path.name.lower()
    ]

    print("\n" + "-" * 80)
    print(f"SEARCH TERM: {term}")
    print(f"Matches: {len(matches)}")

    if matches:
        for path in matches:

            relative = str(path.relative_to(DATA_ROOT))

            print(f"  {relative}")

            records.append({
                "search_term": term,
                "filename": path.name,
                "extension": path.suffix.lower(),
                "relative_path": relative,
                "full_path": str(path),
                "size_bytes": path.stat().st_size,
            })

    else:
        print("  No matching files found.")

# Also inventory potentially useful GIS files.
gis_files = [
    path for path in all_files
    if path.suffix.lower() in EXTENSIONS
]

print("\n" + "=" * 90)
print("GIS / DATA FILE INVENTORY")
print("=" * 90)
print(f"Potentially relevant files: {len(gis_files):,}")

df = pd.DataFrame(records)

output_path = OUTPUT_DIR / "intermediate_dataset_discovery.csv"

df.to_csv(
    output_path,
    index=False,
    encoding="utf-8-sig",
)

gis_inventory = pd.DataFrame([
    {
        "filename": path.name,
        "extension": path.suffix.lower(),
        "relative_path": str(path.relative_to(DATA_ROOT)),
        "size_bytes": path.stat().st_size,
    }
    for path in gis_files
])

gis_output = OUTPUT_DIR / "gis_data_file_inventory.csv"

gis_inventory.to_csv(
    gis_output,
    index=False,
    encoding="utf-8-sig",
)

print(f"\nSaved matching files: {output_path}")
print(f"Saved GIS inventory: {gis_output}")

print("\n" + "=" * 90)
print("DISCOVERY COMPLETED")
print("=" * 90)
