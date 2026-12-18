#!/usr/bin/env python3
"""
build_pdf.py - Builds a PDF from a root map with DITA-OT 4.4 and the
com.aufweiss01.pdf plugin, and evaluates the result.

Evaluation (configuration protocol, section 4, binding for all modules
that call DITA-OT):
  - Message IDs: the DITA-OT exit code is unreliable for soft validation
    errors (severity E is logged, exit code stays 0). The log is therefore
    searched for \\[[A-Z]{4}\\d{3}[EFW]\\]. E/F block (return code 1),
    W is only reported, I is not captured.
  - Exit code: hard process crashes (Ant/Java exception, "BUILD FAILED")
    produce no message ID. A non-zero exit code of the DITA-OT process
    therefore blocks on its own. Both checks complement each other.

Source protection (DITA-012, protocol section 4, findings from DITA-003):
  - Every DITA-OT build runs with
    -Dclean-preprocess.use-result-filename=false. Without it, DITA-OT 4.4
    can write its preprocessed intermediate files over source files that
    lie outside the folder of the input map (keydef/conref/conkeyref).
  - Safety net: checksums of all .dita/.ditamap files below the source
    root (default: folder of the input map) are compared before and after
    the build. A modified, deleted or added file blocks the build and is
    reported with a restore hint.

Filter file (DITA-052):
  - --filter passes a DITAVAL file to DITA-OT. A missing file aborts the
    run before the build starts.
  - The module never picks a filter silently by its name. Without --filter
    and --no-filter, a start in an interactive window asks; without an
    interactive window (pipeline) the build runs without a filter.
  - The log always names the filter file or "no filter".

Safe file names (DITA-052): the start script of DITA-OT 4.4 (bin/dita)
passes its arguments through the shell command "eval". A file name such as
"$(command).ditamap" would be executed, however carefully it is passed to
the script. Paths with such characters are therefore rejected before
DITA-OT is called.

Plugin installation: the plugin is copied to <DITA_HOME>/plugins/ and
reloaded with "dita install" (no argument). DITA-OT 4.4 does not detect a
newly copied plugin without this step ("[DOTA001F] '<transtype>' is not a
recognized transformation type", verified).

Usage:
  python build_pdf.py --input <root.ditamap> --output <output_folder> \\
      --plugin-source <path-to-plugin-folder> [--dita-ot <path>]
      [--filter <file.ditaval> | --no-filter]
      [--transtype aufweiss01-pdf] [--source-root <folder>] [--summary]

Return code: 1 if a path contains an unsafe character, the filter file is
missing, the log contains an E/F message, the DITA-OT process exits with a
non-zero code, or a source file was changed; otherwise 0.
"""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

MESSAGE_ID_PATTERN = re.compile(r"\[[A-Z]{4}\d{3}([EFW])\]")

# Parameter that keeps DITA-OT from overwriting source files (DITA-003).
SOURCE_PROTECTION_PARAMETER = "-Dclean-preprocess.use-result-filename=false"

# Characters that the start scripts of DITA-OT (bin/dita, bin/dita.bat) may
# interpret as commands or variables.
UNSAFE_CHARACTERS = "$`\"\r\n" + ("%&^|<>" if os.name == "nt" else "\\")

# File types covered by the checksum safety net.
SOURCE_SUFFIXES = (".dita", ".ditamap")


def find_dita_ot_executable(explicit_path):
    """
    Finds the dita executable on PATH (default in the composite action,
    which puts DITA-OT on PATH, see action.yml). --dita-ot is an explicit
    override, as in dita_validation.
    """
    if explicit_path:
        path = Path(explicit_path)
        if path.exists():
            return str(path)
        raise FileNotFoundError(f"--dita-ot path not found: {path}")

    for name in ("dita", "dita.bat"):
        found = shutil.which(name)
        if found:
            return found

    raise FileNotFoundError(
        "DITA-OT not found (neither on PATH nor given explicitly). "
        "Please specify --dita-ot."
    )


def install_plugin(dita_executable, plugin_source):
    """
    Copies the plugin folder to <DITA_HOME>/plugins/<name>. <DITA_HOME> is
    derived from the path of the dita executable (<DITA_HOME>/bin/dita).
    An existing older copy is replaced completely. Does NOT register the
    plugin with DITA-OT - see reload_plugins().
    """
    dita_home = Path(dita_executable).resolve().parent.parent
    plugin_source = Path(plugin_source)
    target = dita_home / "plugins" / plugin_source.name
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(plugin_source, target)
    return target


def reload_plugins(dita_executable):
    """
    Runs "dita install" without argument, which reloads the plugins from
    the plugins folder (including manually copied ones). Raises
    RuntimeError on failure instead of continuing - a following build would
    fail with [DOTA001F] anyway, but without a visible cause.
    """
    result = subprocess.run(
        [str(dita_executable), "install"],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"Plugin reload ('dita install') failed "
            f"(exit code {result.returncode}):\n"
            f"{result.stdout}\n{result.stderr}"
        )
    return result


