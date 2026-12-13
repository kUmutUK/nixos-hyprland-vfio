#!/usr/bin/env python3
"""Read-only host and source audit for the Courbet HarmonyOS build environment."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

REQUIRED_TOOLS = (
    "git", "curl", "unzip", "debugfs", "clang", "ld.lld", "llvm-strip",
    "meson", "ninja", "aarch64-linux-gnu-gcc", "aarch64-linux-gnu-ld",
    "arm-linux-gnueabi-gcc",
)
PYTHON_MODULES = ("brotli", "mako", "yaml")
EROFS_TOOLS = ("extract.erofs", "mkfs.erofs", "fsck.erofs", "dump.erofs", "debugfs")
MINIMUM_FREE_BYTES = 25 * 1024**3


def report(ok: bool, label: str, detail: str) -> None:
    marker = "OK" if ok else "MISSING"
    print(f"[{marker:7}] {label}: {detail}")


def audit_source(source: Path) -> list[str]:
    blockers: list[str] = []
    if not source.is_dir():
        print(f"[WARN   ] Courbet source checkout not found: {source}")
        print("          Run courbet-hmos-fetch-sources after entering the Nix devShell.")
        return blockers

    builder = source / "lib/builder.py"
    entry = source / "hmos2sweet.py"
    if not builder.is_file() or not entry.is_file():
        print(f"[WARN   ] {source} does not look like an hmos-courbet checkout.")
        return blockers

    builder_text = builder.read_text(encoding="utf-8", errors="replace")
    if "hardware=sweet" in builder_text:
        blockers.append("boot command line still identifies the device as hardware=sweet")
    if "xiaomi-sdmmagpie.dtb" in builder_text:
        blockers.append("boot image builder still embeds the Sweet sdmmagpie DTB")

    core_patch = source / "patches/00-core/patch.json"
    if core_patch.is_file():
        core_text = core_patch.read_text(encoding="utf-8", errors="replace")
        if "fstab.sweet" in core_text:
            blockers.append("core patch still installs a Sweet-specific fstab")

    kernel_script = source / "build/build_kernel.sh"
    if kernel_script.is_file():
        kernel_text = kernel_script.read_text(encoding="utf-8", errors="replace")
        if "vendor/sweet.config" in kernel_text or "xiaomi-sdmmagpie" in kernel_text:
            blockers.append("kernel build script still uses Sweet configuration or DTB names")

    geometry = source / "patches/12-display-geometry/hook.py"
    if geometry.is_file():
        text = geometry.read_text(encoding="utf-8", errors="replace")
        if "444 26 192 52" in text or '"dpi": "460"' in text:
            blockers.append("display geometry patch still contains Sweet panel/cutout values")

    gpu_patch = source / "patches/11-gpu-mesa/patch.json"
    if gpu_patch.is_file():
        try:
            data = json.loads(gpu_patch.read_text(encoding="utf-8"))
            removes_vulkan = any(
                "vulkan" in entry.lower()
                for entry in data.get("vendor_remove", [])
            )
            if removes_vulkan:
                print("[INFO   ] GPU patch removes a Vulkan ICD; this is GLES/Freedreno-only.")
        except (OSError, json.JSONDecodeError):
            print("[WARN   ] Could not parse patches/11-gpu-mesa/patch.json.")

    refresh_patch = source / "patches/13-refresh-120hz/patch.json"
    if refresh_patch.is_file():
        try:
            refresh = json.loads(refresh_patch.read_text(encoding="utf-8"))
            if refresh.get("default") is True:
                blockers.append("Sweet 120 Hz refresh patch is enabled by default; Courbet target is 90 Hz")
        except (OSError, json.JSONDecodeError):
            print("[WARN   ] Could not parse patches/13-refresh-120hz/patch.json.")

    if blockers:
        print("[PORT   ] Source checkout has Courbet adaptation work remaining:")
        for item in blockers:
            print(f"          - {item}")
    else:
        print("[PORT   ] No known Sweet markers detected by this limited source audit.")
    print("          This text-level audit is not proof of a bootable ROM.")
    return blockers


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        type=Path,
        default=Path(os.environ.get(
            "COURBET_HMOS_SOURCE", Path.home() / "src/courbet-hmos/hmos-courbet"
        )),
        help="path to qualixxe/hmos-courbet checkout",
    )
    parser.add_argument(
        "--work",
        type=Path,
        default=Path(os.environ.get("WORK", Path.home() / ".cache/courbet-hmos/work")),
        help="build/work path used for the disk-space check",
    )
    parser.add_argument("--json", action="store_true", help="print machine-readable environment summary")
    args = parser.parse_args()

    missing_tools = []
    for tool in REQUIRED_TOOLS:
        path = shutil.which(tool)
        report(path is not None, tool, path or "not found in PATH")
        if path is None:
            missing_tools.append(tool)

    missing_modules = []
    for module in PYTHON_MODULES:
        found = importlib.util.find_spec(module) is not None
        report(found, f"python:{module}", "importable" if found else "not installed")
        if not found:
            missing_modules.append(module)

    source = args.source.expanduser()
    work = args.work.expanduser()
    try:
        work.mkdir(parents=True, exist_ok=True)
        free_bytes = shutil.disk_usage(work).free
        report(
            free_bytes >= MINIMUM_FREE_BYTES,
            "free-space",
            f"{free_bytes / 1024**3:.1f} GiB free (recommended minimum: 25 GiB)",
        )
    except OSError as exc:
        report(False, "work-directory", str(exc))
        free_bytes = 0

    source_blockers = audit_source(source)
    tools_dir = source / "tools/bin"
    missing_erofs = [
        tool for tool in EROFS_TOOLS
        if not (tools_dir / tool).is_file() and shutil.which(tool) is None
    ]
    if missing_erofs:
        print("[SETUP  ] EROFS tools not all present: " + ", ".join(missing_erofs))
        print("          After fetching the pinned source, run its tools/fetch_tools.sh once.")

    for name in ("adb", "fastboot"):
        path = shutil.which(name)
        report(path is not None, f"optional:{name}", path or "not found (not required for source builds)")

    ready = not missing_tools and not missing_modules
    print("\nBuild toolchain: " + ("READY" if ready else "INCOMPLETE"))
    print("Safety: read-only audit apart from creating the selected work directory.")
    print("        No ROM download, bootloader unlock, flash, erase or phone partition write is performed.")

    if args.json:
        print(json.dumps({
            "ready": ready,
            "missing_tools": missing_tools,
            "missing_python_modules": missing_modules,
            "free_bytes": free_bytes,
            "source": str(source),
            "source_adaptation_warnings": source_blockers,
            "missing_erofs_tools": missing_erofs,
        }, indent=2))

    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
