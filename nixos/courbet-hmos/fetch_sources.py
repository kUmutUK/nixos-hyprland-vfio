#!/usr/bin/env python3
"""Fetch reviewed Courbet/HarmonyOS source revisions without modifying existing checkouts."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCK_FILE = HERE / "sources.lock.json"


def run_git(args: list[str], *, cwd: Path | None = None) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return result.stdout.strip()


def load_sources() -> dict:
    with LOCK_FILE.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if data.get("format") != 1 or not isinstance(data.get("sources"), dict):
        raise ValueError(f"Unsupported source-lock format: {LOCK_FILE}")
    return data["sources"]


def fetch_one(name: str, source: dict, root: Path) -> None:
    destination = root / source["directory"]
    revision = source["commit"]

    if destination.exists():
        if not (destination / ".git").exists():
            raise RuntimeError(
                f"{destination} exists but is not a Git checkout; leaving it untouched."
            )
        current = run_git(["rev-parse", "HEAD"], cwd=destination)
        if current == revision:
            print(f"[ok] {name}: already at {revision[:12]} ({destination})")
            return
        raise RuntimeError(
            f"{destination} is at {current[:12]}, expected {revision[:12]}. "
            "No reset, checkout, fetch or deletion was attempted; move it yourself "
            "or select another --dest directory."
        )

    temporary_parent = Path(tempfile.mkdtemp(prefix=f".{source['directory']}.", dir=root))
    temporary_checkout = temporary_parent / source["directory"]
    try:
        print(f"[clone] {source['repository']} @ {revision[:12]}")
        run_git(
            [
                "clone",
                "--filter=blob:none",
                "--no-checkout",
                "--quiet",
                source["url"],
                str(temporary_checkout),
            ]
        )
        run_git(["checkout", "--quiet", "--detach", revision], cwd=temporary_checkout)
        actual = run_git(["rev-parse", "HEAD"], cwd=temporary_checkout)
        if actual != revision:
            raise RuntimeError(f"Revision verification failed: {actual} != {revision}")
        temporary_checkout.rename(destination)
        print(f"[ok] {name}: pinned checkout created at {destination}")
    finally:
        shutil.rmtree(temporary_parent, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch pinned Courbet HarmonyOS sources (no OTA or firmware downloads)."
    )
    parser.add_argument(
        "--dest",
        type=Path,
        default=Path(os.environ.get("COURBET_HMOS_SOURCES", Path.home() / "src/courbet-hmos")),
        help="source checkout directory (default: ~/src/courbet-hmos)",
    )
    parser.add_argument(
        "--only",
        action="append",
        choices=("hmos-courbet", "hmos2sweet", "mainline-courbet"),
        help="fetch only this source; may be repeated",
    )
    parser.add_argument("--list", action="store_true", help="show pinned revisions without fetching")
    args = parser.parse_args()

    try:
        sources = load_sources()
        names = args.only or list(sources)
        if args.list:
            for name in names:
                item = sources[name]
                print(f"{name:18} {item['commit']}  {item['role']}")
            return 0

        if shutil.which("git") is None:
            raise RuntimeError("git was not found; enter the courbet-hmos Nix devShell first.")

        root = args.dest.expanduser().resolve()
        root.mkdir(parents=True, exist_ok=True)
        for name in names:
            fetch_one(name, sources[name], root)

        print(f"\nPinned sources are available under: {root}")
        print("No HarmonyOS OTA, Android ROM, firmware, or phone partition was downloaded or changed.")
        return 0
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
