
from pathlib import Path

import geopandas as gpd

ROOT = Path(
    r"C:\Projects\SeismoTwin\data\raw\2023Turkey_earthquake_data\2023Turkey_earthquake_data\Building_damage_data"
)


REGIONS = {
    "Antakya": (
        "This_study/Global_GBA_Antakya.shp",
        "Visual_interpretation/Antakya_damage.shp",
    ),

    "Jindires": (
        "This_study/Global_GBA_Jindires.shp",
        "Visual_interpretation/Jindires_damage.shp",
    ),

    "Nurdagi": (
        "This_study/Global_GBA_Nurdagi.shp",
        "Visual_interpretation/Nurdagi_damage.shp",
    ),
}

# UTM zone 37N is suitable for these study regions.
PROJECTED_CRS = "EPSG:32637"


def inspect_matching(region, base_file, auxiliary_file):
    print("\n" + "=" * 70)
    print("REGION:", region)
    print("=" * 70)

    base = gpd.read_file(ROOT / base_file)
    auxiliary = gpd.read_file(ROOT / auxiliary_file)

    # Remove unusable geometries.
    base = base[
        base.geometry.notna()
        & ~base.geometry.is_empty
    ].copy()

    auxiliary = auxiliary[
        auxiliary.geometry.notna()
        & ~auxiliary.geometry.is_empty
    ].copy()

    # Project to metres for meaningful area calculations.
    base = base.to_crs(PROJECTED_CRS)
    auxiliary = auxiliary.to_crs(PROJECTED_CRS)

    # Retain only useful auxiliary attributes.
    useful_columns = ["geometry"]

    for column in ["source", "height", "var", "region", "Join_Count"]:
        if column in auxiliary.columns:
            useful_columns.append(column)

    auxiliary = auxiliary[useful_columns].copy()

    # Find intersecting building polygons.
    joined = gpd.sjoin(
        base,
        auxiliary,
        how="inner",
        predicate="intersects",
    )

    base_areas = base.geometry.area
    auxiliary_areas = auxiliary.geometry.area

    overlap_ratios = []
    exact_matches = 0

    for base_idx, aux_idx in zip(
        joined.index,
        joined["index_right"]
    ):
        geom_a = base.loc[base_idx].geometry
        geom_b = auxiliary.loc[aux_idx].geometry

        intersection_area = geom_a.intersection(geom_b).area

        denominator = min(
            base_areas.loc[base_idx],
            auxiliary_areas.loc[aux_idx],
        )

        ratio = (
            intersection_area / denominator
            if denominator > 0
            else 0
        )

        overlap_ratios.append(ratio)

        if geom_a.equals(geom_b):
            exact_matches += 1

    joined["overlap_ratio"] = overlap_ratios

    matched_buildings = joined.index.nunique()

    multiple_matches = (
        joined.groupby(level=0).size() > 1
    ).sum()

    strong_matches = (
        joined[joined["overlap_ratio"] >= 0.80]
        .index.nunique()
    )

    print("GBA buildings:", len(base))
    print("Auxiliary records:", len(auxiliary))
    print("Buildings with intersection:", matched_buildings)
    print("Buildings with >=80% overlap:", strong_matches)
    print("Exact geometry matches:", exact_matches)
    print("Buildings with multiple matches:", multiple_matches)

    print("\nOverlap ratio statistics:")
    print(
        joined["overlap_ratio"].describe().round(3)
        if len(joined)
        else "No intersecting geometries."
    )

    if "height" in joined.columns:
        print("\nMatched height records:")
        print(joined["height"].describe().round(3))

    if "var" in joined.columns:
        print("\nMatched variance records:")
        print(joined["var"].describe().round(3))


if __name__ == "__main__":
    for region, files in REGIONS.items():
        inspect_matching(region, files[0], files[1])

    print("\nSPATIAL MATCHING CHECK COMPLETED")
from pathlib import Path

import geopandas as gpd

ROOT = Path(
    r"C:\Projects\SeismoTwin\data\raw\2023Turkey_earthquake_data"
)

REGIONS = {
    "Antakya": (
        "Global_GBA_Antakya.shp",
        "Antakya_damage.shp",
    ),
    "Jindires": (
        "Global_GBA_Jindires.shp",
        "Jindires_damage.shp",
    ),
    "Nurdagi": (
        "Global_GBA_Nurdagi.shp",
        "Nurdagi_damage.shp",
    ),
}

# UTM zone 37N is suitable for these study regions.
PROJECTED_CRS = "EPSG:32637"


def inspect_matching(region, base_file, auxiliary_file):
    print("\n" + "=" * 70)
    print("REGION:", region)
    print("=" * 70)

    base = gpd.read_file(ROOT / base_file)
    auxiliary = gpd.read_file(ROOT / auxiliary_file)

    # Remove unusable geometries.
    base = base[
        base.geometry.notna()
        & ~base.geometry.is_empty
    ].copy()

    auxiliary = auxiliary[
        auxiliary.geometry.notna()
        & ~auxiliary.geometry.is_empty
    ].copy()

    # Project to metres for meaningful area calculations.
    base = base.to_crs(PROJECTED_CRS)
    auxiliary = auxiliary.to_crs(PROJECTED_CRS)

    # Retain only useful auxiliary attributes.
    useful_columns = ["geometry"]

    for column in ["source", "height", "var", "region", "Join_Count"]:
        if column in auxiliary.columns:
            useful_columns.append(column)

    auxiliary = auxiliary[useful_columns].copy()

    # Find intersecting building polygons.
    joined = gpd.sjoin(
        base,
        auxiliary,
        how="inner",
        predicate="intersects",
    )

    base_areas = base.geometry.area
    auxiliary_areas = auxiliary.geometry.area

    overlap_ratios = []
    exact_matches = 0

    for base_idx, aux_idx in zip(
        joined.index,
        joined["index_right"]
    ):
        geom_a = base.loc[base_idx].geometry
        geom_b = auxiliary.loc[aux_idx].geometry

        intersection_area = geom_a.intersection(geom_b).area

        denominator = min(
            base_areas.loc[base_idx],
            auxiliary_areas.loc[aux_idx],
        )

        ratio = (
            intersection_area / denominator
            if denominator > 0
            else 0
        )

        overlap_ratios.append(ratio)

        if geom_a.equals(geom_b):
            exact_matches += 1

    joined["overlap_ratio"] = overlap_ratios

    matched_buildings = joined.index.nunique()

    multiple_matches = (
        joined.groupby(level=0).size() > 1
    ).sum()

    strong_matches = (
        joined[joined["overlap_ratio"] >= 0.80]
        .index.nunique()
    )

    print("GBA buildings:", len(base))
    print("Auxiliary records:", len(auxiliary))
    print("Buildings with intersection:", matched_buildings)
    print("Buildings with >=80% overlap:", strong_matches)
    print("Exact geometry matches:", exact_matches)
    print("Buildings with multiple matches:", multiple_matches)

    print("\nOverlap ratio statistics:")
    print(
        joined["overlap_ratio"].describe().round(3)
        if len(joined)
        else "No intersecting geometries."
    )

    if "height" in joined.columns:
        print("\nMatched height records:")
        print(joined["height"].describe().round(3))

    if "var" in joined.columns:
        print("\nMatched variance records:")
        print(joined["var"].describe().round(3))


