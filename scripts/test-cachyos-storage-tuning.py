#!/usr/bin/env python3
"""Regression checks for the CachyOS storage and memory policy port."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = (ROOT / "nixos/hosts/nixos/configuration.nix").read_text(encoding="utf-8")
HOST_SETTINGS = (ROOT / "nixos/hosts/nixos/host-settings.nix").read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FAIL: {message}")
    print(f"PASS: {message}")


for setting in (
    '"vm.swappiness" = 100;',
    '"vm.vfs_cache_pressure" = 50;',
    '"vm.dirty_background_ratio" = 3;',
    '"vm.dirty_ratio" = 10;',
    '"vm.page-cluster" = 0;',
):
    require(setting in CONFIG, f"host memory policy includes {setting}")

require(
    "Leave vm.swappiness at the kernel/NixOS default" not in CONFIG,
    "the old implicit swappiness policy is not left contradictory",
)


marker = "services.udev.extraRules = ''"
start = CONFIG.find(marker)
require(start >= 0, "host declares a readable grouped udev policy")
rules = ""
if start >= 0:
    end = CONFIG.find("\n  '';", start)
    require(end >= 0, "udev rule string is properly terminated")
    if end >= 0:
        rules = CONFIG[start + len(marker) : end]

nvme_start = HOST_SETTINGS.find("nvmeScheduler = lib.mkOption")
nvme_end = HOST_SETTINGS.find("kernelKcfi = lib.mkOption", nvme_start)
nvme_section = HOST_SETTINGS[nvme_start:nvme_end] if nvme_start >= 0 and nvme_end >= 0 else ""
require(
    'default = "none";' in nvme_section,
    "NVMe scheduler defaults to none, matching CachyOS Settings 1.4.9",
)
require(
    'ATTR{queue/scheduler}="${config.kumutuk.host.nvmeScheduler}"' in rules,
    "NVMe scheduler remains a host option rather than a hard-coded per-device override",
)
require(
    'KERNEL=="sd[a-z]*|mmcblk[0-9]*", ATTR{queue/rotational}=="0", ATTR{queue/scheduler}="mq-deadline"' in rules,
    "SATA SSD/eMMC devices use mq-deadline",
)
require(
    'KERNEL=="sd[a-z]*|mmcblk[0-9]*", ATTR{queue/rotational}=="1", ATTR{queue/scheduler}="bfq"' in rules,
    "rotational disks retain BFQ",
)
require(
    'ATTR{bdi/strict_limit}="1"' in rules
    and 'ATTR{bdi/max_bytes}="268435456"' in rules,
    "slow removable/HDD/SD media receive strict 256 MiB writeback caps",
)
require(
    'ENV{ID_BUS}=="usb"' in rules
    and 'ATTR{bdi/max_bytes}="16777216"' in rules
    and rules.find('ENV{ID_BUS}=="usb"') > rules.find('KERNEL=="mmcblk[0-9]*"'),
    "USB devices receive the final 16 MiB override after generic media rules",
)
writeback_marker = rules.find("# Cap dirty page cache")
require(writeback_marker >= 0, "slow-media writeback rules are present")
writeback_rules = rules[writeback_marker:] if writeback_marker >= 0 else ""
require(
    "nvme" not in writeback_rules.lower(),
    "writeback caps do not target NVMe devices such as the reference MP600",
)
require(
    'ATTR{queue/scheduler}="kyber"' not in rules,
    "the deprecated CachyOS NVMe kyber choice is not reintroduced",
)

print("All CachyOS storage I/O regression checks passed.")
