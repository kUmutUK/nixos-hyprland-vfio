#!/usr/bin/env python3
"""Regression checks for the host's system-wide Mesa/RADV package contract."""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = (ROOT / "nixos/hosts/nixos/configuration.nix").read_text(encoding="utf-8")
HOME = (ROOT / "nixos/hosts/nixos/home.nix").read_text(encoding="utf-8")
FLAKE = (ROOT / "nixos/flake.nix").read_text(encoding="utf-8")
GAMING = (ROOT / "docs/GAMING.md").read_text(encoding="utf-8")
PFP_PACKAGE = (ROOT / "nixos/mesa-radv-pfp.nix").read_text(encoding="utf-8")
PATCH_SOURCE = (ROOT / "scripts/apply-radv-pfp.py").read_text(encoding="utf-8")
PATCH_SCRIPT = ROOT / "scripts/apply-radv-pfp.py"
CHECK_WORKFLOW = (ROOT / ".github/workflows/check.yml").read_text(encoding="utf-8")
FULL_SYSTEM_BUILD = (ROOT / ".github/workflows/full-system-build.yml").read_text(encoding="utf-8")
MESA_CACHE_WORKFLOW = (ROOT / ".github/workflows/cache-mesa-radv.yml").read_text(encoding="utf-8")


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
    'patchScript =' in PFP_PACKAGE
    and 'builtins.pathExists ./scripts/apply-radv-pfp.py' in PFP_PACKAGE
    and '../scripts/apply-radv-pfp.py' in PFP_PACKAGE
    and '${pkgs.python3}/bin/python3 ${patchScript}' in PFP_PACKAGE,
    "the Nix Mesa derivation resolves the patch helper in both checkout and deployed Flake layouts",
)
require(
    PATCH_SCRIPT.is_file()
    and 'SOURCE_PATH = Path("src/amd/vulkan/radv_cs.c")' in PATCH_SOURCE
    and "AC_BARRIER_PFP_SYNC_ME" in PATCH_SOURCE
    and "AMD_IP_GFX" in PATCH_SOURCE,
    "the tested helper contains the RDNA2 PFP_SYNC_ME RADV cache-flush patch",
)

def run_patch_fixture(source: str) -> tuple[int, str, str]:
    """Run the real Nix build helper against an isolated Mesa-like source tree."""
    with tempfile.TemporaryDirectory(prefix="radv-pfp-regression-") as temporary:
        workdir = Path(temporary)
        source_path = workdir / "src/amd/vulkan/radv_cs.c"
        source_path.parent.mkdir(parents=True)
        source_path.write_text(source, encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(PATCH_SCRIPT)],
            cwd=workdir,
            text=True,
            capture_output=True,
            check=False,
        )
        return result.returncode, source_path.read_text(encoding="utf-8"), result.stdout + result.stderr


sample_function = """void radv_cs_emit_cache_flush(struct radv_cmd_buffer *cs, unsigned flush_bits)
{
   (void)cs;
   (void)flush_bits;
}
"""
sample_source = "#include <stdint.h>\n\nvoid unrelated(void) {}\n\n" + sample_function
patch_status, patched_source, patch_output = run_patch_fixture(sample_source)
require(
    patch_status == 0
    and "RADV PFP_SYNC_ME patch applied." in patch_output
    and patched_source.count("Restore PFP_SYNC_ME") == 1
    and "if (cs->hw_ip == AMD_IP_GFX &&" in patched_source
    and "flush_bits |= AC_BARRIER_PFP_SYNC_ME;" in patched_source,
    "the helper inserts the PFP_SYNC_ME restoration into the unique cache-flush function",
)
second_status, second_source, second_output = run_patch_fixture(patched_source)
require(
    second_status != 0
    and second_source == patched_source
    and "already present" in second_output,
    "the helper fails closed without rewriting an already-patched source tree",
)
missing_source = "void unrelated(void) {}\n"
missing_status, missing_after, missing_output = run_patch_fixture(missing_source)
require(
    missing_status != 0
    and missing_after == missing_source
    and "found 0" in missing_output,
    "the helper rejects a missing RADV cache-flush function without modifying source",
)
duplicate_source = sample_function + "\n" + sample_function
duplicate_status, duplicate_after, duplicate_output = run_patch_fixture(duplicate_source)
require(
    duplicate_status != 0
    and duplicate_after == duplicate_source
    and "found 2" in duplicate_output,
    "the helper rejects ambiguous duplicate RADV function definitions without modifying source",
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
    and "workflow_dispatch:" in MESA_CACHE_WORKFLOW
    and "if: ${{ github.ref == 'refs/heads/main' }}" in MESA_CACHE_WORKFLOW
    and "'.#mesa-radv^*'" in MESA_CACHE_WORKFLOW
    and "'.#mesa-radv-32^*'" in MESA_CACHE_WORKFLOW
    and "cache64_drv" in MESA_CACHE_WORKFLOW
    and "selected64_drv" in MESA_CACHE_WORKFLOW
    and "cache32_drv" in MESA_CACHE_WORKFLOW
    and "selected32_drv" in MESA_CACHE_WORKFLOW
    and "mesa64_outputs" in MESA_CACHE_WORKFLOW
    and "mesa32_outputs" in MESA_CACHE_WORKFLOW
    and "nix --accept-flake-config build --fallback" in MESA_CACHE_WORKFLOW
    and "secrets.CACHIX_AUTH_TOKEN" in MESA_CACHE_WORKFLOW
    and "cachix-action" in MESA_CACHE_WORKFLOW
    and "pathsToPush:" in MESA_CACHE_WORKFLOW
    and "verify-cache:" in MESA_CACHE_WORKFLOW
    and "needs: push-mesa" in MESA_CACHE_WORKFLOW
    and "nix path-info --store" in MESA_CACHE_WORKFLOW
    and "config.system.build.toplevel" not in MESA_CACHE_WORKFLOW
    and "nix build --no-link --show-trace --no-update-lock-file" in FULL_SYSTEM_BUILD
    and ".#nixosConfigurations.nixos.config.system.build.toplevel" in FULL_SYSTEM_BUILD
    and "cache-mesa-radv.yml" in FULL_SYSTEM_BUILD
    and "Mesa caches (read-only)" in FULL_SYSTEM_BUILD,
    "normal CI evaluates Mesa without compiling it; the dedicated publisher builds and verifies both selected ABI outputs, and the separate full-system workflow retains the complete build",
)

print("All Mesa/RADV configuration regression checks passed.")
