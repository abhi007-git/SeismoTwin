
from pathlib import Path
from zipfile import ZipFile
from collections import Counter
import csv
import re
import xml.etree.ElementTree as ET

import geopandas as gpd
import pandas as pd

from shapely.geometry import Polygon, MultiPolygon, GeometryCollection, Point
from shapely.ops import unary_union


# ============================================================
# 1. PROJECT PATHS AND SETTINGS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_ROOT = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "2023Turkey_earthquake_data"
    / "2023Turkey_earthquake_data"
    / "Building_damage_data"
)

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUT_DIR = PROCESSED_DIR / "external_matching"

MASTER_PATH = PROCESSED_DIR / "buildings_master.parquet"

METRIC_CRS = "EPSG:32637"
KML_NS = {"kml": "http://www.opengis.net/kml/2.2"}

OVERLAP_THRESHOLD = 0.80


# ============================================================
# 2. GENERAL HELPERS
# ============================================================

def print_section(title):
    print("\n" + "=" * 75)
    print(title)
    print("=" * 75)


def extract_html_attribute(description, field):
    """Extract an attribute from a KML HTML description."""

    import html

    pattern = (
        rf"<td>\s*{re.escape(field)}\s*</td>\s*"
        rf"<td>\s*(.*?)\s*</td>"
    )

    match = re.search(
        pattern,
        description or "",
        flags=re.IGNORECASE | re.DOTALL,
    )

    if match:
        return html.unescape(match.group(1).strip())

    return None


def parse_kml_coordinates(text):
    """Convert KML coordinate text into (longitude, latitude) pairs."""

    coordinates = []

    for item in (text or "").strip().split():
        values = item.split(",")

        if len(values) < 2:
            continue

        longitude = float(values[0])
        latitude = float(values[1])

        coordinates.append((longitude, latitude))

    return coordinates


def parse_kml_polygon(polygon_element):
    """Build a Shapely polygon from a KML Polygon element."""

    outer_element = polygon_element.find(
        ".//kml:outerBoundaryIs/kml:LinearRing/kml:coordinates",
        KML_NS,
    )

    if outer_element is None:
        return None

    exterior = parse_kml_coordinates(outer_element.text)

    if len(exterior) < 4:
        return None

    interiors = []

    for inner_element in polygon_element.findall(
        "./kml:innerBoundaryIs/kml:LinearRing/kml:coordinates",
        KML_NS,
    ):
        ring = parse_kml_coordinates(inner_element.text)

        if len(ring) >= 4:
            interiors.append(ring)

    return Polygon(exterior, interiors)


# ============================================================
# 3. LOAD MICROSOFT NURDAGI POLYGONS
# ============================================================

def load_microsoft_polygons():

    print_section("LOADING MICROSOFT NURDAGI DATA")

    path = (
        DATA_ROOT
        / "Microsoft_team"
        / "Nurdagi_Microsoft_damage.kmz"
    )

    with ZipFile(path, "r") as archive:

        kml_name = next(
            name for name in archive.namelist()
            if name.lower().endswith(".kml")
        )

        root = ET.fromstring(archive.read(kml_name))

    records = []

    placemarks = root.findall(
        ".//kml:Placemark",
        KML_NS,
    )

    for placemark in placemarks:

        description_element = placemark.find(
            "kml:description",
            KML_NS,
        )

        description = (
            description_element.text
            if description_element is not None
            else ""
        )

        dmg = extract_html_attribute(description, "dmg")
        damaged = extract_html_attribute(description, "damaged")
        area = extract_html_attribute(description, "area")

        polygon_geometries = []

        for polygon_element in placemark.findall(
            ".//kml:Polygon",
            KML_NS,
        ):

            polygon = parse_kml_polygon(polygon_element)

            if polygon is not None:
                polygon_geometries.append(polygon)

        if not polygon_geometries:
            continue

        geometry = unary_union(polygon_geometries)

        records.append({
            "microsoft_id": placemark.get("id"),
            "dmg": float(dmg) if dmg else None,
            "damaged": int(float(damaged)) if damaged else None,
            "microsoft_area": float(area) if area else None,
            "geometry": geometry,
        })

    microsoft = gpd.GeoDataFrame(
        records,
        geometry="geometry",
        crs="EPSG:4326",
    )

    if microsoft.empty:
        raise ValueError("No Microsoft polygons were extracted.")

    microsoft["geometry"] = microsoft.geometry.make_valid()

    print("Microsoft polygons extracted:", len(microsoft))
    print("CRS:", microsoft.crs)
    print("Geometry types:")
    print(microsoft.geom_type.value_counts().to_string())

    print("\nDamage flag distribution:")
    print(microsoft["damaged"].value_counts(dropna=False).to_string())

    return microsoft


