#!/usr/bin/env python3
"""
check_design_values.py - Checks publishing/design-values.xml (from A
and/or B) for DTD structure and valid values, and writes the merged file
for the PDF plugin (cfg/fo/attrs/design-values-merged.xml).

DTD structure check (same pattern as in terminology_validation, see
modul_f_struktur.md):
  "xmllint --valid --catalogs" does not resolve relative SYSTEM IDs
  reliably - libxml2 resolves them against the path of the checked file
  before the catalog lookup. Therefore two steps:
    1. xmlcatalog <catalog.xml> "design-values.dtd"
       -> resolves the bare name to the local DTD copy of this module
          (configuration protocol, section 6)
    2. xmllint --dtdvalid <resolved path> <design-values file>
       -> the actual DTD validation with an explicit path

Content check (in addition to the DTD, which checks elements and
attributes but not the value format):
  Only known fields are checked (ALLOWED_FIELDS); currently only
  "heading-color". An unknown field or a value in the wrong format is a
  warning, not a blocker (as in terminology_validation for TBX) - the
  value is still written to the merged file.

Merge (configuration protocol, sections 4 and 6 - binding field-by-field
override pattern for E, G and H):
  A field that exists only in A or only in B keeps its value. A field
  that exists in both: A wins.

design-values.xml missing although the module is used:
  Warning instead of silently skipping (protocol section 6). Applies when
  a path is given but no file exists there - not when a path is omitted
  on purpose ("A only" / "B only", see usage).

Usage:
  python check_design_values.py \\
      --merged-output merged/design-values.xml \\
      --catalog schema/catalog.xml \\
      [--project-values publishing/design-values.xml] \\
      [--shared-values publishing/design-values.xml] \\
      [--summary]

  Omit --project-values for "B only", omit --shared-values for "A only".

Return code: always 0 (warning instead of blocking the build). An
unexpected crash also returns 0 but is marked in the log with an
"::error::" annotation.
"""

import argparse
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

DESIGN_VALUES_DTD_SYSTEM_ID = "design-values.dtd"

REAL_ERROR_MARKERS = ("validity error", "does not validate against")

HEX_COLOR_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")


def validate_hex_color(value):
    return bool(HEX_COLOR_PATTERN.match(value))


# Known fields and their format checkers. A new field is a MINOR
# extension (protocol section 6) - add it here.
ALLOWED_FIELDS = {
    "heading-color": validate_hex_color,
}


# ------------------------------------------------------------------
# DTD structure check
# ------------------------------------------------------------------

def resolve_dtd_path(catalog_path):
    """
    Resolves DESIGN_VALUES_DTD_SYSTEM_ID via the XML catalog to the local
    path of this module's DTD copy. Raises a clear error if the catalog
    does not know the name or xmlcatalog is missing - a configuration
    error of this module, not a design-values.xml warning.
    """
    try:
        result = subprocess.run(
            ["xmlcatalog", str(catalog_path), DESIGN_VALUES_DTD_SYSTEM_ID],
            capture_output=True, text=True
        )
    except FileNotFoundError:
        raise RuntimeError(
            "xmlcatalog not found. Install libxml2-utils "
            "(apt-get install libxml2-utils)."
        )
    resolved = result.stdout.strip()
    if result.returncode != 0 or not resolved:
        raise RuntimeError(
            f"Catalog '{catalog_path}' could not resolve "
            f"'{DESIGN_VALUES_DTD_SYSTEM_ID}': {result.stderr.strip()}"
        )
    dtd_path = Path(resolved)
    if not dtd_path.is_file():
        raise RuntimeError(
            f"Catalog resolves '{DESIGN_VALUES_DTD_SYSTEM_ID}' to "
            f"'{dtd_path}', but this file does not exist."
        )
    return dtd_path


def validate_design_values_structure(xml_path, dtd_path):
    """
    Validates one design-values.xml against the resolved DTD.
    Returns (valid: bool, error_messages: list[str]).
    """
    if not Path(xml_path).is_file():
        return False, [f"File not found: {xml_path}"]

    result = subprocess.run(
        ["xmllint", "--noout", "--dtdvalid", str(dtd_path), str(xml_path)],
        capture_output=True, text=True
    )
    if result.returncode == 0:
        return True, []

    error_lines = [
        line for line in result.stderr.splitlines()
        if any(marker in line for marker in REAL_ERROR_MARKERS)
    ]
    if not error_lines:
        error_lines = [
            f"xmllint returned exit code {result.returncode} without "
            f"an evaluable error message."
        ]
    return False, error_lines


# ------------------------------------------------------------------
# Read and check content
# ------------------------------------------------------------------

