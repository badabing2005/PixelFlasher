#!/usr/bin/env python

# This file is part of PixelFlasher https://github.com/badabing2005/PixelFlasher
#
# Copyright (C) 2026 Badabing2005
# SPDX-FileCopyrightText: 2025 Badabing2005
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# This program is free software: you can redistribute it and/or modify it under
# the terms of the GNU Affero General Public License as published by the Free
# Software Foundation, either version 3 of the License, or (at your option) any
# later version.
#
# This program is distributed in the hope that it will be useful, but WITHOUT
# ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
# FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero General Public License
# for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.
#
# Also add information on how to contact you by electronic and paper mail.
#
# If your software can interact with users remotely through a computer network,
# you should also make sure that it provides a way for users to get its source.
# For example, if your program is a web application, its interface could
# display a "Source" link that leads users to an archive of the code. There are
# many ways you could offer source, and different solutions will be better for
# different programs; see section 13 for the specific requirements.
#
# You should also get your employer (if you work as a programmer) or school, if
# any, to sign a "copyright disclaimer" for the program, if necessary. For more
# information on this, and how to apply and follow the GNU AGPL, see
# <https://www.gnu.org/licenses/>.

"""Audit translation catalogs against the English reference, Python source, and placeholders."""

import argparse
import ast
from collections import Counter, defaultdict
from pathlib import Path
import re
import sys

import polib


DEFAULT_SOURCE_EXCLUDE = {
    "avbtool.py",
    "images.py",
    "update_metadata_pb2.py",
    "encode-bitmaps.py",
    "set_version.py",
    "check_translations.py",
    "compile_po.py",
    "i18n.py",
}

PLACEHOLDER_RE = re.compile(
    r"%(?:\([^)]+\))?[#0\- +]?(?:\d+|\*)?(?:\.(?:\d+|\*))?[hlL]?[diouxXeEfFgGcrsa%]|\{[^{}]*\}"
)


# -----------------------------------------------
#           entry_key function
# -----------------------------------------------
def entry_key(entry):
    return (entry.msgctxt or None, entry.msgid, entry.msgid_plural or None)


# -----------------------------------------------
#           format_key function
# -----------------------------------------------
def format_key(key):
    context, msgid, plural = key
    parts = [msgid]
    if plural:
        parts.append(f"[plural: {plural}]")
    if context:
        parts.append(f"(context: {context})")
    return " ".join(parts)


# -----------------------------------------------
#           load_entries function
# -----------------------------------------------
def load_entries(po_path):
    try:
        catalog = polib.pofile(str(po_path))
    except (OSError, IOError) as exc:
        sys.exit(f"Failed reading {po_path}: {exc}")
    return [entry for entry in catalog if not entry.obsolete]


# -----------------------------------------------
#           extract_placeholders function
# -----------------------------------------------
def extract_placeholders(text):
    return sorted(PLACEHOLDER_RE.findall(text))


# -----------------------------------------------
#           analyze_catalogs function
# -----------------------------------------------
def analyze_catalogs(locale_dir, reference_path):
    reference_entries = load_entries(reference_path)
    reference_keys = {entry_key(entry) for entry in reference_entries}

    reports = []
    for po_path in sorted(locale_dir.rglob("pixelflasher.po")):
        if po_path.resolve() == reference_path.resolve():
            continue
        target_entries = load_entries(po_path)
        target_keys = [entry_key(entry) for entry in target_entries]

        missing = sorted(reference_keys.difference(target_keys))
        extra = sorted(set(target_keys).difference(reference_keys))
        duplicates = sorted({key for key, count in Counter(target_keys).items() if count > 1})

        if missing or duplicates or extra:
            reports.append((po_path, missing, duplicates, extra))

    return reports


# -----------------------------------------------
#           analyze_placeholders function
# -----------------------------------------------
def analyze_placeholders(locale_dir, reference_path):
    reports = []
    for po_path in sorted(locale_dir.rglob("pixelflasher.po")):
        if po_path.resolve() == reference_path.resolve():
            continue
        mismatches = []
        for entry in load_entries(po_path):
            if not entry.msgstr:
                continue
            expected = extract_placeholders(entry.msgid)
            actual = extract_placeholders(entry.msgstr)
            if expected != actual:
                mismatches.append((entry.msgid, entry.msgstr, expected, actual))
        if mismatches:
            reports.append((po_path, mismatches))
    return reports


