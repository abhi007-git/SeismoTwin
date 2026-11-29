
from pathlib import Path
from zipfile import ZipFile
import re

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_ROOT = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "2023Turkey_earthquake_data"
    / "2023Turkey_earthquake_data"
    / "Building_damage_data"
)

FOLDERS = ["ARIA_DPM", "Microsoft_team", "UNOSAT"]


def inspect_kmz(path):
    print(f"\n{'=' * 75}")
    print(f"KMZ FILE: {path.name}")
    print("=" * 75)

    with ZipFile(path, "r") as archive:
        names = archive.namelist()

        print("\nFiles inside archive:")
        for name in names:
            print(" ", name)

        kml_files = [
            name for name in names
            if name.lower().endswith(".kml")
        ]

        for kml_name in kml_files:
            content = archive.read(kml_name).decode(
                "utf-8", errors="replace"
            )

            print(f"\nKML: {kml_name}")
            print(f"KML size: {len(content):,} characters")

            # Count common geographic objects.
            for tag in [
                "Placemark",
                "Polygon",
                "Point",
                "LineString",
                "MultiGeometry",
                "ExtendedData",
                "SimpleData",
            ]:
                count = len(
                    re.findall(
                        rf"<(?:\w+:)?{tag}\b",
                        content,
                        flags=re.IGNORECASE,
                    )
                )
                print(f"{tag}: {count}")

            # Print a limited preview for inspection.
            print("\nKML preview:")
            print(content[:5000])


def inspect_gmt(path):
    print(f"\n{'=' * 75}")
    print(f"GMT FILE: {path.name}")
    print("=" * 75)

    with path.open("r", encoding="utf-8", errors="replace") as file:
        for line_number, line in enumerate(file, start=1):
            print(f"{line_number}: {line.rstrip()}")

            if line_number >= 40:
                print("... preview limited to first 40 lines ...")
                break


def main():
    print("ADDITIONAL DAMAGE SOURCE INSPECTION")
    print("Data root:", DATA_ROOT)

    for folder in FOLDERS:
        folder_path = DATA_ROOT / folder

        for path in sorted(folder_path.iterdir()):
            if path.suffix.lower() == ".kmz":
                inspect_kmz(path)

            elif path.suffix.lower() == ".gmt":
                inspect_gmt(path)


if __name__ == "__main__":
    main()