def load_design_values(xml_path):
    """
    Reads design-value/@field/@value from a design-values.xml.
    Returns (values: dict[str, str], warnings: list[str]).
    Unknown fields and values in the wrong format are reported as
    warnings but still kept in "values" (warning, no block).
    """
    values = {}
    warnings = []

    tree = ET.parse(xml_path)
    root = tree.getroot()

    for dv in root.findall("design-value"):
        field = dv.get("field")
        value = dv.get("value")
        if field is None or value is None:
            warnings.append(
                f"design-value without field/value attribute skipped: "
                f"{ET.tostring(dv, encoding='unicode').strip()}"
            )
            continue

        checker = ALLOWED_FIELDS.get(field)
        if checker is None:
            warnings.append(
                f"unknown field '{field}' - kept anyway."
            )
        elif not checker(value):
            warnings.append(
                f"field '{field}' has a value in an unexpected format: "
                f"'{value}'."
            )

        values[field] = value

    return values, warnings


# ------------------------------------------------------------------
# Merge A/B (A wins on overlap)
# ------------------------------------------------------------------

def merge_design_values(a_values, b_values):
    """
    Field-by-field merge. b_values first, a_values overwrite on overlap
    (A wins) - protocol sections 4 and 6, same for E, G and H.
    """
    merged = {}
    merged.update(b_values)
    merged.update(a_values)
    return merged


def write_merged_file(target_path, merged_values):
    target_path = Path(target_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)

    root = ET.Element("design-value-set")
    for field in sorted(merged_values):
        ET.SubElement(
            root, "design-value",
            {"field": field, "value": merged_values[field]}
        )
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    tree.write(target_path, encoding="UTF-8", xml_declaration=True)


# ------------------------------------------------------------------
# CLI
# ------------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(
        description="Checks design-values.xml (structure and content) and "
                    "writes the merged file for the PDF plugin."
    )
    parser.add_argument(
        "--project-values", metavar="DESIGN_VALUES_XML",
        help="publishing/design-values.xml from A. Omit for 'B only'."
    )
    parser.add_argument(
        "--shared-values", metavar="DESIGN_VALUES_XML",
        help="publishing/design-values.xml from B. Omit for 'A only'."
    )
    parser.add_argument(
        "--catalog", required=True, metavar="CATALOG_XML",
        help="Path to this module's catalog.xml (resolves design-values.dtd)."
    )
    parser.add_argument(
        "--merged-output", required=True, metavar="TARGET_XML",
        help="Target path of the merged design-values.xml that the PDF "
             "plugin reads with document()."
    )
    parser.add_argument("--summary", action="store_true")
    return parser.parse_args()


def main():
    args = parse_args()
    dtd_path = resolve_dtd_path(args.catalog)

    sources = []  # (label, path) in priority order B -> A
    if args.shared_values:
        sources.append(("B", Path(args.shared_values)))
    if args.project_values:
        sources.append(("A", Path(args.project_values)))

    if not sources:
        print(
            "::error::Neither --project-values nor --shared-values given."
        )
        write_merged_file(args.merged_output, {})
        sys.exit(0)

    a_values, b_values = {}, {}
    structure_ok = 0
    structure_warnings = 0
    content_warnings = 0

    for label, path in sources:
        if not path.is_file():
            structure_warnings += 1
            print(
                f"WARNING  design-values.xml missing in {label} "
                f"although pdf_publication is used: {path}"
            )
            continue

        valid, error_messages = validate_design_values_structure(
            path, dtd_path
        )
        if valid:
            structure_ok += 1
        else:
            structure_warnings += 1
            print(f"WARNING  design-values.xml not DTD-valid ({label}): {path}")
            for line in error_messages:
                print(f"   -> {line}")
            # Read as much as possible despite structure errors
            # (warning, no block).

        try:
            values, warnings = load_design_values(path)
        except ET.ParseError as e:
            print(f"WARNING  design-values.xml not readable ({label}): {path} - {e}")
            continue

        for w in warnings:
            content_warnings += 1
            print(f"WARNING  {label} ({path}): {w}")

        if label == "A":
            a_values = values
        else:
            b_values = values

    merged = merge_design_values(a_values, b_values)
    write_merged_file(args.merged_output, merged)

    if args.summary:
        print()
        print("-- Design values check summary ------------------------")
        print(f"   Structure valid:   {structure_ok}")
        print(f"   Structure warning: {structure_warnings}")
        print(f"   Content warning:   {content_warnings}")
        print(f"   Fields merged:     {sorted(merged)}")
        print(f"   Output: {args.merged_output}")
        print("--------------------------------------------------------")

    if structure_warnings > 0 or content_warnings > 0:
        print()
        print("WARNING  Design values check: see messages above. "
              "Does not block the PDF build.")
    else:
        print("OK  Design values check: no findings.")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"::error::check_design_values.py aborted - unexpected error: {e}")
    sys.exit(0)