def check_safe_path(label, path):
    """
    Raises ValueError if a path contains a character that the start script
    of DITA-OT could execute. The path is printed with "?" instead of
    anything but harmless characters, so that it cannot act as a workflow
    command in the log.
    """
    if any(character in UNSAFE_CHARACTERS for character in str(path)):
        shown = re.sub(r"[^\w ./\\:()-]", "?", str(path))
        raise ValueError(
            f"{label}: the path contains characters that are not allowed "
            f"({shown}). Please rename the file or folder."
        )


def is_interactive():
    """
    True if somebody can answer a question: input and output are a window
    and the run is not part of a pipeline (GitHub sets CI=true).
    """
    if os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"):
        return False
    return bool(sys.stdin and sys.stdin.isatty()
                and sys.stdout and sys.stdout.isatty())


def ask_for_filter(ditamap):
    """
    Asks for the filter file. A file contents/filters/<name of the main
    map>.ditaval is only suggested, never used without confirmation.
    Other names are looked up as a path first, then in the filters folder.
    Returns a Path, or None for a build without a filter.
    """
    ditamap = Path(ditamap)
    filters_folder = ditamap.parent / "filters"
    suggestion = filters_folder / (ditamap.stem + ".ditaval")

    if suggestion.is_file():
        print(f"Filter file with the name of the main map: {suggestion}")
        while True:
            answer = input("Use this filter? [Y/n] ").strip().lower()
            if answer in ("", "y", "yes"):
                return suggestion
            if answer in ("n", "no"):
                break
            print("Please answer y or n.")

    while True:
        answer = input(
            "Name of another filter file [Enter = no filter]: "
        ).strip().strip('"').strip()
        if not answer:
            return None
        for candidate in (Path(answer), filters_folder / answer):
            if candidate.is_file():
                return candidate
        print(f"File not found: {answer}")
        available = sorted(p.name for p in filters_folder.glob("*.ditaval"))
        if available:
            print(f"Available in {filters_folder}: {', '.join(available)}")


def determine_filter(filter_argument, no_filter, ditamap):
    """
    Returns the filter file as Path, or None for a build without a filter.
    Raises FileNotFoundError if --filter names a missing file.
    """
    if filter_argument:
        path = Path(filter_argument)
        if not path.is_file():
            raise FileNotFoundError(f"Filter file not found: {path}")
        return path
    if no_filter or not is_interactive():
        return None
    return ask_for_filter(ditamap)


def build_command(dita_executable, ditamap, output_dir, transtype, filter_file=None):
    """
    DITA-OT command line for the PDF build. Verbose mode (-v) is needed
    for message IDs in the log (protocol section 4); the source protection
    parameter is always set (DITA-012). filter_file is optional.
    """
    command = [
        str(dita_executable),
        "-i", str(ditamap),
        "-f", transtype,
        "-o", str(output_dir),
        SOURCE_PROTECTION_PARAMETER,
        "-v",
    ]
    if filter_file:
        command.append(f"--filter={filter_file}")
    return command


def run_pdf_build(dita_executable, ditamap, output_dir, transtype, filter_file=None):
    """
    Calls DITA-OT. Returns (log_text, returncode); log_text is stdout and
    stderr combined. The return code is kept (safety net for hard crashes
    without message ID).
    """
    result = subprocess.run(
        build_command(dita_executable, ditamap, output_dir, transtype, filter_file),
        capture_output=True, text=True
    )
    log_text = result.stdout + "\n" + result.stderr
    return log_text, result.returncode


def evaluate_log(log_text):
    """
    Searches the log for message IDs. Returns {"E": [...], "F": [...],
    "W": [...]} with the complete lines. Hard crashes without a message ID
    are deliberately not captured here - main() checks the exit code.
    """
    matches = {"E": [], "F": [], "W": []}
    for line in log_text.splitlines():
        match = MESSAGE_ID_PATTERN.search(line)
        if match:
            matches[match.group(1)].append(line.strip())
    return matches


def compute_checksums(source_root):
    """
    SHA-256 of every .dita/.ditamap file below source_root (recursive,
    including a submodule of B). Returns {relative path: checksum}; an
    empty dict if the folder does not exist.
    """
    source_root = Path(source_root)
    checksums = {}
    if not source_root.is_dir():
        return checksums
    for path in sorted(source_root.rglob("*")):
        if path.is_file() and path.suffix.lower() in SOURCE_SUFFIXES:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            checksums[path.relative_to(source_root).as_posix()] = digest
    return checksums


def find_changed_files(before, after):
    """
    Compares two checksum dicts. Returns a sorted list of
    (relative path, "modified" | "deleted" | "added").
    """
    changes = []
    for path in sorted(set(before) | set(after)):
        if path not in after:
            changes.append((path, "deleted"))
        elif path not in before:
            changes.append((path, "added"))
        elif before[path] != after[path]:
            changes.append((path, "modified"))
    return changes


