"""
test_check_design_values.py - Automated tests for check_design_values.py.

Standard library only (unittest). The DTD structure check (xmllint,
xmlcatalog) is deterministic and runs locally (no network resource), so
it is NOT mocked: the tests run against the shipped files in schema/
(design-values.dtd, catalog.xml). This also proves that the shipped
schema files work, not just a separate test copy.

Prerequisite: xmllint AND xmlcatalog installed locally (libxml2-utils).
Without them the DTD-related tests are skipped with a clear message.

Run (from the repository root of pdf_publication):
  python -m unittest tests/test_check_design_values.py -v
"""

import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parent.parent / ".github" / "actions" / "publish")
)
import check_design_values  # noqa: E402

SCHEMA_DIR = Path(__file__).resolve().parent.parent / "schema"
CATALOG = SCHEMA_DIR / "catalog.xml"

_XMLLINT_MISSING = shutil.which("xmllint") is None or shutil.which("xmlcatalog") is None


def _write(directory, name, content):
    path = Path(directory) / name
    path.write_text(content, encoding="utf-8")
    return path


def _design_values_xml(*fields):
    """fields: list of (field, value) tuples."""
    lines = "\n".join(
        f'  <design-value field="{field}" value="{value}"/>' for field, value in fields
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE design-value-set SYSTEM "design-values.dtd">\n'
        "<design-value-set>\n"
        f"{lines}\n"
        "</design-value-set>\n"
    )


@unittest.skipIf(_XMLLINT_MISSING, "xmllint/xmlcatalog not installed (libxml2-utils)")
class ResolveDtdPathTest(unittest.TestCase):
    def test_known_name_is_resolved(self):
        path = check_design_values.resolve_dtd_path(CATALOG)
        self.assertTrue(path.is_file())
        self.assertEqual(path.name, "design-values.dtd")

    def test_unknown_catalog_path_raises_clear_error(self):
        with self.assertRaises(RuntimeError):
            check_design_values.resolve_dtd_path("/path/does/not/exist/catalog.xml")


@unittest.skipIf(_XMLLINT_MISSING, "xmllint/xmlcatalog not installed (libxml2-utils)")
class ValidateDesignValuesStructureTest(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.dtd_path = check_design_values.resolve_dtd_path(CATALOG)

    def tearDown(self):
        self._tmpdir.cleanup()

    def test_valid_file_is_accepted(self):
        path = _write(
            self._tmpdir.name, "valid.xml",
            _design_values_xml(("heading-color", "#003366"))
        )
        valid, errors = check_design_values.validate_design_values_structure(
            path, self.dtd_path
        )
        self.assertTrue(valid)
        self.assertEqual(errors, [])

    def test_empty_design_value_set_is_valid(self):
        # Stub convention (protocol section 6): an empty design-value-set.
        # A file without design-value children is well-formed and DTD-valid.
        path = _write(
            self._tmpdir.name, "empty.xml", _design_values_xml()
        )
        valid, errors = check_design_values.validate_design_values_structure(
            path, self.dtd_path
        )
        self.assertTrue(valid)

    def test_missing_value_attribute_is_rejected(self):
        broken = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE design-value-set SYSTEM "design-values.dtd">\n'
            "<design-value-set>\n"
            '  <design-value field="heading-color"/>\n'
            "</design-value-set>\n"
        )
        path = _write(self._tmpdir.name, "no_value.xml", broken)
        valid, errors = check_design_values.validate_design_values_structure(
            path, self.dtd_path
        )
        self.assertFalse(valid)
        self.assertTrue(any("value" in line for line in errors))

    def test_missing_file(self):
        valid, errors = check_design_values.validate_design_values_structure(
            Path(self._tmpdir.name) / "does_not_exist.xml", self.dtd_path
        )
        self.assertFalse(valid)
        self.assertTrue(any("not found" in line for line in errors))


class ValidateHexColorTest(unittest.TestCase):
    def test_valid_values(self):
        self.assertTrue(check_design_values.validate_hex_color("#003366"))
        self.assertTrue(check_design_values.validate_hex_color("#FFFFFF"))
        self.assertTrue(check_design_values.validate_hex_color("#abcdef"))

    def test_invalid_values(self):
        self.assertFalse(check_design_values.validate_hex_color("003366"))  # no #
        self.assertFalse(check_design_values.validate_hex_color("#03366"))  # too short
        self.assertFalse(check_design_values.validate_hex_color("red"))
        self.assertFalse(check_design_values.validate_hex_color("#GGGGGG"))


