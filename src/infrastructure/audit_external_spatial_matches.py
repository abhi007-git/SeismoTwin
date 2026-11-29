
from pathlib import Path
from zipfile import ZipFile
import xml.etree.ElementTree as ET
import csv

import geopandas as gpd
import pandas as pd
from shapely.geometry import Polygon, MultiPolygon, Point
from shapely.ops import unary_union


ROOT = Path(
    r"C:\Projects\SeismoTwin\data\raw\2023Turkey_earthquake_data"
    r"\2023Turkey_earthquake_data\Building_damage_data"
)

OUTPUT = Path("experiments/external_validation_spatial")
OUTPUT.mkdir(parents=True, exist_ok=True)

NS = {"kml": "http://www.opengis.net/kml/2.2"}

# UTM zone 37N is appropriate for these study locations.
PROJECTED_CRS = "EPSG:32637"


def load_this_study(region):
    path = ROOT / "This_study" / f"Global_GBA_{region}.shp"

    gdf = gpd.read_file(path)
    gdf = gdf[gdf.geometry.notna()].copy()
    gdf = gdf[gdf.geometry.is_valid].copy()

    gdf = gdf.reset_index(drop=True)
    gdf["building_row"] = gdf.index

    return gdf.to_crs(PROJECTED_CRS)


def parse_kml_coordinates(text):
    coordinates = []

    for token in text.strip().split():
        parts = token.split(",")

        if len(parts) >= 2:
            coordinates.append(
                (float(parts[0]), float(parts[1]))
            )

    return coordinates


def parse_kml_polygon(element):
    polygons = []

    for polygon_element in element.findall(".//kml:Polygon", NS):
        outer = polygon_element.find(
            ".//kml:outerBoundaryIs/kml:LinearRing/kml:coordinates",
            NS
        )

        if outer is None or not outer.text:
            continue

        exterior = parse_kml_coordinates(outer.text)

        if len(exterior) < 4:
            continue

        holes = []

        for inner in polygon_element.findall(
            ".//kml:innerBoundaryIs/kml:LinearRing/kml:coordinates",
            NS
        ):
            if inner.text:
                ring = parse_kml_coordinates(inner.text)
                if len(ring) >= 4:
                    holes.append(ring)

        polygon = Polygon(exterior, holes)

        if not polygon.is_empty:
            if not polygon.is_valid:
                polygon = polygon.buffer(0)

            if not polygon.is_empty:
                polygons.append(polygon)

    if not polygons:
        return None

    return unary_union(polygons)


def parse_microsoft():
    path = ROOT / "Microsoft_team" / "Nurdagi_Microsoft_damage.kmz"

    with ZipFile(path) as archive:
        root = ET.fromstring(archive.read("doc.kml"))

    records = []

    for placemark in root.findall(".//kml:Placemark", NS):
        name_element = placemark.find("kml:name", NS)
        name = (
            name_element.text
            if name_element is not None else None
        )

        description_element = placemark.find(
            "kml:description", NS
        )
        description = (
            description_element.text
            if description_element is not None else ""
        )

        # Extract the HTML table attributes.
        from html.parser import HTMLParser

        class Parser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.rows = []
                self.row = []
                self.cell = None

            def handle_starttag(self, tag, attrs):
                if tag == "tr":
                    self.row = []
                elif tag in ("td", "th"):
                    self.cell = []

            def handle_data(self, data):
                if self.cell is not None:
                    self.cell.append(data.strip())

            def handle_endtag(self, tag):
                if tag in ("td", "th") and self.cell is not None:
                    self.row.append(
                        " ".join(x for x in self.cell if x)
                    )
                    self.cell = None

                elif tag == "tr" and self.row:
                    self.rows.append(self.row)
                    self.row = []

        parser = Parser()
        parser.feed(description)

        attrs = {}

        for row in parser.rows:
            if len(row) >= 2:
                attrs[row[0].strip().rstrip(":")] = row[1].strip()

        geometry = parse_kml_polygon(placemark)

        if geometry is None:
            continue

        records.append({
            "placemark_name": name,
            "FID": attrs.get("FID"),
            "dmg": attrs.get("dmg"),
            "damaged": attrs.get("damaged"),
            "area_attribute": attrs.get("area"),
            "geometry": geometry,
        })

    gdf = gpd.GeoDataFrame(
        records,
        geometry="geometry",
        crs="EPSG:4326"
    )

    gdf["external_id"] = range(len(gdf))
    return gdf.to_crs(PROJECTED_CRS)