# ============================================================
# 4. LOAD UNOSAT JINDIRES POINTS
# ============================================================

def load_unosat_points():

    print_section("LOADING UNOSAT JINDIRES DATA")

    path = (
        DATA_ROOT
        / "UNOSAT"
        / "UNOSAT_damage_Jindires.gmt"
    )

    records = []
    pending_attributes = None

    with path.open(
        "r",
        encoding="utf-8",
        errors="replace",
    ) as file:

        for line in file:

            line = line.strip()

            if not line:
                continue

            if line.startswith("# @D"):

                record_text = line[4:]

                row = next(
                    csv.reader(
                        [record_text],
                        delimiter="|",
                        quotechar='"',
                    )
                )

                if len(row) < 12:
                    pending_attributes = None
                    continue

                pending_attributes = row

            elif not line.startswith("#") and pending_attributes:

                values = line.split()

                if len(values) < 2:
                    pending_attributes = None
                    continue

                longitude = float(values[0])
                latitude = float(values[1])

                row = pending_attributes

                records.append({
                    "unosat_id": len(records),
                    "sensor_date": row[0],
                    "settlement": row[1],
                    "event_code": row[3],
                    "site_id": row[4],
                    "sensor_id": row[5],
                    "confidence": row[6],
                    "field_valid": row[7],
                    "main_damage": row[8],
                    "grouped_damage": row[9],
                    "longitude": longitude,
                    "latitude": latitude,
                    "geometry": Point(longitude, latitude),
                })

                pending_attributes = None

    unosat = gpd.GeoDataFrame(
        records,
        geometry="geometry",
        crs="EPSG:4326",
    )

    if unosat.empty:
        raise ValueError("No UNOSAT points were extracted.")

    print("UNOSAT points extracted:", len(unosat))
    print("\nMain damage distribution:")
    print(unosat["main_damage"].value_counts().to_string())

    print("\nField validation distribution:")
    print(unosat["field_valid"].value_counts().to_string())

    return unosat


# ============================================================
# 5. LOAD MASTER BUILDING DATA
# ============================================================

def load_master():

    print_section("LOADING MASTER BUILDING DATA")

    if not MASTER_PATH.exists():
        raise FileNotFoundError(
            f"Master dataset not found: {MASTER_PATH}"
        )

    master = gpd.read_parquet(MASTER_PATH)

    if master.crs is None:
        raise ValueError("Master dataset has no CRS.")

    print("Total master buildings:", len(master))
    print("CRS:", master.crs)
    print("\nRegion distribution:")
    print(master["region"].value_counts().to_string())

    return master


# ============================================================
# 6. MICROSOFT-MASTER POLYGON OVERLAP MATCHING
# ============================================================

def match_microsoft(microsoft, master):

    print_section("MICROSOFT - NURDAGI SPATIAL MATCHING")

    nurdagi = master[
        master["region"].str.casefold() == "nurdagi"
    ].copy()

    print("Master Nurdagi buildings:", len(nurdagi))
    print("Microsoft polygons:", len(microsoft))

    microsoft_metric = microsoft.to_crs(METRIC_CRS)
    nurdagi_metric = nurdagi.to_crs(METRIC_CRS)

    # Find all intersecting polygon pairs.
    candidates = gpd.sjoin(
        microsoft_metric,
        nurdagi_metric[
            ["building_id", "damage_lev", "geometry"]
        ],
        how="inner",
        predicate="intersects",
    )

    results = []

    for _, row in candidates.iterrows():

        microsoft_geometry = row.geometry

        master_index = row["index_right"]
        master_geometry = nurdagi_metric.loc[
            master_index, "geometry"
        ]

        intersection_area = (
            microsoft_geometry.intersection(master_geometry).area
        )

        denominator = min(
            microsoft_geometry.area,
            master_geometry.area,
        )

        overlap_ratio = (
            intersection_area / denominator
            if denominator > 0
            else 0
        )

        results.append({
            "microsoft_id": row["microsoft_id"],
            "building_id": row["building_id"],
            "microsoft_dmg": row["dmg"],
            "microsoft_damaged": row["damaged"],
            "master_damage_lev": row["damage_lev"],
            "intersection_area_m2": intersection_area,
            "overlap_ratio": overlap_ratio,
        })

    pairs = pd.DataFrame(results)

    if pairs.empty:
        print("No intersecting polygon pairs found.")
        return

    # Keep the overlap measure explicitly defined:
    # intersection area divided by the smaller polygon area.
    strong = pairs[
        pairs["overlap_ratio"] >= OVERLAP_THRESHOLD
    ].copy()

    matched_microsoft = pairs["microsoft_id"].nunique()
    matched_master = pairs["building_id"].nunique()

    strong_microsoft = strong["microsoft_id"].nunique()
    strong_master = strong["building_id"].nunique()

    microsoft_multiple = (
        strong.groupby("microsoft_id")["building_id"]
        .nunique()
    )

    master_multiple = (
        strong.groupby("building_id")["microsoft_id"]
        .nunique()
    )

    print("\nMATCHING SUMMARY")
    print("------------------------------")
    print("Microsoft polygons:", len(microsoft))
    print("Master Nurdagi buildings:", len(nurdagi))
    print("Intersecting polygon pairs:", len(pairs))
    print("Microsoft polygons with an intersection:", matched_microsoft)
    print("Master buildings with an intersection:", matched_master)
    print(
        f"Pairs with overlap >= {OVERLAP_THRESHOLD:.0%}:",
        len(strong),
    )
    print("Microsoft polygons with strong matches:", strong_microsoft)
    print("Master buildings with strong matches:", strong_master)
    print(
        "Microsoft polygons with multiple strong matches:",
        int((microsoft_multiple > 1).sum()),
    )
    print(
        "Master buildings with multiple strong matches:",
        int((master_multiple > 1).sum()),
    )

    print("\nOVERLAP RATIO STATISTICS")
    print(pairs["overlap_ratio"].describe().to_string())

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    pairs.to_csv(
        OUTPUT_DIR / "microsoft_nurdagi_all_intersections.csv",
        index=False,
    )

    strong.to_csv(
        OUTPUT_DIR / "microsoft_nurdagi_strong_matches.csv",
        index=False,
    )

    print("\nSaved Microsoft matching files.")