class LoadDesignValuesTest(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self._tmpdir.cleanup()

    def test_known_field_valid_value_no_warning(self):
        path = _write(
            self._tmpdir.name, "a.xml",
            _design_values_xml(("heading-color", "#003366"))
        )
        values, warnings = check_design_values.load_design_values(path)
        self.assertEqual(values, {"heading-color": "#003366"})
        self.assertEqual(warnings, [])

    def test_known_field_invalid_format_gives_warning_keeps_value(self):
        path = _write(
            self._tmpdir.name, "a.xml",
            _design_values_xml(("heading-color", "blue"))
        )
        values, warnings = check_design_values.load_design_values(path)
        self.assertEqual(values, {"heading-color": "blue"})
        self.assertEqual(len(warnings), 1)
        self.assertIn("format", warnings[0])

    def test_unknown_field_gives_warning_keeps_value(self):
        path = _write(
            self._tmpdir.name, "a.xml",
            _design_values_xml(("body-font", "Arial"))
        )
        values, warnings = check_design_values.load_design_values(path)
        self.assertEqual(values, {"body-font": "Arial"})
        self.assertEqual(len(warnings), 1)
        self.assertIn("unknown field", warnings[0])

    def test_empty_file_gives_empty_dict_no_warning(self):
        path = _write(self._tmpdir.name, "empty.xml", _design_values_xml())
        values, warnings = check_design_values.load_design_values(path)
        self.assertEqual(values, {})
        self.assertEqual(warnings, [])


class MergeDesignValuesTest(unittest.TestCase):
    def test_a_wins_on_overlap(self):
        # Protocol sections 4 and 6: A wins on field overlap (not B) -
        # binding for E, G and H.
        a_values = {"heading-color": "#AA0000"}
        b_values = {"heading-color": "#003366"}
        merged = check_design_values.merge_design_values(a_values, b_values)
        self.assertEqual(merged["heading-color"], "#AA0000")

    def test_field_only_in_a(self):
        merged = check_design_values.merge_design_values(
            {"heading-color": "#AA0000"}, {}
        )
        self.assertEqual(merged, {"heading-color": "#AA0000"})

    def test_field_only_in_b(self):
        merged = check_design_values.merge_design_values(
            {}, {"heading-color": "#003366"}
        )
        self.assertEqual(merged, {"heading-color": "#003366"})

    def test_empty_values_give_empty_result(self):
        self.assertEqual(check_design_values.merge_design_values({}, {}), {})


class WriteMergedFileTest(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self._tmpdir.cleanup()

    def test_writes_well_formed_xml_with_all_fields(self):
        target = Path(self._tmpdir.name) / "merged" / "design-values.xml"
        check_design_values.write_merged_file(
            target, {"heading-color": "#AA0000"}
        )
        self.assertTrue(target.is_file())
        tree = ET.parse(target)
        root = tree.getroot()
        self.assertEqual(root.tag, "design-value-set")
        children = root.findall("design-value")
        self.assertEqual(len(children), 1)
        self.assertEqual(children[0].get("field"), "heading-color")
        self.assertEqual(children[0].get("value"), "#AA0000")

    def test_creates_target_folder_if_missing(self):
        target = Path(self._tmpdir.name) / "new" / "folder" / "design-values.xml"
        check_design_values.write_merged_file(target, {})
        self.assertTrue(target.is_file())

    def test_empty_dict_gives_root_element_without_children(self):
        target = Path(self._tmpdir.name) / "merged.xml"
        check_design_values.write_merged_file(target, {})
        root = ET.parse(target).getroot()
        self.assertEqual(root.findall("design-value"), [])

    @unittest.skipIf(_XMLLINT_MISSING, "xmllint/xmlcatalog not installed (libxml2-utils)")
    def test_written_file_is_itself_dtd_valid_again(self):
        # Round trip: the merged file written by this module must pass the
        # same DTD that the module requires for the files from A and B.
        target = Path(self._tmpdir.name) / "merged.xml"
        check_design_values.write_merged_file(target, {"heading-color": "#003366"})
        # write_merged_file sets no DOCTYPE, so it is added here for the
        # test (the plugin only reads the file with document(), without
        # DTD validation).
        content = target.read_text(encoding="utf-8")
        content = content.replace(
            "<design-value-set>",
            '<!DOCTYPE design-value-set SYSTEM "design-values.dtd">\n<design-value-set>',
            1
        )
        target.write_text(content, encoding="utf-8")
        dtd_path = check_design_values.resolve_dtd_path(CATALOG)
        valid, errors = check_design_values.validate_design_values_structure(
            target, dtd_path
        )
        self.assertTrue(valid, errors)


if __name__ == "__main__":
    unittest.main()
