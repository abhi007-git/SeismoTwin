
from pathlib import Path
from zipfile import ZipFile
import xml.etree.ElementTree as ET

import geopandas as gpd


ROOT = Path(
    r"C:\Projects\SeismoTwin\data\raw\2023Turkey_earthquake_data"
    r"\2023Turkey_earthquake_data\Building_damage_data"
)

SOURCES = [
    ROOT / "ARIA_DPM" / "ARIA_DPM_Antakya.kmz",
    ROOT / "ARIA_DPM" / "ARIA_DPM_Jindires.kmz",
    ROOT / "ARIA_DPM" / "ARIA_DPM_Nurdagi.kmz",
    ROOT / "Microsoft_team" / "Nurdagi_Microsoft_damage.kmz",
    ROOT / "UNOSAT" / "UNOSAT_damage_Jindires.gmt",
]

SHAPEFILES = [
    ROOT / "Visual_interpretation" / "Antakya_damage.shp",
    ROOT / "Visual_interpretation" / "Jindires_damage.shp",
    ROOT / "Visual_interpretation" / "Nurdagi_damage.shp",
]

NS = {
    "kml": "http://www.opengis.net/kml/2.2"
}


def inspect_kmz(path):
    print("\n" + "=" * 85)
    print("KMZ:", path.name)
    print("=" * 85)

    with ZipFile(path, "r") as archive:
        names = archive.namelist()
        print("Files inside archive:", names)

        kml_files = [
            name for name in names
            if name.lower().endswith(".kml")
        ]

        if not kml_files:
            print("No KML file found inside this KMZ.")
            return

        for kml_name in kml_files:
            print("\nKML document:", kml_name)
            content = archive.read(kml_name)
            root = ET.fromstring(content)

            placemarks = root.findall(".//kml:Placemark", NS)
            print("Placemark count:", len(placemarks))

            geometry_counts = {}
            samples_to_print = min(5, len(placemarks))

            for index, placemark in enumerate(placemarks):
                name_element = placemark.find("kml:name", NS)
                desc_element = placemark.find("kml:description", NS)

                name = (
                    name_element.text
                    if name_element is not None else None
                )
                description = (
                    desc_element.text
                    if desc_element is not None else None
                )

                for geometry in [
                    "Point", "LineString", "Polygon",
                    "MultiGeometry", "Model"
                ]:
                    count = len(
                        placemark.findall(f".//kml:{geometry}", NS)
                    )
                    if count:
                        geometry_counts[geometry] = (
                            geometry_counts.get(geometry, 0) + count
                        )

                attributes = {}

                for data in placemark.findall(
                    ".//kml:ExtendedData/kml:Data", NS
                ):
                    key = data.attrib.get("name")
                    value_element = data.find("kml:value", NS)
                    value = (
                        value_element.text
                        if value_element is not None else None
                    )
                    attributes[key] = value

                for simple_data in placemark.findall(
                    ".//kml:SimpleData", NS
                ):
                    attributes[simple_data.attrib.get("name")] = (
                        simple_data.text
                    )

                if index < samples_to_print:
                    print(f"\nPlacemark {index + 1}")
                    print("  Name:", name)
                    print("  Description:", str(description)[:500])
                    print("  Attributes:", attributes)

            print("\nGeometry counts:", geometry_counts)


def inspect_gmt(path):
    print("\n" + "=" * 85)
    print("GMT FILE:", path.name)
    print("=" * 85)

    lines = path.read_text(
        encoding="utf-8",
        errors="replace"
    ).splitlines()

    print("Total lines:", len(lines))
    print("\nFirst 20 lines:")

    for line in lines[:20]:
        print(line[:500])


def inspect_shapefile(path):
    print("\n" + "=" * 85)
    print("SHAPEFILE:", path.name)
    print("=" * 85)

    gdf = gpd.read_file(path)

    print("Shape:", gdf.shape)
    print("CRS:", gdf.crs)
    print("Columns:", list(gdf.columns))
    print("\nData types:")
    print(gdf.dtypes)

    print("\nFirst 5 records:")
    print(gdf.head().to_string())

    print("\nMissing values:")
    print(gdf.isna().sum())

    print("\nGeometry types:")
    print(gdf.geometry.geom_type.value_counts(dropna=False))

    for column in gdf.columns:
        if column == "geometry":
            continue

        if gdf[column].nunique(dropna=False) <= 30:
            print(f"\nValue counts for {column}:")
            print(gdf[column].value_counts(dropna=False).to_string())


def main():
    for path in SOURCES:
        if not path.exists():
            print("\nMISSING SOURCE:", path)
            continue

        if path.suffix.lower() == ".kmz":
            inspect_kmz(path)

        elif path.suffix.lower() == ".gmt":
            inspect_gmt(path)

    for path in SHAPEFILES:
        if path.exists():
            inspect_shapefile(path)
        else:
            print("\nMISSING SHAPEFILE:", path)


if __name__ == "__main__":
    main()
