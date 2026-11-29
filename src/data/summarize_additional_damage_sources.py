
from pathlib import Path
from zipfile import ZipFile
from collections import Counter
import xml.etree.ElementTree as ET
import csv


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_ROOT = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "2023Turkey_earthquake_data"
    / "2023Turkey_earthquake_data"
    / "Building_damage_data"
)

KML_NS = {"kml": "http://www.opengis.net/kml/2.2"}


def extract_html_attribute(description, field):
    """Extract a field value from a Microsoft KML description."""
    import re
    import html

    pattern = (
        rf"<td>\s*{field}\s*</td>\s*"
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


def inspect_microsoft():
    path = DATA_ROOT / "Microsoft_team" / "Nurdagi_Microsoft_damage.kmz"

    print("\n" + "=" * 70)
    print("MICROSOFT NURDAGI DAMAGE SUMMARY")
    print("=" * 70)

    with ZipFile(path) as archive:
        kml_name = next(
            name for name in archive.namelist()
            if name.lower().endswith(".kml")
        )

        root = ET.fromstring(archive.read(kml_name))

    placemarks = root.findall(".//kml:Placemark", KML_NS)

    dmg_counts = Counter()
    damaged_counts = Counter()
    combinations = Counter()
    areas = []

    for placemark in placemarks:
        description_element = placemark.find(
            "kml:description", KML_NS
        )

        description = (
            description_element.text
            if description_element is not None
            else ""
        )

        dmg = extract_html_attribute(description, "dmg")
        damaged = extract_html_attribute(description, "damaged")
        area = extract_html_attribute(description, "area")

        dmg_counts[dmg] += 1
        damaged_counts[damaged] += 1
        combinations[(dmg, damaged)] += 1

        if area is not None:
            try:
                areas.append(float(area))
            except ValueError:
                pass

    print("Total polygons:", len(placemarks))

    print("\ndmg distribution:")
    for value, count in sorted(dmg_counts.items()):
        print(f"  {value}: {count}")

    print("\ndamaged distribution:")
    for value, count in sorted(damaged_counts.items()):
        print(f"  {value}: {count}")

    print("\nCombination of dmg and damaged:")
    for values, count in sorted(combinations.items()):
        print(f"  dmg={values[0]}, damaged={values[1]}: {count}")

    if areas:
        print("\nArea attribute:")
        print("  Valid values:", len(areas))
        print("  Minimum:", min(areas))
        print("  Maximum:", max(areas))
        print("  Mean:", sum(areas) / len(areas))


def inspect_unosat():
    path = DATA_ROOT / "UNOSAT" / "UNOSAT_damage_Jindires.gmt"

    print("\n" + "=" * 70)
    print("UNOSAT JINDIRES DAMAGE SUMMARY")
    print("=" * 70)

    records = []
    field_valid_counts = Counter()
    main_damage_counts = Counter()
    grouped_damage_counts = Counter()
    sensor_counts = Counter()

    with path.open(
        "r", encoding="utf-8", errors="replace"
    ) as file:

        for line in file:
            line = line.strip()

            if not line.startswith("# @D"):
                continue

            record_text = line[4:]

            row = next(
                csv.reader(
                    [record_text],
                    delimiter="|",
                    quotechar='"',
                )
            )

            if len(row) < 12:
                print("Unexpected record:", row)
                continue

            records.append(row)

            field_valid_counts[row[7].strip()] += 1
            main_damage_counts[row[8].strip()] += 1
            grouped_damage_counts[row[9].strip()] += 1
            sensor_counts[row[5].strip()] += 1

    print("Total attribute records:", len(records))

    print("\nMain_Dmg distribution:")
    for value, count in main_damage_counts.items():
        print(f"  {value}: {count}")

    print("\nFieldValid distribution:")
    for value, count in field_valid_counts.items():
        print(f"  {value}: {count}")

    print("\nGrouped_Da distribution:")
    for value, count in grouped_damage_counts.items():
        print(f"  {value}: {count}")

    print("\nSensorID distribution:")
    for value, count in sensor_counts.items():
        print(f"  {value}: {count}")


def main():
    inspect_microsoft()
    inspect_unosat()

    print("\n" + "=" * 70)
    print("INSPECTION COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    main()
