#!/usr/bin/env python3
"""Static regression checks for the isolated Courbet HarmonyOS Nix environment."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
HOST_NIXPKGS_REVISION = "f13cc2263db2091fb4650f8029eb334455cbde33"


class EnvironmentTests(unittest.TestCase):
    def test_source_revisions_are_full_commit_hashes(self) -> None:
        lock = json.loads((HERE / "sources.lock.json").read_text(encoding="utf-8"))
        self.assertEqual(lock["format"], 1)
        self.assertEqual(
            set(lock["sources"]),
            {"hmos-courbet", "hmos2sweet", "mainline-courbet"},
        )
        for name, source in lock["sources"].items():
            with self.subTest(source=name):
                self.assertRegex(source["commit"], r"^[0-9a-f]{40}$")
                self.assertTrue(source["url"].startswith("https://github.com/"))

    def test_nixpkgs_pin_matches_the_host_flake_revision_snapshot(self) -> None:
        child_lock = json.loads((HERE / "flake.lock").read_text(encoding="utf-8"))
        child_revision = child_lock["nodes"]["nixpkgs"]["locked"]["rev"]
        self.assertEqual(child_revision, HOST_NIXPKGS_REVISION)

    def test_tool_prefix_aliases_match_upstream_scripts(self) -> None:
        aliases = (HERE / "cross-tools.nix").read_text(encoding="utf-8")
        flake = (HERE / "flake.nix").read_text(encoding="utf-8")
        for prefix in ("aarch64-linux-gnu-", "arm-linux-gnueabi-"):
            with self.subTest(prefix=prefix):
                self.assertIn(prefix, aliases)
                self.assertIn(prefix, flake)

    def test_large_build_work_is_outside_repo_checkout(self) -> None:
        flake = (HERE / "flake.nix").read_text(encoding="utf-8")
        self.assertIn("$HOME/.cache}/courbet-hmos", flake)
        self.assertIn("$COURBET_HMOS_WORK/work", flake)
        self.assertNotIn("nixosConfigurations.", flake)

    def test_shell_does_not_run_phone_flash_commands(self) -> None:
        flake = (HERE / "flake.nix").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"(?im)^\s*(?:adb|fastboot)\s+flash\b", flake))
        self.assertNotIn("bootloader unlock", flake.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