# ============================================================
# 7. UNOSAT-POINT TO JINDIRES-BUILDING MATCHING
# ============================================================

def match_unosat(unosat, master):

    print_section("UNOSAT - JINDIRES SPATIAL MATCHING")

    jindires = master[
        master["region"].str.casefold() == "jindires"
    ].copy()

    print("Master Jindires buildings:", len(jindires))
    print("UNOSAT points:", len(unosat))

    unosat_metric = unosat.to_crs(METRIC_CRS)
    jindires_metric = jindires.to_crs(METRIC_CRS)

    # A point may intersect multiple buildings if it lies
    # on a shared boundary. Preserve all such matches.
    candidates = gpd.sjoin(
        unosat_metric,
        jindires_metric[
            ["building_id", "damage_lev", "geometry"]
        ],
        how="left",
        predicate="intersects",
    )

    matched = candidates[
        candidates["building_id"].notna()
    ].copy()

    matched_point_ids = matched["unosat_id"].nunique()
    matched_building_ids = matched["building_id"].nunique()

    point_match_counts = (
        matched.groupby("unosat_id")["building_id"]
        .nunique()
    )

    building_match_counts = (
        matched.groupby("building_id")["unosat_id"]
        .nunique()
    )

    unmatched_points = (
        len(unosat) - matched_point_ids
    )

    print("\nMATCHING SUMMARY")
    print("------------------------------")
    print("UNOSAT points:", len(unosat))
    print("Master Jindires buildings:", len(jindires))
    print("UNOSAT points intersecting buildings:", matched_point_ids)
    print("UNOSAT points not intersecting buildings:", unmatched_points)
    print("Unique master buildings matched:", matched_building_ids)
    print(
        "Points matching multiple buildings:",
        int((point_match_counts > 1).sum()),
    )
    print(
        "Buildings containing multiple UNOSAT points:",
        int((building_match_counts > 1).sum()),
    )

    print("\nMAIN DAMAGE DISTRIBUTION OF MATCHED POINTS")

    if not matched.empty:
        unique_points = matched.drop_duplicates("unosat_id")

        print(
            unique_points["main_damage"]
            .value_counts()
            .to_string()
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    matched[
        [
            "unosat_id",
            "main_damage",
            "field_valid",
            "building_id",
            "damage_lev",
        ]
    ].to_csv(
        OUTPUT_DIR / "unosat_jindires_point_matches.csv",
        index=False,
    )

    print("\nSaved UNOSAT matching file.")


# ============================================================
# 8. MAIN EXECUTION
# ============================================================

def main():

    print_section("SEISMOTWIN EXTERNAL DAMAGE MATCHING")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    master = load_master()

    microsoft = load_microsoft_polygons()
    unosat = load_unosat_points()

    # Preserve parsed sources separately.
    microsoft.to_parquet(
        OUTPUT_DIR / "microsoft_nurdagi_parsed.parquet",
        index=False,
    )

    unosat.to_parquet(
        OUTPUT_DIR / "unosat_jindires_parsed.parquet",
        index=False,
    )

    match_microsoft(microsoft, master)
    match_unosat(unosat, master)

    print_section("SPATIAL MATCHING COMPLETE")

    print("Output directory:")
    print(OUTPUT_DIR)


if __name__ == "__main__":
    main()
