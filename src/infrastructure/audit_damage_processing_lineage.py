
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import pandas as pd


# ============================================================
# 1. PATHS AND SETTINGS
# ============================================================

ROOT = Path(r"C:\Projects\SeismoTwin")

DAMAGE_ROOT = (
    ROOT
    / "data"
    / "raw"
    / "2023Turkey_earthquake_data"
    / "2023Turkey_earthquake_data"
    / "Building_damage_data"
)

OUTPUT_DIR = ROOT / "experiments" / "damage_label_provenance"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

KEYWORDS = [
    "damage_lev",
    "damage level",
    "damage class",
    "damage category",
    "damage_Ant",
    "damage_Jin",
    "damage_Nur",
    "contrast_Antakya",
    "contrast_Jindires",
    "contrast_Jindires_area",
    "cut_area_Nurdagi",
    "nlm05",
    "nlm35",
    "PCA",
    "Global_GBA",
    "Visual_interpretation",
    "This_study",
    "spatial join",
    "join",
    "merge",
    "clip",
    "raster",
    "threshold",
    "classification",
]

# XML element names that may contain processing history.
PROCESS_TAGS = {
    "process",
    "procstep",
    "processstep",
    "processingstep",
}

# XML element names whose content may describe processing.
PROCESS_RELATED_TAGS = {
    "process",
    "procstep",
    "processstep",
    "processingstep",
    "procdesc",
    "srcused",
    "srcprod",
    "lineage",
    "toolsource",
    "date",
    "time",
    "procdate",
    "proctime",
    "proccont",
}


# ============================================================
# 2. HELPER FUNCTIONS
# ============================================================

def local_name(tag):
    """Remove an XML namespace and normalize an element name."""
    if not isinstance(tag, str):
        return ""
    return tag.split("}")[-1].lower()


def clean_text(element):
    """Return readable text from an element and all descendants."""
    if element is None:
        return ""

    parts = []

    for item in element.iter():
        if item.text and item.text.strip():
            parts.append(item.text.strip())

    return " ".join(parts)


def compact(value, limit=5000):
    """Normalize whitespace and limit long text fields."""
    value = re.sub(r"\s+", " ", str(value or "")).strip()

    if len(value) > limit:
        return value[:limit] + " ... [TRUNCATED]"

    return value


def element_path(element, parent_map):
    """Build a simple XML path for an element."""
    parts = []
    current = element

    while current is not None:
        tag = local_name(current.tag)

        if not tag:
            break

        parts.append(tag)
        current = parent_map.get(current)

    return "/" + "/".join(reversed(parts))


def descendants_by_name(element, wanted_names):
    """Collect text from descendants matching selected tag names."""
    found = []

    for child in element.iter():
        name = local_name(child.tag)

        if name in wanted_names:
            value = clean_text(child)

            if value:
                found.append(f"{name}: {value}")

    return " | ".join(found)


def safe_parse(xml_path):
    """Parse XML and report recoverable errors without stopping the audit."""
    try:
        tree = ET.parse(xml_path)
        return tree.getroot(), None

    except ET.ParseError as exc:
        return None, f"XML parsing error: {exc}"

    except Exception as exc:
        return None, f"Unexpected parsing error: {exc}"


# ============================================================
# 3. DISCOVER XML FILES
# ============================================================

xml_files = sorted(DAMAGE_ROOT.rglob("*.xml"))

if not xml_files:
    raise FileNotFoundError(
        f"No XML files found under:\n{DAMAGE_ROOT}"
    )

print("=" * 90)
print("SEISMOTWIN: REMASTERED PROCESSING LINEAGE AUDIT")
print("=" * 90)
print(f"XML files discovered: {len(xml_files)}")
print(f"Source directory: {DAMAGE_ROOT}")


# ============================================================
# 4. OUTPUT COLLECTIONS
# ============================================================

process_records = []
element_records = []
keyword_records = []
parse_errors = []


# ============================================================
# 5. PROCESS EACH XML FILE
# ============================================================

