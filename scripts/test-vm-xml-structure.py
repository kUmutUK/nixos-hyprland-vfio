#!/usr/bin/env python3
"""Regression tests for structural VM XML validation with custom ISO paths."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "scripts" / "test-vm-xml.py"
TEMPLATE = ROOT / "vm-xml" / "win10.xml"
WIN11_TEMPLATE = ROOT / "vm-xml" / "win11.xml"
HOOK = ROOT / "nixos" / "hosts" / "nixos" / "hooks" / "qemu"
TIMEOUT_SECONDS = 30


class VmXmlStructureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = ET.parse(TEMPLATE).getroot()

    def run_validator(self) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory(prefix="vm-xml-structure-") as temp:
            xml_path = Path(temp) / "custom-win10.xml"
            ET.ElementTree(self.root).write(xml_path, encoding="unicode")
            return subprocess.run(
                [
                    sys.executable,
                    str(VALIDATOR),
                    "--xml-path",
                    str(xml_path),
                    "--hook-path",
                    str(HOOK),
                ],
                check=False,
                capture_output=True,
                text=True,
                timeout=TIMEOUT_SECONDS,
            )

    def test_ich9_sound_references_the_declared_pipewire_backend(self) -> None:
        sound = self.root.find("./devices/sound")
        self.assertIsNotNone(sound)
        sound_audio = sound.find("audio") if sound is not None else None
        self.assertIsNotNone(sound_audio)
        self.assertEqual(sound_audio.get("id"), "1")
        backends = [
            backend for backend in self.root.findall("./devices/audio")
            if backend.get("id") == "1"
        ]
        self.assertEqual(len(backends), 1)
        self.assertEqual(backends[0].get("type"), "pipewire")
        result = self.run_validator()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_ich9_sound_without_audio_reference_is_rejected(self) -> None:
        sound = self.root.find("./devices/sound")
        self.assertIsNotNone(sound)
        if sound is not None:
            sound.remove(sound.find("audio"))
        result = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ICH9 sound device must reference a declared audio backend", result.stderr)

    def test_ich9_sound_with_unknown_audio_backend_id_is_rejected(self) -> None:
        sound_audio = self.root.find("./devices/sound/audio")
        self.assertIsNotNone(sound_audio)
        if sound_audio is not None:
            sound_audio.set("id", "99")
        result = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("matching backends=0", result.stderr)

    def test_committed_usb_host_addresses_are_numeric_and_unique(self) -> None:
        usb_hostdevs = self.root.findall("./devices/hostdev[@type='usb']")
        self.assertEqual(len(usb_hostdevs), 2)
        identities = []
        for hostdev in usb_hostdevs:
            address = hostdev.find("./source/address")
            self.assertIsNotNone(address)
            identities.append((address.get("bus"), address.get("device")))
        self.assertEqual(len(identities), len(set(identities)))
        result = self.run_validator()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_usb_hostdev_without_source_identity_is_rejected(self) -> None:
        source = self.root.find("./devices/hostdev[@type='usb']/source")
        source.remove(source.find("address"))
        result = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("either numeric vendor/product IDs or a numeric host bus/device address", result.stderr)

    def test_usb_host_bus_device_values_must_be_numeric(self) -> None:
        address = self.root.find("./devices/hostdev[@type='usb']/source/address")
        address.set("device", "not-a-number")
        result = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("host bus/device address values must be decimal integers", result.stderr)

    def test_duplicate_usb_host_addresses_are_rejected(self) -> None:
        usb_hostdevs = self.root.findall("./devices/hostdev[@type='usb']")
        first = usb_hostdevs[0].find("./source/address")
        second = usb_hostdevs[1].find("./source/address")
        second.set("bus", first.get("bus"))
        second.set("device", first.get("device"))
        result = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("USB hostdev source identities must be unique", result.stderr)

    def test_additional_usb_hostdev_must_be_optional(self) -> None:
        usb_hostdevs = self.root.findall("./devices/hostdev[@type='usb']")
        extra = ET.fromstring(ET.tostring(usb_hostdevs[0]))
        source = extra.find("./source")
        source.find("address").set("device", "4")
        extra.find("./address").set("port", "3")
        self.root.find("./devices").append(extra)
        result = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("exactly 2 required USB hostdev entries", result.stderr)

    def test_optional_usb_hostdev_is_allowed_when_marked_optional(self) -> None:
        usb_hostdevs = self.root.findall("./devices/hostdev[@type='usb']")
        extra = ET.fromstring(ET.tostring(usb_hostdevs[0]))
        source = extra.find("./source")
        source.set("startupPolicy", "optional")
        source.find("address").set("device", "4")
        extra.find("./address").set("port", "3")
        self.root.find("./devices").append(extra)
        result = self.run_validator()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_unknown_usb_startup_policy_is_rejected(self) -> None:
        source = self.root.find("./devices/hostdev[@type='usb']/source")
        source.set("startupPolicy", "mandatory")
        result = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("omit startupPolicy for required devices", result.stderr)

    def test_custom_iso_filenames_and_paths_pass(self) -> None:
        cdroms = self.root.findall("./devices/disk[@device='cdrom']")
        self.assertEqual(len(cdroms), 3)
        cdroms[0].find("source").set("file", "/mnt/install media/WindowsInstall.iso")
        cdroms[1].find("source").set("file", "/srv/iso/virtio.iso")

        result = self.run_validator()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("VM XML invariants passed", result.stdout)

    def test_duplicate_iso_source_paths_fail(self) -> None:
        cdroms = self.root.findall("./devices/disk[@device='cdrom']")
        cdroms[1].find("source").set(
            "file", cdroms[0].find("source").get("file")
        )

        result = self.run_validator()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("source paths must be different", result.stderr)

    def test_relative_iso_source_path_fails(self) -> None:
        cdrom = self.root.find("./devices/disk[@device='cdrom']")
        cdrom.find("source").set("file", "WindowsInstall.iso")

        result = self.run_validator()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("source paths must be absolute", result.stderr)

    def test_empty_iso_source_path_fails(self) -> None:
        cdrom = self.root.find("./devices/disk[@device='cdrom']")
        cdrom.find("source").set("file", "  ")

        result = self.run_validator()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("non-empty source file path", result.stderr)

    def test_exactly_three_cdrom_devices_are_required(self) -> None:
        devices = self.root.find("./devices")
        cdroms = self.root.findall("./devices/disk[@device='cdrom']")
        devices.remove(cdroms[-1])

        result = self.run_validator()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("exactly three CD-ROM devices", result.stderr)

    def test_nixos_disk_must_be_optional(self) -> None:
        nixos_disk = next(disk for disk in self.root.findall("./devices/disk[@device='disk']") if disk.find("target") is not None and disk.find("target").get("dev") == "vdb")
        nixos_disk.find("source").attrib.pop("startupPolicy")

        result = self.run_validator()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("startupPolicy='optional'", result.stderr)

    def test_nixos_cdrom_tray_must_start_empty(self) -> None:
        nixos_cdrom = next(disk for disk in self.root.findall("./devices/disk[@device='cdrom']") if disk.find("target") is not None and disk.find("target").get("dev") == "sdd")
        ET.SubElement(nixos_cdrom, "source", {"file": "/srv/iso/nixos.iso"})

        result = self.run_validator()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("tray must start empty", result.stderr)

    def test_cdrom_boot_order_must_be_explicit(self) -> None:
        cdrom = self.root.find("./devices/disk[@device='cdrom']")
        cdrom.remove(cdrom.find("boot"))

        result = self.run_validator()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("boot priorities must be 3, 4, and 5", result.stderr)

    def test_optical_boot_must_follow_both_virtual_system_disks(self) -> None:
        first_cdrom = min(
            self.root.findall("./devices/disk[@device='cdrom']"),
            key=lambda disk: int(disk.find("boot").get("order")),
        )
        first_cdrom.find("boot").set("order", "0")

        result = self.run_validator()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("boot priorities must be 3, 4, and 5", result.stderr)

    def test_earliest_optical_boot_entry_must_use_sata(self) -> None:
        first_cdrom = min(
            self.root.findall("./devices/disk[@device='cdrom']"),
            key=lambda disk: int(disk.find("boot").get("order")),
        )
        first_cdrom.find("target").set("bus", "virtio")

        result = self.run_validator()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("[VMXML-E-CDROM-SATA]", result.stderr)


class Win11TemplateTests(unittest.TestCase):
    """The Windows 11 template must stay a Secure Boot + TPM 2.0 variant of the
    validated win10 topology: same GPU/disk arrangement, one USB host address, but the
    MS-keys OVMF firmware, SMM, its own identity, and its own NVRAM image."""

    def setUp(self) -> None:
        self.win10_root = ET.parse(TEMPLATE).getroot()
        self.root = ET.parse(WIN11_TEMPLATE).getroot()

    def run_validator(self, guest: str = "win11") -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory(prefix="vm-xml-structure-") as temp:
            xml_path = Path(temp) / "custom-win11.xml"
            ET.ElementTree(self.root).write(xml_path, encoding="unicode")
            return subprocess.run(
                [
                    sys.executable,
                    str(VALIDATOR),
                    "--xml-path",
                    str(xml_path),
                    "--hook-path",
                    str(HOOK),
                    "--guest",
                    guest,
                ],
                check=False,
                capture_output=True,
                text=True,
                timeout=TIMEOUT_SECONDS,
            )

    def test_win11_template_passes_the_validator(self) -> None:
        result = self.run_validator()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_win11_uses_the_secure_boot_firmware_and_smm(self) -> None:
        features = {
            feature.get("name"): feature.get("enabled")
            for feature in self.root.findall("./os/firmware/feature")
        }
        self.assertEqual(features.get("secure-boot"), "yes")
        self.assertEqual(features.get("enrolled-keys"), "yes")
        self.assertEqual(self.root.findtext("./os/loader"), "/run/libvirt/nix-ovmf/edk2-x86_64-secure-code.fd")
        self.assertTrue(self.root.findtext("./os/nvram", "").endswith("/win11_VARS.fd"))
        smm = self.root.find("./features/smm")
        self.assertIsNotNone(smm)
        self.assertEqual(smm.get("state"), "on")

    def test_win11_keeps_tpm_2_0(self) -> None:
        tpm = self.root.find("./devices/tpm")
        self.assertIsNotNone(tpm)
        self.assertEqual(tpm.get("model"), "tpm-crb")
        backend = tpm.find("./backend")
        self.assertEqual(backend.get("type"), "emulator")
        self.assertEqual(backend.get("version"), "2.0")

    def test_win11_identity_is_distinct_from_win10(self) -> None:
        self.assertEqual(self.root.findtext("name"), "win11")
        self.assertNotEqual(self.root.findtext("uuid"), self.win10_root.findtext("uuid"))
        self.assertIn("microsoft.com/win/11", ET.tostring(self.root.find("metadata"), encoding="unicode"))

    def test_win11_mac_is_distinct_from_win10(self) -> None:
        win10_interface = self.win10_root.find("./devices/interface/mac")
        win11_interface = self.root.find("./devices/interface/mac")
        self.assertIsNotNone(win10_interface)
        self.assertIsNotNone(win11_interface)
        self.assertNotEqual(win11_interface.get("address"), win10_interface.get("address"))

    def test_win11_installer_iso_is_distinct_from_win10(self) -> None:
        def iso_path(root: ET.Element) -> str:
            cdroms = root.findall("./devices/disk[@device='cdrom']")
            return cdroms[0].find("source").get("file")
        self.assertNotEqual(iso_path(self.root), iso_path(self.win10_root))
        self.assertIn("Win11", iso_path(self.root))

    def test_win10_domain_name_is_rejected_for_win11(self) -> None:
        result = self.run_validator(guest="win10")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("expected domain name 'win10'", result.stderr)

    def test_secure_boot_firmware_regression_is_detected(self) -> None:
        loader = self.root.find("./os/loader")
        loader.text = "/run/libvirt/nix-ovmf/edk2-x86_64-code.fd"
        result = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("edk2-x86_64-secure-code.fd", result.stderr)

    def test_smm_removal_is_detected(self) -> None:
        features = self.root.find("./features")
        features.remove(self.root.find("./features/smm"))
        result = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SMM", result.stderr)


class VirtiofsShareTests(unittest.TestCase):
    """Validate the five-share Win10 contract and the read-only Win11 share."""

    def setUp(self) -> None:
        self.root = ET.parse(TEMPLATE).getroot()

    def run_validator(
        self, root: ET.Element | None = None, guest: str = "win10"
    ) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory(prefix="vm-xml-structure-") as temp:
            xml_path = Path(temp) / f"custom-{guest}.xml"
            ET.ElementTree(root if root is not None else self.root).write(xml_path, encoding="unicode")
            return subprocess.run(
                [
                    sys.executable,
                    str(VALIDATOR),
                    "--xml-path",
                    str(xml_path),
                    "--hook-path",
                    str(HOOK),
                    "--guest",
                    guest,
                ],
                check=False,
                capture_output=True,
                text=True,
                timeout=TIMEOUT_SECONDS,
            )

    def test_win10_declares_five_shares_with_explicit_access_modes(self) -> None:
        expected = {
            "host-share": ("/mnt/media/win-share", False),
            "home-localhost": ("/home/localhost", False),
            "etc-root": ("/etc", True),
            "etc-nixos": ("/etc/nixos", False),
            "nix-store": ("/nix/store", True),
        }
        actual = {
            filesystem.find("target").get("dir"): (
                filesystem.find("source").get("dir"),
                filesystem.find("readonly") is not None,
            )
            for filesystem in self.root.findall("./devices/filesystem[@type='mount']")
        }
        self.assertEqual(actual, expected)
        result = self.run_validator()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_win11_keeps_one_read_only_host_share(self) -> None:
        root = ET.parse(WIN11_TEMPLATE).getroot()
        filesystems = root.findall("./devices/filesystem[@type='mount']")
        self.assertEqual(len(filesystems), 1)
        self.assertEqual(filesystems[0].find("source").get("dir"), "/mnt/media/win-share")
        self.assertEqual(filesystems[0].find("target").get("dir"), "host-share")
        self.assertIsNotNone(filesystems[0].find("readonly"))
        result = self.run_validator(root=root, guest="win11")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_removing_the_required_host_share_is_rejected(self) -> None:
        host_share = next(
            filesystem
            for filesystem in self.root.findall("./devices/filesystem[@type='mount']")
            if filesystem.find("target").get("dir") == "host-share"
        )
        self.root.find("./devices").remove(host_share)
        result = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("virtiofs target tags must match", result.stderr)

    def test_read_only_etc_root_share_cannot_become_writable(self) -> None:
        filesystem = next(
            item
            for item in self.root.findall("./devices/filesystem[@type='mount']")
            if item.find("target").get("dir") == "etc-root"
        )
        filesystem.remove(filesystem.find("readonly"))
        result = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("etc-root", result.stderr)
        self.assertIn("read-only", result.stderr)

    def test_relative_share_source_dir_is_rejected(self) -> None:
        host_share = next(
            item
            for item in self.root.findall("./devices/filesystem[@type='mount']")
            if item.find("target").get("dir") == "host-share"
        )
        host_share.find("source").set("dir", "win-share")
        result = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("absolute path", result.stderr)

    def test_duplicate_virtiofs_target_tags_are_rejected(self) -> None:
        devices = self.root.find("./devices")
        host_share = next(
            item
            for item in self.root.findall("./devices/filesystem[@type='mount']")
            if item.find("target").get("dir") == "host-share"
        )
        duplicate = ET.fromstring(ET.tostring(host_share))
        duplicate.find("source").set("dir", "/tmp/duplicate-host-share")
        devices.append(duplicate)
        result = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("target tag 'host-share' must be unique", result.stderr)

    def test_duplicate_pci_address_is_rejected(self) -> None:
        self.root.find("./devices/filesystem/address").set("bus", "0x08")
        result = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("PCI addresses must be unique", result.stderr)

if __name__ == "__main__":
    unittest.main(verbosity=2)