def parse_args():
    parser = argparse.ArgumentParser(
        description="Builds a PDF with DITA-OT and the com.aufweiss01.pdf "
                    "plugin; evaluates message IDs, exit code and source "
                    "checksums."
    )
    parser.add_argument(
        "--input", required=True, metavar="ROOT_DITAMAP",
        help="Root map for the build, e.g. contents/project_content.ditamap "
             "(A, A+B) or contents/shared_content.ditamap (B only)."
    )
    parser.add_argument("--output", required=True, metavar="OUTPUT_FOLDER")
    parser.add_argument(
        "--dita-ot", metavar="PATH",
        help="Explicit dita executable. Omit to search PATH (default in "
             "the composite action)."
    )
    parser.add_argument(
        "--plugin-source", required=True, metavar="PATH",
        help="Path to the com.aufweiss01.pdf plugin folder in this repo."
    )
    filter_group = parser.add_mutually_exclusive_group()
    filter_group.add_argument(
        "--filter", metavar="DITAVAL",
        help="Filter file for the build, e.g. "
             "contents/filters/project_content.ditaval."
    )
    filter_group.add_argument(
        "--no-filter", action="store_true",
        help="Build without a filter and without asking."
    )
    parser.add_argument("--transtype", default="aufweiss01-pdf")
    parser.add_argument(
        "--source-root", metavar="FOLDER",
        help="Folder whose .dita/.ditamap files must stay unchanged. "
             "Default: folder of the input map."
    )
    parser.add_argument("--summary", action="store_true")
    return parser.parse_args()


def main():
    args = parse_args()

    try:
        dita_executable = find_dita_ot_executable(args.dita_ot)
    except FileNotFoundError as e:
        print(f"::error::{e}")
        return 1

    try:
        check_safe_path("Main map", args.input)
        check_safe_path("Output folder", args.output)
        filter_file = determine_filter(args.filter, args.no_filter, args.input)
        if filter_file:
            check_safe_path("Filter file", filter_file)
    except (FileNotFoundError, ValueError) as e:
        print(f"::error::{e}")
        return 1
    except (EOFError, KeyboardInterrupt):
        print()
        print("::error::Aborted: no answer to the question about the filter file.")
        return 1
    print(f"Main map: {args.input}")
    print(f"Filter: {filter_file if filter_file else 'no filter'}", flush=True)

    install_plugin(dita_executable, args.plugin_source)

    try:
        reload_plugins(dita_executable)
    except RuntimeError as e:
        print(f"::error::{e}")
        return 1

    source_root = Path(args.source_root) if args.source_root else Path(args.input).parent
    checksums_before = compute_checksums(source_root)

    log_text, returncode = run_pdf_build(
        dita_executable, args.input, args.output, args.transtype, filter_file
    )
    matches = evaluate_log(log_text)

    changed_files = find_changed_files(checksums_before, compute_checksums(source_root))

    has_message_id_error = bool(matches["E"] or matches["F"])
    process_failed = returncode != 0
    sources_changed = bool(changed_files)

    if (args.summary or matches["E"] or matches["F"] or matches["W"]
            or process_failed or sources_changed):
        print()
        print("-- PDF build log evaluation ---------------------------")
        for severity in ("E", "F", "W"):
            for line in matches[severity]:
                print(f"[{severity}] {line}")
        print(f"   E: {len(matches['E'])}  F: {len(matches['F'])}  W: {len(matches['W'])}")
        print(f"   DITA-OT exit code: {returncode}")
        print(f"   Source files checked: {len(checksums_before)} (below {source_root})")
        print("--------------------------------------------------------")

    if sources_changed:
        print("ERROR  Source files were changed during the DITA-OT run:")
        for path, kind in changed_files:
            print(f"   {kind}: {source_root / path}")
        print(
            "   Restore them before committing: 'git restore <file>', "
            "inside the submodule of B 'git submodule update --force'."
        )

    if has_message_id_error or process_failed or sources_changed:
        reasons = []
        if has_message_id_error:
            reasons.append("E/F message in log")
        if process_failed:
            reasons.append(f"exit code {returncode} != 0")
        if sources_changed:
            reasons.append(f"{len(changed_files)} source file(s) changed")
        print(f"ERROR  PDF build blocked ({', '.join(reasons)}).")

        if process_failed and not has_message_id_error:
            print(
                "WARNING  Process aborted without a recognizable message "
                "ID - probably an Ant/Java exception. Full log:"
            )
            print(log_text)

        return 1

    print("OK  PDF build: no E/F message, exit code 0, sources unchanged.")
    return 0


if __name__ == "__main__":
    try:
        rc = main()
    except Exception as e:
        print(f"::error::build_pdf.py aborted - unexpected error: {e}")
        rc = 1
    sys.exit(rc)
