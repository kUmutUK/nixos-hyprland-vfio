#!/usr/bin/env python3
"""Regression checks for the CachyOS storage I/O policy port."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = (ROOT / "nixos/hosts/nixos/configuration.nix").read_text(encoding="utf-8")
HOST_SETTINGS = (ROOT / "nixos/hosts/nixos/host-settings.nix").read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FAIL: {message}")
    print(f"PASS: {message}")


match = re.search(
    r"services\\.udev\\.extraRules\\s*=\\s*''(?P<rules>.*?)'';",
    CONFIG,
    re.DOTALL,
)
require(match is not None, "host declares a readable grouped udev policy")
rules = match.group("rules") if match else ""

require(
    re.search(r"nvmeScheduler\\s*=\\s*lib\\.mkOption", HOST_SETTINGS) is not None
    and re.search(r"default\\s*=\\s*\"none\";", HOST_SETTINGS) is not None,
    "NVMe scheduler defaults to none, matching CachyOS Settings 1.4.9",
)
require(
    'ATTR{queue/scheduler}="${config.kumutuk.host.nvmeScheduler}"' in rules,
    "NVMe scheduler remains a host option rather than a hard-coded per-device override",
)
require(
    re.search(
        r'KERNEL=="sd\\[a-z\\]*\\|mmcblk\\[0-9\\]*", '
        r'ATTR\\{queue/rotational\\}=="0", ATTR\\{queue/scheduler\\}="mq-deadline"',
        rules,
    ) is not None,
    "SATA SSD/eMMC devices use mq-deadline",
)
require(
    re.search(
        r'KERNEL=="sd\\[a-z\\]*\\|mmcblk\\[0-9\\]*", '
        r'ATTR\\{queue/rotational\\}=="1", ATTR\\{queue/scheduler\\}="bfq"',
        rules,
    ) is not None,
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
    and rules.index('ENV{ID_BUS}=="usb"') > rules.index('KERNEL=="mmcblk[0-9]*"'),
    "USB devices receive the final 16 MiB override after generic media rules",
)
require(
    not re.search(r'KERNEL=="nvme[^"]*".*bdi/(?:strict_limit|max_bytes)', rules),
    "writeback caps do not target NVMe devices such as the reference MP600",
)
require(
    'ATTR{queue/scheduler}="kyber"' not in rules,
    "the deprecated CachyOS NVMe kyber choice is not reintroduced",
)

print("All CachyOS storage I/O regression checks passed.")
