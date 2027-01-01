#!/usr/bin/env python3
"""Check whether a checkout contains the minimum tracked Godot launch sources.

This is a source handoff check, not a Godot import or gameplay test.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import subprocess
import sys


def git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        errors="surrogateescape",
        check=False,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Check tracked Godot project and main scene sources.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    root = args.root.resolve()
    if not root.is_dir():
        print("ERROR: --root must be an existing directory.", file=sys.stderr)
        return 2
    try:
        top = git(root, "rev-parse", "--show-toplevel")
    except OSError as exc:
        print(f"ERROR: cannot run Git: {exc}", file=sys.stderr)
        return 2
    if top.returncode != 0 or Path(top.stdout.rstrip("\r\n")).resolve() != root:
        print("ERROR: --root must be the root of a Git checkout.", file=sys.stderr)
        return 2

    listing = git(root, "ls-files", "--cached", "-z")
    if listing.returncode != 0:
        print("ERROR: cannot inspect Git index.", file=sys.stderr)
        return 2
    tracked = set(listing.stdout.split("\0")) - {""}
    # Unmerged index entries are not a usable tracked source handoff.
    conflicts = git(root, "ls-files", "--unmerged", "-z")
    if conflicts.returncode != 0:
        print("ERROR: cannot inspect Git index for merge conflicts.", file=sys.stderr)
        return 2
    if conflicts.stdout:
        print("FAIL: Git index contains unresolved merge conflicts; resolve them before checking source handoff.")
        return 1
    failures = 0
    project = root / "project.godot"
    if project.is_symlink() or not project.is_file() or project.stat().st_size == 0:
        print("FAIL: project.godot is missing or empty, or is a symbolic link.")
        failures += 1
    elif "project.godot" not in tracked:
        print("FAIL: project.godot exists locally but is not tracked by Git.")
        failures += 1
    else:
        print("OK: project.godot exists and is tracked.")

    scenes = sorted(
        path for path in tracked
        if Path(path).suffix.lower() in {".tscn", ".scn"} and (root / path).is_file()
        and not any((root / parent).is_symlink() for parent in (Path(path), *Path(path).parents))
        and (root / path).resolve().is_relative_to(root)
        and (root / path).stat().st_size > 0
    )
    if not scenes:
        print("FAIL: no tracked Godot .tscn or .scn scene exists in this checkout.")
        failures += 1
    else:
        print(f"OK: {len(scenes)} tracked Godot scene(s) found.")

    if not project.is_symlink() and project.is_file() and project.stat().st_size:
        try:
            config = project.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as exc:
            print(f"ERROR: cannot read project.godot as UTF-8: {exc}", file=sys.stderr)
            return 2
        match = re.search(r'^\s*run/main_scene\s*=\s*"([^"]+)"', config, re.MULTILINE)
        if not match:
            print("FAIL: project.godot does not specify a quoted run/main_scene.")
            failures += 1
        elif match.group(1).startswith("res://"):
            main_scene = match.group(1)[6:]
            if main_scene not in scenes:
                print(f"FAIL: configured main scene is missing or untracked: {main_scene}")
                failures += 1
            else:
                print(f"OK: configured main scene is tracked: {main_scene}")
        elif match.group(1).startswith("uid://"):
            print("WARN: UID-based main scene needs Godot Editor resolution; cannot verify its target here.")
        else:
            print("FAIL: unsupported run/main_scene reference; inspect in Godot Editor.")
            failures += 1

    print("NOTE: passing this check does not prove the project imports or gameplay works in Godot, or that local sources have been pushed to remote main.")
    if failures:
        print(f"Result: {failures} source handoff issue(s); do not describe remote main as runnable.")
        return 1
    print("Result: minimum tracked launch sources present in the local checkout; perform a Godot Editor launch test.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