for xml_path in xml_files:

    relative_path = str(xml_path.relative_to(DAMAGE_ROOT))
    raw_xml = xml_path.read_text(encoding="utf-8", errors="replace")

    root, parse_error = safe_parse(xml_path)

    print("\n" + "=" * 90)
    print(f"FILE: {xml_path.name}")
    print(f"Relative path: {relative_path}")
    print("=" * 90)

    if root is None:
        print(parse_error)
        parse_errors.append({
            "file": relative_path,
            "error": parse_error,
        })
        continue

    all_elements = list(root.iter())
    parent_map = {
        child: parent
        for parent in all_elements
        for child in list(parent)
    }

    process_nodes = []
    related_element_count = 0

    # --------------------------------------------------------
    # 5A. Identify formal process nodes
    # --------------------------------------------------------

    for element in all_elements:

        tag = local_name(element.tag)

        if tag not in PROCESS_TAGS:
            continue

        process_nodes.append(element)

        attributes = {
            str(key): str(value)
            for key, value in element.attrib.items()
        }

        # Capture nested processing fields.
        nested_details = descendants_by_name(
            element,
            {
                "procdesc",
                "srcused",
                "srcprod",
                "procdate",
                "proctime",
                "date",
                "time",
                "toolsource",
                "proccont",
            },
        )

        full_text = clean_text(element)

        process_records.append({
            "file": relative_path,
            "filename": xml_path.name,
            "element_tag": tag,
            "element_path": element_path(element, parent_map),
            "element_attributes": str(attributes),
            "tool_source": attributes.get(
                "ToolSource",
                attributes.get("toolsource", ""),
            ),
            "date_attribute": attributes.get(
                "Date",
                attributes.get("date", ""),
            ),
            "time_attribute": attributes.get(
                "Time",
                attributes.get("time", ""),
            ),
            "nested_processing_details": compact(
                nested_details, 10000
            ),
            "full_process_text": compact(full_text, 15000),
        })

    # --------------------------------------------------------
    # 5B. Inventory processing-related XML elements
    # --------------------------------------------------------

    for element in all_elements:

        tag = local_name(element.tag)

        if tag not in PROCESS_RELATED_TAGS:
            continue

        related_element_count += 1

        element_records.append({
            "file": relative_path,
            "filename": xml_path.name,
            "tag": tag,
            "element_path": element_path(element, parent_map),
            "attributes": str(dict(element.attrib)),
            "text": compact(clean_text(element), 10000),
        })

    # --------------------------------------------------------
    # 5C. Also inspect elements with processing attributes
    # --------------------------------------------------------

    for element in all_elements:

        attributes = {
            str(key).lower(): str(value)
            for key, value in element.attrib.items()
        }

        relevant_attributes = {
            key: value
            for key, value in attributes.items()
            if any(
                term in key
                for term in [
                    "tool",
                    "date",
                    "time",
                    "source",
                    "process",
                ]
            )
        }

        if relevant_attributes:

            element_records.append({
                "file": relative_path,
                "filename": xml_path.name,
                "tag": local_name(element.tag),
                "element_path": element_path(element, parent_map),
                "attributes": str(relevant_attributes),
                "text": compact(clean_text(element), 10000),
            })

    # --------------------------------------------------------
    # 5D. Search raw XML for relevant keywords
    # --------------------------------------------------------

    lower_xml = raw_xml.lower()

    for keyword in KEYWORDS:

        lower_keyword = keyword.lower()
        start = 0
        match_count = 0

        while True:

            position = lower_xml.find(lower_keyword, start)

            if position == -1:
                break

            match_count += 1

            context_start = max(0, position - 400)
            context_end = min(
                len(raw_xml),
                position + len(keyword) + 700,
            )

            context = raw_xml[context_start:context_end]

            keyword_records.append({
                "file": relative_path,
                "filename": xml_path.name,
                "keyword": keyword,
                "match_number_in_file": match_count,
                "character_position": position,
                "context": compact(context, 3000),
            })

            start = position + len(keyword)

    # --------------------------------------------------------
    # 5E. Console summary for this XML
    # --------------------------------------------------------

    print(f"Total XML elements: {len(all_elements)}")
    print(f"Formal processing nodes: {len(process_nodes)}")
    print(f"Processing-related elements: {related_element_count}")

    if process_nodes:

        print("\nPROCESSING NODES:")

        for index, element in enumerate(process_nodes, start=1):

            attrs = dict(element.attrib)
            text_value = compact(clean_text(element), 2000)

            print(f"\n  PROCESS NODE {index}")
            print(f"  Tag: {local_name(element.tag)}")
            print(f"  Attributes: {attrs}")
            print(f"  Text: {text_value[:1200]}")

    else:
        print(
            "\nNo formal Process/procstep node found. "
            "Other processing-related elements and attributes "
            "have still been inventoried."
        )


# ============================================================
# 6. BUILD DATAFRAMES
# ============================================================

process_columns = [
    "file",
    "filename",
    "element_tag",
    "element_path",
    "element_attributes",
    "tool_source",
    "date_attribute",
    "time_attribute",
    "nested_processing_details",
    "full_process_text",
]

element_columns = [
    "file",
    "filename",
    "tag",
    "element_path",
    "attributes",
    "text",
]

