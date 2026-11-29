
from pathlib import Path
import geopandas as gpd

ROOT = Path(
    r"C:\Projects\SeismoTwin\data\raw\2023Turkey_earthquake_data"
    r"\2023Turkey_earthquake_data\Building_damage_data"
)

DATASETS = {
    "This_study_Antakya": ROOT / "This_study" / "Global_GBA_Antakya.shp",
    "This_study_Jindires": ROOT / "This_study" / "Global_GBA_Jindires.shp",
    "This_study_Nurdagi": ROOT / "This_study" / "Global_GBA_Nurdagi.shp",
    "Visual_Antakya": ROOT / "Visual_interpretation" / "Antakya_damage.shp",
    "Visual_Jindires": ROOT / "Visual_interpretation" / "Jindires_damage.shp",
    "Visual_Nurdagi": ROOT / "Visual_interpretation" / "Nurdagi_damage.shp",
}

for name, path in DATASETS.items():
    print("\n" + "=" * 75)
    print(name)
    print("=" * 75)

    if not path.exists():
        print("FILE NOT FOUND:", path)
        continue

    gdf = gpd.read_file(path)

    print("\nShape:", gdf.shape)
    print("\nColumns:")
    print(gdf.columns.tolist())

    print("\nData types:")
    print(gdf.dtypes)

    print("\nFirst 5 records:")
    print(gdf.drop(columns="geometry").head().to_string(index=False))

    print("\nMissing values:")
    print(gdf.drop(columns="geometry").isna().sum().to_string())

    if "damage_lev" in gdf.columns:
        print("\nDAMAGE LEVEL COUNTS:")
        print(gdf["damage_lev"].value_counts(dropna=False).sort_index())

    if "Join_Count" in gdf.columns:
        print("\nJOIN COUNT DISTRIBUTION:")
        print(gdf["Join_Count"].value_counts(dropna=False).sort_index())

    print("\nGeometry types:")
    print(gdf.geom_type.value_counts().to_string())

print("\n" + "=" * 75)
print("INSPECTION COMPLETE")
print("=" * 75)
