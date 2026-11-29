
from pathlib import Path
from zipfile import ZipFile
import xml.etree.ElementTree as ET
from collections import Counter
from html.parser import HTMLParser
import csv
import io


ROOT = Path(
    r"C:\Projects\SeismoTwin\data\raw\2023Turkey_earthquake_data"
    r"\2023Turkey_earthquake_data\Building_damage_data"
)

NS = {"kml": "http://www.opengis.net/kml/2.2"}


class TableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.current_row = []
        self.current_cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.current_row = []
        elif tag in ("td", "th"):
            self.current_cell = []

    def handle_data(self, data):
        if self.current_cell is not None:
            self.current_cell.append(data.strip())

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.current_cell is not None:
            value = " ".join(x for x in self.current_cell if x)
            self.current_row.append(value)
            self.current_cell = None

        elif tag == "tr" and self.current_row:
            self.rows.append(self.current_row)
            self.current_row = []


def inspect_microsoft():
    path = ROOT / "Microsoft_team" / "Nurdagi_Microsoft_damage.kmz"

    print("\n" + "=" * 85)
    print("MICROSOFT DAMAGE ATTRIBUTES")
    print("=" * 85)

    with ZipFile(path) as archive:
        root = ET.fromstring(archive.read("doc.kml"))

    placemarks = root.findall(".//kml:Placemark", NS)

    print("Total placemarks:", len(placemarks))

    name_counts = Counter()
    attribute_counts = Counter()
    all_attributes = []

    for index, placemark in enumerate(placemarks):
        name_element = placemark.find("kml:name", NS)
        name = name_element.text if name_element is not None else None
        name_counts[name] += 1

        desc_element = placemark.find("kml:description", NS)
        description = (
            desc_element.text if desc_element is not None else ""
        )

        parser = TableParser()
        parser.feed(description)

        attributes = {}

        for row in parser.rows:
            if len(row) >= 2:
                key = row[0].strip().rstrip(":")
                value = row[1].strip()

                if key and value:
                    attributes[key] = value

        all_attributes.append(attributes)

        for key, value in attributes.items():
            attribute_counts[key] += 1

        if index < 5:
            print(f"\nPlacemark {index + 1}")
            print("Name:", name)
            print("Parsed HTML table:")
            for row in parser.rows:
                print(" ", row)
            print("Parsed attributes:", attributes)

    print("\nPlacemark name frequencies:")
    print(name_counts)

    print("\nAttribute field frequencies:")
    print(attribute_counts)

    for field in sorted(attribute_counts):
        values = Counter(
            item.get(field)
            for item in all_attributes
            if item.get(field) is not None
        )

        print(f"\nValue counts for {field}:")
        for value, count in values.most_common(30):
            print(f"  {value}: {count}")


def inspect_aria():
    files = [
        ROOT / "ARIA_DPM" / "ARIA_DPM_Antakya.kmz",
        ROOT / "ARIA_DPM" / "ARIA_DPM_Jindires.kmz",
        ROOT / "ARIA_DPM" / "ARIA_DPM_Nurdagi.kmz",
    ]

    print("\n" + "=" * 85)
    print("ARIA GROUND OVERLAY INSPECTION")
    print("=" * 85)

    for path in files:
        print("\nFile:", path.name)

        with ZipFile(path) as archive:
            root = ET.fromstring(archive.read("doc.kml"))

        for tag in [
            "GroundOverlay",
            "ScreenOverlay",
            "NetworkLink",
            "Placemark",
        ]:
            elements = root.findall(f".//kml:{tag}", NS)
            print(f"{tag} count:", len(elements))

        for overlay in root.findall(".//kml:GroundOverlay", NS):
            name = overlay.find("kml:name", NS)
            icon = overlay.find(".//kml:Icon/kml:href", NS)
            box = overlay.find(".//kml:LatLonBox", NS)

            print("Overlay name:",
                  name.text if name is not None else None)
            print("Image:",
                  icon.text if icon is not None else None)

            if box is not None:
                print("Overlay bounds:")
                for child in box:
                    print(" ", child.tag.split("}")[-1], child.text)


def inspect_unosat():
    path = ROOT / "UNOSAT" / "UNOSAT_damage_Jindires.gmt"

    print("\n" + "=" * 85)
    print("UNOSAT DAMAGE ATTRIBUTE INSPECTION")
    print("=" * 85)

    lines = path.read_text(
        encoding="utf-8",
        errors="replace"
    ).splitlines()

    header_line = next(
        (line for line in lines if line.startswith("# @N")),
        None
    )

    if header_line is None:
        print("Could not find GMT attribute header.")
        return

    columns = header_line.replace("# @N", "").split("|")

    print("Attribute columns:")
    print(columns)

    records = []

    for line in lines:
        if not line.startswith("# @D"):
            continue

        raw = line.replace("# @D", "", 1)

        try:
            values = next(csv.reader(
                [raw],
                delimiter="|",
                quotechar='"'
            ))
        except Exception as error:
            print("Parsing error:", error)
            continue

        if len(values) < len(columns):
            values += [""] * (len(columns) - len(values))

        records.append(dict(zip(columns, values)))

    print("\nParsed feature records:", len(records))

    for field in [
        "SensorDate",
        "Settlement",
        "SensorID",
        "Confidence",
        "FieldValid",
        "Main_Dmg",
        "Grouped_Da",
    ]:
        if field not in columns:
            continue

        counts = Counter(
            record.get(field, "").strip()
            for record in records
        )

        print(f"\n{field} value counts:")
        for value, count in counts.most_common(30):
            print(f"  {value or '<empty>'}: {count}")

    print("\nFirst 10 parsed records:")
    for record in records[:10]:
        print(record)


if __name__ == "__main__":
    inspect_microsoft()
    inspect_aria()
    inspect_unosat()
