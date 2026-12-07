"""
test_build_pdf.py - Automated tests for build_pdf.py.

DITA-OT is a heavy external resource that should not be installed and
called for every test run (configuration protocol, section 4: "test
fixtures are mocked instead of using real external resources").
subprocess.run is therefore mocked; where a test needs a DITA-OT run that
changes source files, the mock simulates it. A real build is part of the
manual check before a tag, not of these automated fixtures.

Run (from the repository root of pdf_publication):
  python -m unittest tests/test_build_pdf.py -v
"""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

sys.path.insert(
    0,
    str(Path(__file__).resolve().parent.parent / ".github" / "actions" / "publish")
)
import build_pdf  # noqa: E402


class EvaluateLogTest(unittest.TestCase):
    def test_e_message_is_detected(self):
        log = "Some text\n[DOTX041E] An error occurred\nmore text\n"
        matches = build_pdf.evaluate_log(log)
        self.assertEqual(len(matches["E"]), 1)
        self.assertEqual(matches["F"], [])
        self.assertEqual(matches["W"], [])

    def test_f_message_is_detected(self):
        log = "[DOTA001F] Fatal error\n"
        matches = build_pdf.evaluate_log(log)
        self.assertEqual(len(matches["F"]), 1)

    def test_w_message_is_detected_but_counted_separately(self):
        log = "[DOTX099W] Only a warning\n"
        matches = build_pdf.evaluate_log(log)
        self.assertEqual(len(matches["W"]), 1)
        self.assertEqual(matches["E"], [])
        self.assertEqual(matches["F"], [])

    def test_i_message_is_not_captured(self):
        # The pattern deliberately captures E/F/W only, no I messages
        # (protocol section 4).
        log = "[DOTX001I] Only an information\n"
        matches = build_pdf.evaluate_log(log)
        self.assertEqual(matches["E"], [])
        self.assertEqual(matches["F"], [])
        self.assertEqual(matches["W"], [])

    def test_mixed_messages(self):
        log = (
            "[DOTX001I] Info\n"
            "[DOTX041E] Error one\n"
            "[DOTX042E] Error two\n"
            "[DOTX099W] Warning\n"
        )
        matches = build_pdf.evaluate_log(log)
        self.assertEqual(len(matches["E"]), 2)
        self.assertEqual(len(matches["W"]), 1)

    def test_empty_log_gives_no_matches(self):
        matches = build_pdf.evaluate_log("")
        self.assertEqual(matches, {"E": [], "F": [], "W": []})

    def test_hard_crash_without_message_id_is_not_captured(self):
        # A hard Ant/Java crash without message ID is NOT captured by
        # evaluate_log() - main() checks the exit code separately.
        log = "Error: Build failed with an exception.\nBUILD FAILED\n"
        matches = build_pdf.evaluate_log(log)
        self.assertEqual(matches, {"E": [], "F": [], "W": []})


class FindDitaOtExecutableTest(unittest.TestCase):
    def test_explicit_path_used_if_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "dita"
            path.write_text("#!/bin/sh\n")
            found = build_pdf.find_dita_ot_executable(str(path))
            self.assertEqual(found, str(path))

    def test_explicit_path_missing_raises_error(self):
        with self.assertRaises(FileNotFoundError):
            build_pdf.find_dita_ot_executable("/path/does/not/exist/dita")

    @patch("build_pdf.shutil.which")
    def test_path_lookup_finds_dita(self, which_mock):
        which_mock.side_effect = lambda name: "/usr/bin/dita" if name == "dita" else None
        found = build_pdf.find_dita_ot_executable(None)
        self.assertEqual(found, "/usr/bin/dita")

    @patch("build_pdf.shutil.which")
    def test_path_lookup_without_match_raises_error(self, which_mock):
        which_mock.return_value = None
        with self.assertRaises(FileNotFoundError):
            build_pdf.find_dita_ot_executable(None)


