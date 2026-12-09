#!/usr/bin/env python3
"""Regression checks for the host's system-wide Mesa/RADV package contract."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = (ROOT / "nixos/hosts/nixos/configuration.nix").read_text(encoding="utf-8")
HOME = (ROOT / "nixos/hosts/nixos/home.nix").read_text(encoding="utf-8")
FLAKE = (ROOT / "nixos/flake.nix").read_text(encoding="utf-8")
GAMING = (ROOT / "docs/GAMING.md").read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FAIL: {message}")
    print(f"PASS: {message}")


graphics_match = re.search(
    r"hardware\.graphics\s*=\s*\{(?P<body>.*?)\n\s*\};",
    CONFIG,
    re.DOTALL,
)
require(graphics_match is not None, "host declares one grouped hardware.graphics package set")
graphics = graphics_match.group("body") if graphics_match else ""
require(re.search(r"\benable\s*=\s*true\s*;", graphics) is not None, "64-bit graphics are enabled")
require(re.search(r"\benable32Bit\s*=\s*true\s*;", graphics) is not None, "32-bit graphics are enabled")
require(
    re.search(r"\bpackage\s*=\s*pkgs\.mesa\s*;", graphics) is not None,
    "64-bit graphics package is the root-Nixpkgs Mesa package",
)
require(
    re.search(r"\bpackage32\s*=\s*pkgs\.pkgsi686Linux\.mesa\s*;", graphics) is not None,
    "32-bit graphics package is the matching i686 Mesa package",
)

variables_match = re.search(
    r"environment\.variables\s*=\s*\{(?P<body>.*?)\n\s*\};",
    CONFIG,
    re.DOTALL,
)
require(variables_match is not None, "graphics environment variables have a single system-wide declaration")
variables = variables_match.group("body") if variables_match else ""


def string_value(name: str, body: str) -> str | None:
    match = re.search(
        r"^\s*" + re.escape(name) + r'\s*=\s*"([^"]+)"\s*;',
        body,
        re.MULTILINE,
    )
    return match.group(1) if match else None


require(string_value("AMD_VULKAN_ICD", variables) == "RADV", "RADV is selected as the system Vulkan ICD")
require(
    string_value("RADV_PERFTEST", variables) == "gpl",
    "RADV_PERFTEST contains only gpl and does not re-enable nggc",
)
require(
    string_value("MESA_SHADER_CACHE_MAX_SIZE", variables) == "12G",
    "Mesa disk shader cache limit is 12 GiB",
)
require(
    len(re.findall(r"^\s*AMD_VULKAN_ICD\s*=", CONFIG, re.MULTILINE)) == 1
    and len(re.findall(r"^\s*RADV_PERFTEST\s*=", CONFIG, re.MULTILINE)) == 1
    and len(re.findall(r"^\s*MESA_SHADER_CACHE_MAX_SIZE\s*=", CONFIG, re.MULTILINE)) == 1,
    "RADV and Mesa environment variables are not duplicated in the NixOS host config",
)
require(
    not re.search(
        r"^\s*(AMD_VULKAN_ICD|RADV_PERFTEST|MESA_SHADER_CACHE_MAX_SIZE)\s*=",
        HOME,
        re.MULTILINE,
    ),
    "Home Manager does not shadow the system-wide Mesa/RADV variables",
)

require(
    re.search(r'LOW_LATENCY_LAYER\s*=\s*"1"\s*;', CONFIG) is not None,
    "the global low-latency layer remains enabled",
)
require(
    re.search(r"^\s*LOW_LATENCY_LAYER_REFLEX\s*=", CONFIG, re.MULTILINE) is None,
    "Reflex is not forced globally",
)
require(
    re.search(r"^\s*(LARP_ALLOCATOR_RETIRE|VK_ICD_FILENAMES)\s*=", CONFIG, re.MULTILINE) is None,
    "experimental LARP allocator and local ICD overrides are not globalized",
)

require(
    re.search(
        r"mesa-radv\s*=\s*self\.nixosConfigurations\.nixos\.config\.hardware\.graphics\.package\s*;",
        FLAKE,
    ) is not None,
    "64-bit build alias resolves to the actual host-selected graphics package",
)
require(
    re.search(
        r"mesa-radv-32\s*=\s*self\.nixosConfigurations\.nixos\.config\.hardware\.graphics\.package32\s*;",
        FLAKE,
    ) is not None,
    "32-bit build alias resolves to the actual host-selected graphics package",
)
require(
    "nix build --no-link .#mesa-radv .#mesa-radv-32" in GAMING
    and "Experimental RADV-PFP build boundary" in GAMING
    and "source commit" in GAMING,
    "gaming guide documents explicit builds and the unpromoted PFP provenance boundary",
)

print("All Mesa/RADV configuration regression checks passed.")