def audit_microsoft():
    print("\n" + "=" * 80)
    print("MICROSOFT NURDAGI POLYGON MATCHING")
    print("=" * 80)

    external = parse_microsoft()
    buildings = load_this_study("Nurdagi")

    print("Microsoft polygons:", len(external))
    print("This_study buildings:", len(buildings))

    # Intersecting polygon pairs.
    pairs = gpd.sjoin(
        external,
        buildings[["building_row", "damage_lev", "geometry"]],
        how="inner",
        predicate="intersects"
    )

    print("Intersecting pairs:", len(pairs))

    results = []

    for _, row in pairs.iterrows():
        target = buildings.loc[
            buildings["building_row"] == row["building_row"]
        ].iloc[0]

        intersection_area = (
            row.geometry.intersection(target.geometry).area
        )

        ext_area = row.geometry.area
        target_area = target.geometry.area

        results.append({
            "external_id": row["external_id"],
            "FID": row["FID"],
            "dmg": row["dmg"],
            "damaged": row["damaged"],
            "building_row": row["building_row"],
            "damage_lev": target["damage_lev"],
            "intersection_area_m2": intersection_area,
            "external_overlap_ratio": (
                intersection_area / ext_area if ext_area else 0
            ),
            "building_overlap_ratio": (
                intersection_area / target_area if target_area else 0
            ),
            "centroid_distance_m": (
                row.geometry.centroid.distance(
                    target.geometry.centroid
                )
            ),
        })

    matches = pd.DataFrame(results)

    if matches.empty:
        print("No intersecting polygon pairs found.")
        return

    matches.to_csv(
        OUTPUT / "microsoft_nurdagi_intersections.csv",
        index=False
    )

    # Best overlapping building for each external polygon.
    best = (
        matches.sort_values(
            ["external_id", "external_overlap_ratio"],
            ascending=[True, False]
        )
        .drop_duplicates("external_id")
    )

    best.to_csv(
        OUTPUT / "microsoft_nurdagi_best_matches.csv",
        index=False
    )

    print("\nExternal polygons with at least one intersection:",
          matches["external_id"].nunique())
    print("Unique matched buildings:",
          matches["building_row"].nunique())
    print("External polygons with multiple building matches:",
          (matches.groupby("external_id").size() > 1).sum())

    print("\nBest-match overlap ratio summary:")
    print(best[
        ["external_overlap_ratio", "building_overlap_ratio",
         "centroid_distance_m"]
    ].describe())

    print("\nMicrosoft damaged counts among matched polygons:")
    print(best["damaged"].value_counts(dropna=False))

    print("\nThis_study damage_lev counts among matched buildings:")
    print(best["damage_lev"].value_counts(dropna=False))

    print("\nCross-tab: Microsoft damaged vs This_study damage_lev")
    print(pd.crosstab(
        best["damaged"],
        best["damage_lev"],
        margins=True
    ))


def parse_unosat():
    path = ROOT / "UNOSAT" / "UNOSAT_damage_Jindires.gmt"

    lines = path.read_text(
        encoding="utf-8",
        errors="replace"
    ).splitlines()

    header_line = next(
        line for line in lines if line.startswith("# @N")
    )

    columns = header_line.replace("# @N", "").split("|")

    records = []
    pending_attributes = None

    for line in lines:
        if line.startswith("# @D"):
            raw = line.replace("# @D", "", 1)

            values = next(csv.reader(
                [raw],
                delimiter="|",
                quotechar='"'
            ))

            values += [""] * (len(columns) - len(values))
            pending_attributes = dict(zip(columns, values))

        elif line.strip() and not line.startswith("#"):
            if pending_attributes is None:
                continue

            parts = line.split()

            if len(parts) >= 2:
                longitude = float(parts[0])
                latitude = float(parts[1])

                record = pending_attributes.copy()
                record["longitude"] = longitude
                record["latitude"] = latitude
                records.append(record)

                pending_attributes = None

    gdf = gpd.GeoDataFrame(
        records,
        geometry=[
            Point(lon, lat)
            for lon, lat in zip(
                [r["longitude"] for r in records],
                [r["latitude"] for r in records]
            )
        ],
        crs="EPSG:4326"
    )

    gdf["external_id"] = range(len(gdf))
    return gdf.to_crs(PROJECTED_CRS)


def audit_unosat():
    print("\n" + "=" * 80)
    print("UNOSAT JINDIRES POINT MATCHING")
    print("=" * 80)

    external = parse_unosat()
    buildings = load_this_study("Jindires")

    print("UNOSAT points:", len(external))
    print("This_study buildings:", len(buildings))

    # Exact point-in-polygon matches.
    inside = gpd.sjoin(
        external,
        buildings[["building_row", "damage_lev", "geometry"]],
        how="left",
        predicate="within"
    )

    print("\nPoints inside a building:", inside["building_row"].notna().sum())
    print("Points outside all buildings:", inside["building_row"].isna().sum())
    print("Points matching multiple buildings:",
          inside["external_id"].duplicated().sum())

    inside.to_csv(
        OUTPUT / "unosat_jindires_point_in_building.csv",
        index=False
    )

    # Nearest building, with a maximum 50 metre search radius.
    nearest = gpd.sjoin_nearest(
        external,
        buildings[["building_row", "damage_lev", "geometry"]],
        how="left",
        max_distance=50,
        distance_col="nearest_distance_m"
    )

    nearest.to_csv(
        OUTPUT / "unosat_jindires_nearest_buildings_50m.csv",
        index=False
    )

    print("\nNearest building matches within 50m:",
          nearest["building_row"].notna().sum())

    print("\nNearest distance summary:")
    print(nearest["nearest_distance_m"].describe())

    print("\nUNOSAT assessment counts:")
    print(external["Main_Dmg"].value_counts(dropna=False))

    print("\nUNOSAT assessments matched to buildings:")
    matched = nearest[nearest["building_row"].notna()]
    print(pd.crosstab(
        matched["Main_Dmg"],
        matched["damage_lev"],
        margins=True
    ))


def main():
    print("Output directory:", OUTPUT.resolve())

    audit_microsoft()
    audit_unosat()

    print("\nSpatial matching audit completed.")
    print("Reports saved in:", OUTPUT.resolve())


if __name__ == "__main__":
    main()
