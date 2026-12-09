#!/usr/bin/env python3
"""Regression tests for the VM XML validator's selectable input paths."""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "scripts" / "test-vm-xml.py"
TEMPLATE = ROOT / "vm-xml" / "win10.xml"
HOOK = ROOT / "nixos" / "hosts" / "nixos" / "hooks" / "qemu"
TIMEOUT_SECONDS = 10


def fail(message: str) -> int:
    print(f"FAIL: {message}", file=sys.stderr)
    return 1


def run_validator(xml_path: Path, hook_path: Path, *options: str) -> subprocess.CompletedProcess[str]:
    command = [
        sys.executable,
        str(VALIDATOR),
        "--xml-path",
        str(xml_path),
        "--hook-path",
        str(hook_path),
        *options,
    ]
    try:
        return subprocess.run(
            command,
            text=True,
            capture_output=True,
            check=False,
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(command, 124, "", "validator timed out")


def main() -> int:
    template_xml = TEMPLATE.read_text(encoding="utf-8")
    hook_text = HOOK.read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory(prefix="vm-xml-path-test-") as temp:
        temp_path = Path(temp)
        xml_path = temp_path / "deployed-win10.xml"
        hook_path = temp_path / "deployed-qemu-hook"
        shutil.copyfile(TEMPLATE, xml_path)
        shutil.copyfile(HOOK, hook_path)

        # The validator must read the supplied paths, not silently fall back to
        # the repository defaults.
        result = run_validator(xml_path, hook_path)
        if result.returncode != 0:
            return fail(f"custom paths were rejected: {result.stdout}{result.stderr}")

        # The checked-in Win10 XML uses reference-host bus/device source
        # addresses. Different numeric addresses are valid for another host;
        # the validator checks their shape and uniqueness, not host identity.
        address_root = ET.fromstring(template_xml)
        usb_hostdevs = address_root.findall("./devices/hostdev[@type='usb']")
        if len(usb_hostdevs) != 2:
            return fail("expected exactly two required USB hostdev entries in the Win10 template")
        for index, hostdev in enumerate(usb_hostdevs, start=1):
            address = hostdev.find("./source/address")
            if address is None:
                return fail("template USB hostdev is missing its host source address")
            address.set("bus", "2")
            address.set("device", str(10 + index))
        custom_address_xml = ET.tostring(address_root, encoding="unicode")
        xml_path.write_text(custom_address_xml, encoding="utf-8")
        result = run_validator(xml_path, hook_path)
        if result.returncode != 0:
            return fail(f"valid per-host USB bus/device addresses were rejected: {result.stdout}{result.stderr}")

        # The validator also supports portable VID/PID source addressing.
        # Local IDs are allowed only when --allow-custom-usb-ids is explicit.
        id_root = ET.fromstring(template_xml)
        custom_usb_ids = (("0x1234", "0x5678"), ("0x4321", "0x8765"))
        for hostdev, (vendor_id, product_id) in zip(
            id_root.findall("./devices/hostdev[@type='usb']"), custom_usb_ids
        ):
            source = hostdev.find("./source")
            address = source.find("address")
            source.remove(address)
            ET.SubElement(source, "vendor", id=vendor_id)
            ET.SubElement(source, "product", id=product_id)
        custom_id_xml = ET.tostring(id_root, encoding="unicode")
        xml_path.write_text(custom_id_xml, encoding="utf-8")
        result = run_validator(xml_path, hook_path, "--allow-custom-usb-ids")
        if result.returncode != 0:
            return fail(f"custom numeric USB VID/PID IDs were rejected in deployed mode: {result.stdout}{result.stderr}")

        result = run_validator(xml_path, hook_path)
        if result.returncode == 0 or "USB passthrough IDs" not in result.stderr:
            return fail("the default-template mode did not reject customized USB VID/PID IDs")
        # A mismatched hook must fail even when both input paths point outside
        # the source tree.
        match = re.search(r'^GPU_PCI="([^"]+)"$', hook_text, re.MULTILINE)
        if match is None:
            return fail("could not find GPU_PCI in the test hook")
        mismatched_hook = hook_text[:match.start(1)] + "ffff:ff:1f.7" + hook_text[match.end(1):]
        hook_path.write_text(mismatched_hook, encoding="utf-8")
        result = run_validator(xml_path, hook_path, "--allow-custom-usb-ids")
        if result.returncode == 0 or "addresses must match" not in result.stderr:
            return fail("the validator did not reject a mismatched deployed hook")

    print("OK: VM XML validator honors supplied paths, validates host bus/device addresses, supports opt-in custom VID/PID IDs, and rejects PCI mismatches.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