class InstallPluginTest(unittest.TestCase):
    def test_copies_plugin_to_dita_home_plugins(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            plugin_source = tmp / "source" / "com.aufweiss01.pdf"
            plugin_source.mkdir(parents=True)
            (plugin_source / "plugin.xml").write_text("<plugin/>")

            dita_home = tmp / "dita-ot-4.4"
            (dita_home / "bin").mkdir(parents=True)
            dita_executable = dita_home / "bin" / "dita"
            dita_executable.write_text("#!/bin/sh\n")

            target = build_pdf.install_plugin(dita_executable, plugin_source)
            self.assertTrue(target.is_dir())
            self.assertTrue((target / "plugin.xml").is_file())
            self.assertEqual(target, dita_home / "plugins" / "com.aufweiss01.pdf")

    def test_overwrites_existing_older_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            plugin_source = tmp / "source" / "com.aufweiss01.pdf"
            plugin_source.mkdir(parents=True)
            (plugin_source / "new.xml").write_text("new")

            dita_home = tmp / "dita-ot-4.4"
            (dita_home / "bin").mkdir(parents=True)
            dita_executable = dita_home / "bin" / "dita"
            dita_executable.write_text("#!/bin/sh\n")

            old_copy = dita_home / "plugins" / "com.aufweiss01.pdf"
            old_copy.mkdir(parents=True)
            (old_copy / "old.xml").write_text("old")

            target = build_pdf.install_plugin(dita_executable, plugin_source)
            self.assertTrue((target / "new.xml").is_file())
            self.assertFalse((target / "old.xml").is_file())


class ReloadPluginsTest(unittest.TestCase):
    """
    DITA-OT 4.4 does not detect newly copied plugins automatically -
    reload_plugins() must call "dita install" without argument and raise
    a clear error on failure.
    """

    @patch("build_pdf.subprocess.run")
    def test_calls_dita_install_without_argument(self, run_mock):
        run_mock.return_value = MagicMock(returncode=0, stdout="", stderr="")
        build_pdf.reload_plugins("/opt/dita-ot-4.4/bin/dita")
        run_mock.assert_called_once()
        called_cmd = run_mock.call_args[0][0]
        self.assertEqual(called_cmd, ["/opt/dita-ot-4.4/bin/dita", "install"])

    @patch("build_pdf.subprocess.run")
    def test_raises_runtime_error_on_failure(self, run_mock):
        run_mock.return_value = MagicMock(
            returncode=1, stdout="", stderr="something went wrong"
        )
        with self.assertRaises(RuntimeError):
            build_pdf.reload_plugins("/opt/dita-ot-4.4/bin/dita")

    @patch("build_pdf.subprocess.run")
    def test_no_error_on_success(self, run_mock):
        run_mock.return_value = MagicMock(returncode=0, stdout="", stderr="")
        try:
            build_pdf.reload_plugins("/opt/dita-ot-4.4/bin/dita")
        except RuntimeError:
            self.fail("reload_plugins() raised RuntimeError on success")


class RunPdfBuildTest(unittest.TestCase):
    @patch("build_pdf.subprocess.run")
    def test_returns_log_text_and_returncode(self, run_mock):
        run_mock.return_value = MagicMock(
            returncode=3, stdout="stdout-part\n", stderr="stderr-part\n"
        )
        log_text, returncode = build_pdf.run_pdf_build(
            "/opt/dita-ot-4.4/bin/dita", "test.ditamap", "out", "aufweiss01-pdf"
        )
        self.assertEqual(returncode, 3)
        self.assertIn("stdout-part", log_text)
        self.assertIn("stderr-part", log_text)

    @patch("build_pdf.subprocess.run")
    def test_build_always_sets_source_protection_parameter(self, run_mock):
        # DITA-012: every DITA-OT call of this module carries the parameter.
        run_mock.return_value = MagicMock(returncode=0, stdout="", stderr="")
        build_pdf.run_pdf_build(
            "/opt/dita-ot-4.4/bin/dita", "test.ditamap", "out", "aufweiss01-pdf"
        )
        called_cmd = run_mock.call_args[0][0]
        self.assertIn("-Dclean-preprocess.use-result-filename=false", called_cmd)
        self.assertIn("-v", called_cmd)


class ChecksumTest(unittest.TestCase):
    def test_only_dita_files_below_root_are_covered(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "to.concept").mkdir()
            (root / "to.concept" / "c.001.a.dita").write_text("a")
            (root / "main.ditamap").write_text("m")
            (root / "image.png").write_bytes(b"x")
            checksums = build_pdf.compute_checksums(root)
            self.assertEqual(sorted(checksums), ["main.ditamap", "to.concept/c.001.a.dita"])

    def test_missing_root_gives_empty_dict(self):
        self.assertEqual(build_pdf.compute_checksums("/path/does/not/exist"), {})

    def test_changes_are_classified(self):
        before = {"a.dita": "1", "b.dita": "2", "c.dita": "3"}
        after = {"a.dita": "1", "b.dita": "X", "d.dita": "4"}
        self.assertEqual(
            build_pdf.find_changed_files(before, after),
            [("b.dita", "modified"), ("c.dita", "deleted"), ("d.dita", "added")],
        )

    def test_no_changes_gives_empty_list(self):
        self.assertEqual(build_pdf.find_changed_files({"a.dita": "1"}, {"a.dita": "1"}), [])


class MainIntegrationTest(unittest.TestCase):
    """
    main() end to end with mocked subprocess.run (no real DITA-OT call).
    The mock tells the reload call ("dita install") from the build call.
    """

    def _setup(self, tmp):
        tmp = Path(tmp)
        dita_home = tmp / "dita-ot-4.4"
        (dita_home / "bin").mkdir(parents=True)
        dita_executable = dita_home / "bin" / "dita"
        dita_executable.write_text("#!/bin/sh\n")
        plugin_source = tmp / "plugin" / "com.aufweiss01.pdf"
        plugin_source.mkdir(parents=True)
        (plugin_source / "plugin.xml").write_text("<plugin/>")
        contents = tmp / "contents"
        (contents / "shared" / "contents").mkdir(parents=True)
        (contents / "project_content.ditamap").write_text("<map/>")
        (contents / "shared" / "contents" / "c.sh.001.warn.dita").write_text("<concept/>")
        return dita_executable, plugin_source, contents

    def _args(self, tmp, dita_executable, plugin_source, contents):
        return [
            "build_pdf.py",
            "--input", str(contents / "project_content.ditamap"),
            "--output", str(Path(tmp) / "out"),
            "--dita-ot", str(dita_executable),
            "--plugin-source", str(plugin_source),
        ]

    def _side_effect(self, build_result, during_build=None):
        def side_effect(cmd, **kwargs):
            if len(cmd) >= 2 and cmd[1] == "install":
                return MagicMock(returncode=0, stdout="", stderr="")
            if during_build:
                during_build()
            return build_result
        return side_effect

    def _run_main(self, build_result, during_build=None):
        with tempfile.TemporaryDirectory() as tmp:
            dita_executable, plugin_source, contents = self._setup(tmp)
            with patch("build_pdf.subprocess.run") as run_mock:
                hook = (lambda: during_build(contents)) if during_build else None
                run_mock.side_effect = self._side_effect(build_result, hook)
                testargs = self._args(tmp, dita_executable, plugin_source, contents)
                with patch.object(sys, "argv", testargs):
                    return build_pdf.main()

    def test_e_message_in_log_gives_returncode_1(self):
        result = MagicMock(returncode=0, stdout="[DOTX041E] Structure error\n", stderr="")
        self.assertEqual(self._run_main(result), 1)

    def test_only_w_message_gives_returncode_0(self):
        result = MagicMock(returncode=0, stdout="[DOTX099W] Only a warning\n", stderr="")
        self.assertEqual(self._run_main(result), 0)

    def test_no_message_no_error_gives_returncode_0(self):
        result = MagicMock(returncode=0, stdout="BUILD SUCCESSFUL\n", stderr="")
        self.assertEqual(self._run_main(result), 0)

    def test_nonzero_returncode_without_message_id_gives_returncode_1(self):
        # A hard Ant/Java crash without message ID must block as well.
        result = MagicMock(
            returncode=1,
            stdout="Error: Build failed with an exception.\n",
            stderr="BUILD FAILED\n",
        )
        self.assertEqual(self._run_main(result), 1)

    def test_source_overwritten_during_build_gives_returncode_1(self):
        # DITA-012 safety net: DITA-OT overwrites a file of B (submodule
        # below contents/) - the build is blocked although the log is clean.
        def overwrite(contents):
            (contents / "shared" / "contents" / "c.sh.001.warn.dita").write_text(
                "<concept xtrf='file:/tmp'/>"
            )
        result = MagicMock(returncode=0, stdout="BUILD SUCCESSFUL\n", stderr="")
        self.assertEqual(self._run_main(result, overwrite), 1)

    def test_new_dita_file_in_sources_gives_returncode_1(self):
        def add(contents):
            (contents / "intermediate.dita").write_text("<topic/>")
        result = MagicMock(returncode=0, stdout="BUILD SUCCESSFUL\n", stderr="")
        self.assertEqual(self._run_main(result, add), 1)

    def test_reload_failure_blocks_before_build_is_attempted(self):
        with tempfile.TemporaryDirectory() as tmp:
            dita_executable, plugin_source, contents = self._setup(tmp)

            def side_effect(cmd, **kwargs):
                if len(cmd) >= 2 and cmd[1] == "install":
                    return MagicMock(returncode=1, stdout="", stderr="reload broken")
                self.fail("No build call expected after a failed reload")

            with patch("build_pdf.subprocess.run") as run_mock:
                run_mock.side_effect = side_effect
                testargs = self._args(tmp, dita_executable, plugin_source, contents)
                with patch.object(sys, "argv", testargs):
                    self.assertEqual(build_pdf.main(), 1)


if __name__ == "__main__":
    unittest.main()