# -----------------------------------------------
#           analyze_empty_translations function
# -----------------------------------------------
def analyze_empty_translations(locale_dir, reference_path):
    reports = []
    for po_path in sorted(locale_dir.rglob("pixelflasher.po")):
        if po_path.resolve() == reference_path.resolve():
            continue
        empty = [entry.msgid for entry in load_entries(po_path) if not entry.msgstr]
        if empty:
            reports.append((po_path, empty))
    return reports


# -----------------------------------------------
#           analyze_source_coverage function
# -----------------------------------------------
def analyze_source_coverage(source_dir, reference_path):
    reference_entries = load_entries(reference_path)
    reference_msgids = {entry.msgid for entry in reference_entries}

    code_msgids = defaultdict(list)
    non_literal_calls = []
    accidental_literals = []
    shadowed_underscore = []

    def check_shadowing(node, py_name, enclosing_binds):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            local_binds = []
            local_calls = []
            for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs:
                if arg.arg == "_":
                    local_binds.append(node.lineno)

            def scan(n):
                for child in ast.iter_child_nodes(n):
                    if isinstance(
                        child,
                        (
                            ast.FunctionDef,
                            ast.AsyncFunctionDef,
                            ast.ClassDef,
                            ast.Lambda,
                            ast.ListComp,
                            ast.SetComp,
                            ast.DictComp,
                            ast.GeneratorExp,
                        ),
                    ):
                        continue
                    if isinstance(child, ast.Name) and child.id == "_" and isinstance(child.ctx, (ast.Store, ast.Del)):
                        local_binds.append(child.lineno)
                    if isinstance(child, ast.Call) and isinstance(child.func, ast.Name) and child.func.id == "_":
                        local_calls.append(child.lineno)
                    scan(child)

            scan(node)
            new_binds = enclosing_binds + ([(node.name, sorted(set(local_binds)))] if local_binds else [])
            if local_calls and new_binds:
                shadowed_underscore.append((py_name, node.lineno, node.name, local_calls[:3], new_binds))
            for child in ast.iter_child_nodes(node):
                check_shadowing(child, py_name, new_binds)
        else:
            for child in ast.iter_child_nodes(node):
                check_shadowing(child, py_name, enclosing_binds)

    for py_path in sorted(source_dir.glob("*.py")):
        if py_path.name in DEFAULT_SOURCE_EXCLUDE:
            continue
        source = py_path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source, filename=str(py_path))
        check_shadowing(tree, py_path.name, [])
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                # Flag strings that appear to have an accidental gettext wrapper inside quotes
                # (e.g., "_(Verbose ...)" or "_(✅ ...)"), while ignoring regex capture groups like "_([0-9]+)-".
                if re.match(r"^_\([A-Za-z\s✅❌⚠️ℹ️]", node.value):
                    accidental_literals.append((py_path.name, node.lineno, node.value))
            elif isinstance(node, ast.Call):
                fn = node.func
                fn_name = fn.id if isinstance(fn, ast.Name) else (
                    fn.attr if isinstance(fn, ast.Attribute) else None
                )
                if fn_name in ("_", "translate_text", "get_text_in_language") and node.args:
                    arg0 = node.args[0]
                    if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                        code_msgids[arg0.value].append(f"{py_path.name}:{node.lineno}")
                    else:
                        non_literal_calls.append((py_path.name, node.lineno, ast.unparse(node)))

    missing_in_ref = sorted(set(code_msgids.keys()) - reference_msgids)
    unused_in_ref = sorted(reference_msgids - set(code_msgids.keys()))
    return {
        "missing_in_ref": [(msgid, code_msgids[msgid]) for msgid in missing_in_ref],
        "unused_in_ref": unused_in_ref,
        "non_literal_calls": sorted(non_literal_calls),
        "accidental_literals": sorted(accidental_literals),
        "shadowed_underscore": sorted(shadowed_underscore),
    }


# -----------------------------------------------
#           print_reports function
# -----------------------------------------------
def print_reports(reports):
    if not reports:
        print("All translation catalogs match the English reference.")
        return

    for po_path, missing, duplicates, extra in reports:
        print(f"== {po_path} ==")
        if missing:
            print("  Missing entries:")
            for key in missing:
                print(f"    - {format_key(key)}")
        if duplicates:
            print("  Duplicate entries:")
            for key in duplicates:
                print(f"    - {format_key(key)}")
        if extra:
            print("  Extra entries (not in English):")
            for key in extra:
                print(f"    - {format_key(key)}")
        print()


# -----------------------------------------------
#           print_placeholder_reports function
# -----------------------------------------------
def print_placeholder_reports(reports):
    if not reports:
        print("All translated entries have matching format placeholders.")
        return
    for po_path, mismatches in reports:
        print(f"== Placeholder mismatches in {po_path} ({len(mismatches)}) ==")
        for msgid, msgstr, expected, actual in mismatches:
            print(f"  msgid : {msgid!r} -> {expected}")
            print(f"  msgstr: {msgstr!r} -> {actual}")
        print()


