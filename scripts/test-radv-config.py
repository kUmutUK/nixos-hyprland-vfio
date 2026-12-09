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
PFP_PACKAGE = (ROOT / "nixos/mesa-radv-pfp.nix").read_text(encoding="utf-8")
CHECK_WORKFLOW = (ROOT / ".github/workflows/check.yml").read_text(encoding="utf-8")
FULL_SYSTEM_BUILD = (ROOT / ".github/workflows/full-system-build.yml").read_text(encoding="utf-8")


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
    re.search(r"\bpackage\s*=\s*mesaRadvPfp\.mesa64\s*;", graphics) is not None,
    "64-bit graphics package is the patched Mesa derivation",
)
require(
    re.search(r"\bpackage32\s*=\s*mesaRadvPfp\.mesa32\s*;", graphics) is not None,
    "32-bit graphics package is the matching patched i686 Mesa derivation",
)

require(
    'mesaRadvPfp = import ../../mesa-radv-pfp.nix { inherit pkgs; };' in CONFIG,
    "host imports the repository-pinned RADV-PFP Mesa package expression",
)
require(
    'url = "https://archive.mesa3d.org/mesa-26.3.1.tar.xz";' in PFP_PACKAGE
    and 'hash = "sha256-Tk5Djqx7hAqTg5iMu3wI2tgEHaVEuTGfwm0xn6c0iWE=";' in PFP_PACKAGE
    and 'version = "26.3.1-radv-pfp";' in PFP_PACKAGE,
    "the exact Mesa 26.3.1 source archive is checksum-pinned",
)
require(
    'mesa64 = patchMesa pkgs.mesa;' in PFP_PACKAGE
    and 'mesa32 = patchMesa pkgs.pkgsi686Linux.mesa;' in PFP_PACKAGE,
    "the same PFP patch function supplies both system graphics ABIs",
)
require(
    'Path("src/amd/vulkan/radv_cs.c")' in PFP_PACKAGE
    and "AC_BARRIER_PFP_SYNC_ME" in PFP_PACKAGE
    and "AMD_IP_GFX" in PFP_PACKAGE,
    "the RDNA2 PFP_SYNC_ME restoration is applied in RADV cache flush",
)
require(
    "/home/localhost/radv-pfp" not in PFP_PACKAGE
    and "hardware.graphics.package" not in PFP_PACKAGE,
    "the system package has no user-local install prefix or recursive host selection",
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
    and "Patched RADV-PFP source and package" in GAMING
    and "sha256-Tk5Djqx7hAqTg5iMu3wI2tgEHaVEuTGfwm0xn6c0iWE=" in GAMING,
    "gaming guide documents explicit builds and the pinned system-wide PFP package",
)

require(
    not re.search(r"(?m)^\s*nix build\b", CHECK_WORKFLOW)
    and "'.#packages.x86_64-linux.mesa-radv.drvPath'" in CHECK_WORKFLOW
    and "'.#packages.x86_64-linux.mesa-radv-32.drvPath'" in CHECK_WORKFLOW
    and "'.#packages.x86_64-linux.lsfg-vk-v2.drvPath'" in CHECK_WORKFLOW
    and "'.#packages.x86_64-linux.mako-renderer.drvPath'" in CHECK_WORKFLOW
    and "'.#packages.x86_64-linux.helium.drvPath'" in CHECK_WORKFLOW
    and "'.#packages.x86_64-linux.kernel-manager.drvPath'" in CHECK_WORKFLOW
    and "easyanticheat-eos.package.drvPath" in CHECK_WORKFLOW
    and "nix build --no-link --show-trace --no-update-lock-file" in FULL_SYSTEM_BUILD
    and ".#nixosConfigurations.nixos.config.system.build.toplevel" in FULL_SYSTEM_BUILD,
    "normal CI evaluates RADV and pinned application derivations without compiling packages; the separate full-system workflow retains the complete build",
)

print("All Mesa/RADV configuration regression checks passed.")
