# UUID and machine-identity safeguards

This repository contains **two different kinds of UUIDs**. Do not treat them as interchangeable, and do not regenerate them merely to make the configuration look generic.

## 1. Host storage identifiers — current reference-host mapping

The committed `nixos/hosts/nixos/hardware-configuration.nix` is specific to the currently deployed host. Its storage identifiers are intentional, not placeholders, and remain specific to this machine—not portable values.

The four storage identifiers below were supplied by the project owner on **2026-11-30** as the current values for `nixos/hosts/nixos/hardware-configuration.nix`. This repository update copies those supplied values into the host module; it does not independently read the running host's block devices with `lsblk` or `blkid`.

- Root Btrfs filesystem (`cryptroot`): `11a77c86-020e-4db5-b608-418993db3cb9`.
- LUKS container on the root partition: `efef7072-ce1b-4ef9-b333-4a669e52d6db`.
- EFI system partition mounted at `/boot`: `E59C-50A4`.
- Encrypted swap source partition: PARTUUID `33e971ec-4328-4cbb-93bc-b157489e054d`.

The optional ext4 media filesystem mounted at `/mnt/media` is declared separately in `nixos/hosts/nixos/configuration.nix`, with configured UUID `a358a774-deac-4598-905c-d842c53b6334`. This value was taken from the `configuration.nix` content supplied by the project owner on **2026-11-30**. This repository update copies that supplied value; it does not independently read the live host's block devices with `lsblk` or `blkid`. Recheck it separately with `lsblk -f` and `sudo blkid` if the media disk is replaced or repartitioned.

The previously committed root, LUKS, EFI, and swap identifiers differed from the values supplied for the current reference host. This update aligns the committed hardware mapping with the supplied values without changing Btrfs subvolume names, mount options, encrypted-swap behavior, the separate media mount, VM identity, or kernel settings.

- `rootDev` selects the Btrfs filesystem used by the NixOS mount definitions.
- `boot.initrd.luks.devices."cryptroot".device` identifies the encrypted LUKS block device that is opened during boot.
- A `PARTUUID`, when used by a disk configuration, identifies a partition rather than the filesystem or encrypted container.

**A filesystem UUID, a PARTUUID, and a LUKS UUID are different identifiers.** Never copy one into a field expecting another. Do not edit, regenerate, swap, or replace the committed host identifiers without rechecking the live device mapping: a mismatch can prevent the encrypted root from opening or a filesystem from mounting.

**Public-repository disclosure:** The root Btrfs UUID, LUKS UUID, EFI filesystem UUID, swap PARTUUID, and optional `/mnt/media` filesystem UUID are intentionally published in this public repository because they are the storage references used by the committed, machine-specific NixOS configuration; they are not authentication credentials. Keep MAC addresses, serial numbers, machine IDs, and broader host inventories in a private local record; do not add them to this repository. This is a deliberate disclosure of machine-specific storage metadata, not an anonymized or portable template. Do not copy the published identifiers to another machine; use that machine's generated configuration.

For a different physical machine, use that machine's own `nixos-generate-config` output and verify each layer against `lsblk -f`, `blkid`, and `findmnt` before building or activating. Do not copy this repository's host-specific identifiers to another machine. When reinstalling the same machine on unchanged disks, preserve the existing mapping; only update identifiers after an intentional disk replacement, repartition, re-encryption, or filesystem recreation and after confirming the new mapping. Run the documented Home Snapper preflight before activation.
## 2. Windows VM domain UUID — preserve an existing VM's identity

The `<uuid>` in `vm-xml/win10.xml` is a **template identity seed**, not an instruction to overwrite the identity of an already deployed Windows VM.

The XML synchronization helper follows two separate paths:

- **Genuinely new VM:** it creates a fresh domain UUID and network MAC before publishing the new XML. This prevents two new libvirt domains from sharing the template identity.

The Windows 11 template `vm-xml/win11.xml` carries its own distinct template
identity seed (`baf3246e-2397-416f-836c-6c34dd219060`) and its own NVRAM image
`win11_VARS.fd`; the same preserve-or-regenerate rule applies to it. The two
templates use distinct UUID, NVRAM, and MAC seeds. The MAC values are
deliberately omitted from this public guide; keep them in the private local
machine-identity record rather than publishing them here.
- **Existing VM:** it prefers the registered inactive definition from `virsh dumpxml --inactive`; otherwise it preserves the existing on-disk XML. It synchronizes only the GPU/audio PCI source addresses and keeps the existing UUID, MAC, disk path, and other customizations.

**Do not manually replace the UUID in an existing `win10` domain, and do not copy the template over its deployed XML.** Libvirt uses the domain UUID as persistent identity; changing it can make the same Windows installation appear to be a different domain and can separate it from UUID-associated state, including TPM state. Keep the domain UUID and MAC stable during ordinary updates, XML synchronization, rebuilds, and host maintenance.

A deliberate VM clone is a separate operation: it needs a unique domain UUID and MAC plus its own disk and state. Do not create a second domain by copying the existing XML unchanged. Use the documented VM preparation path and inspect the resulting domain before defining or starting it.

## 3. Safe verification before changing anything

For the host, inspect the identifiers and mount mapping without editing the configuration:

```bash
lsblk -f
sudo blkid
findmnt -no SOURCE,FSTYPE /
findmnt -no SOURCE,FSTYPE /home
```

For the deployed VM, inspect the persistent libvirt identity:

```bash
sudo virsh dominfo win10
sudo virsh dumpxml --inactive win10
```

Compare the reported values with the intended device/domain. If a value is unclear or does not match, stop before rebuilding, activating, redefining, or deleting anything. Preserve a backup and establish which physical device or existing VM is authoritative first.

These warnings do not request or imply any UUID change to the currently working host or Windows VM.