# -----------------------------------------------
#           print_empty_reports function
# -----------------------------------------------
def print_empty_reports(reports):
    if not reports:
        print("All non-English catalogs are 100% translated (0 empty msgstr).")
        return
    for po_path, empty in reports:
        print(f"== Untranslated entries in {po_path} ({len(empty)}) ==")
        for msgid in empty:
            print(f"  - {msgid!r}")
        print()


# -----------------------------------------------
#           print_source_report function
# -----------------------------------------------
def print_source_report(report):
    missing = report["missing_in_ref"]
    unused = report["unused_in_ref"]
    non_lit = report["non_literal_calls"]
    accidental = report["accidental_literals"]
    shadowed = report.get("shadowed_underscore", [])

    if not any([missing, unused, non_lit, accidental, shadowed]):
        print("Python source _() calls match the English reference catalog cleanly.")
        return

    if missing:
        print(f"== Missing from English reference ({len(missing)}) ==")
        for msgid, locs in missing:
            print(f"  - {msgid!r} ({', '.join(locs[:3])})")
        print()
    if unused:
        print(f"== Unused in Python source ({len(unused)}) ==")
        for msgid in unused:
            print(f"  - {msgid!r}")
        print()
    if non_lit:
        print(f"== Non-literal _() calls ({len(non_lit)}) ==")
        for fname, lineno, expr in non_lit:
            print(f"  - {fname}:{lineno}: {expr}")
        print()
    if accidental:
        print(f"== Accidental '_(' inside string literals ({len(accidental)}) ==")
        for fname, lineno, val in accidental:
            print(f"  - {fname}:{lineno}: {val!r}")
        print()
    if shadowed:
        print(f"== Local '_' shadows gettext '_' ({len(shadowed)}) ==")
        for fname, lineno, func_name, call_lines, binds in shadowed:
            print(f"  - {fname}:{lineno} {func_name}(): calls _() at {call_lines} while '_' assigned in {binds}")
        print()


# -----------------------------------------------
#           parse_args function
# -----------------------------------------------
def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Compare translation catalogs against English.")
    parser.add_argument(
        "--locale-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "locale",
        help="Root locale directory containing language subfolders.",
    )
    parser.add_argument(
        "--reference",
        type=Path,
        default=Path(__file__).resolve().parent / "locale" / "en" / "LC_MESSAGES" / "pixelflasher.po",
        help="Path to the English reference pixelflasher.po file.",
    )
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="Project root containing Python source files (used with --check-source).",
    )
    parser.add_argument(
        "--check-source",
        action="store_true",
        help="Audit Python source _() calls against the English reference catalog.",
    )
    parser.add_argument(
        "--check-placeholders",
        action="store_true",
        help="Verify format specifiers (%%s, %%(name)s, {0}, etc.) match between msgid and msgstr.",
    )
    parser.add_argument(
        "--check-empty",
        action="store_true",
        help="Report untranslated (empty msgstr) entries in non-English catalogs.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Run all checks (catalog parity, source coverage, placeholders, and empty entries).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with non-zero status code if any issues are found.",
    )
    return parser.parse_args(argv)


# ============================================================================
#                               Function Main
# ============================================================================
def main(argv=None):
    args = parse_args(argv)
    locale_dir = args.locale_dir
    reference_path = args.reference

    if not reference_path.is_file():
        sys.exit(f"Reference catalog not found: {reference_path}")
    if not locale_dir.is_dir():
        sys.exit(f"Locale directory not found: {locale_dir}")

    has_issues = False

    reports = analyze_catalogs(locale_dir, reference_path)
    print_reports(reports)
    if reports:
        has_issues = True

    if args.check_placeholders or args.all:
        placeholder_reports = analyze_placeholders(locale_dir, reference_path)
        print_placeholder_reports(placeholder_reports)
        if placeholder_reports:
            has_issues = True

    if args.check_source or args.all:
        source_report = analyze_source_coverage(args.source_dir, reference_path)
        print_source_report(source_report)
        if any(source_report.values()):
            has_issues = True

    if args.check_empty or args.all:
        empty_reports = analyze_empty_translations(locale_dir, reference_path)
        print_empty_reports(empty_reports)
        if empty_reports:
            has_issues = True

    if args.strict and has_issues:
        sys.exit(1)


if __name__ == "__main__":
    main()