keyword_columns = [
    "file",
    "filename",
    "keyword",
    "match_number_in_file",
    "character_position",
    "context",
]

processing_df = pd.DataFrame(
    process_records,
    columns=process_columns,
)

element_df = pd.DataFrame(
    element_records,
    columns=element_columns,
)

keyword_df = pd.DataFrame(
    keyword_records,
    columns=keyword_columns,
)

errors_df = pd.DataFrame(
    parse_errors,
    columns=["file", "error"],
)


# ============================================================
# 7. SAVE CSV OUTPUTS
# ============================================================

outputs = {
    "processing_steps_remastered.csv": processing_df,
    "processing_element_inventory.csv": element_df,
    "processing_lineage_keyword_matches_remastered.csv": keyword_df,
    "xml_parse_errors.csv": errors_df,
}

for filename, dataframe in outputs.items():

    output_path = OUTPUT_DIR / filename

    dataframe.to_csv(
        output_path,
        index=False,
        encoding="utf-8-sig",
    )

    print(f"\nSaved: {output_path}")
    print(f"Rows: {len(dataframe):,}")


# ============================================================
# 8. CREATE A READABLE REPORT
# ============================================================

report_lines = []

report_lines.append("=" * 90)
report_lines.append("SEISMOTWIN PROCESSING LINEAGE AUDIT - REMASTERED REPORT")
report_lines.append("=" * 90)

report_lines.append(f"XML files discovered: {len(xml_files)}")
report_lines.append(f"Formal process nodes: {len(processing_df)}")
report_lines.append(f"Processing-related elements: {len(element_df)}")
report_lines.append(f"Keyword matches: {len(keyword_df)}")
report_lines.append(f"XML parse errors: {len(errors_df)}")

report_lines.append("\n" + "=" * 90)
report_lines.append("FORMAL PROCESSING NODES")
report_lines.append("=" * 90)

if processing_df.empty:

    report_lines.append(
        "No formal Process/procstep nodes were detected."
    )

else:

    for index, row in processing_df.iterrows():

        report_lines.append(f"\nPROCESS NODE {index + 1}")
        report_lines.append(f"File: {row['file']}")
        report_lines.append(f"Tag: {row['element_tag']}")
        report_lines.append(f"Path: {row['element_path']}")
        report_lines.append(
            f"Attributes: {row['element_attributes']}"
        )
        report_lines.append(
            f"Nested details: {row['nested_processing_details']}"
        )
        report_lines.append(
            f"Full text: {row['full_process_text']}"
        )

report_lines.append("\n" + "=" * 90)
report_lines.append("PROCESSING-RELATED ELEMENT INVENTORY")
report_lines.append("=" * 90)

if element_df.empty:

    report_lines.append(
        "No processing-related XML elements were detected."
    )

else:

    for index, row in element_df.iterrows():

        report_lines.append(f"\nELEMENT {index + 1}")
        report_lines.append(f"File: {row['file']}")
        report_lines.append(f"Tag: {row['tag']}")
        report_lines.append(f"Path: {row['element_path']}")
        report_lines.append(f"Attributes: {row['attributes']}")
        report_lines.append(f"Text: {row['text']}")

report_lines.append("\n" + "=" * 90)
report_lines.append("XML PARSE ERRORS")
report_lines.append("=" * 90)

if errors_df.empty:
    report_lines.append("None.")
else:
    for _, row in errors_df.iterrows():
        report_lines.append(
            f"{row['file']}: {row['error']}"
        )

report_path = OUTPUT_DIR / "processing_lineage_remastered_report.txt"

report_path.write_text(
    "\n".join(report_lines),
    encoding="utf-8",
)

print(f"\nSaved report: {report_path}")


# ============================================================
# 9. FINAL SUMMARY
# ============================================================

print("\n" + "=" * 90)
print("PROCESSING LINEAGE AUDIT COMPLETED")
print("=" * 90)

print(f"XML files: {len(xml_files)}")
print(f"Formal processing nodes: {len(processing_df)}")
print(f"Processing-related elements: {len(element_df)}")
print(f"Keyword matches: {len(keyword_df)}")
print(f"XML parse errors: {len(errors_df)}")

if not processing_df.empty:

    print("\nPROCESSING NODES BY FILE:")

    print(
        processing_df.groupby("filename")
        .size()
        .to_string()
    )

if not element_df.empty:

    print("\nPROCESSING-RELATED TAG COUNTS:")

    print(
        element_df.groupby("tag")
        .size()
        .sort_values(ascending=False)
        .to_string()
    )

print("\nOutput directory:")
print(OUTPUT_DIR)
