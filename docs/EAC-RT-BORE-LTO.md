# Official CachyOS EAC-signed kernel on NixOS

## Status

The EAC entry uses the official, prebuilt CachyOS EAC kernel package and its
matching signed systemd-boot binary from the repository's pinned
`cachyos-kernel` Flake input. It does **not** derive a local RT-Bore-LTO
kernel and does **not** replace the tested daily kernel.

This NixOS integration does not compile a custom kernel: it selects the
pinned upstream prebuilt, already-signed EAC package. It does not enroll firmware keys,
create a UEFI NVRAM entry, or enable Secure Boot.

The current lock pin is CachyOS
`d88f87339ebb0e4312c2c9bed72a267ded465b80`. Its upstream EAC package
metadata currently provides:

| Artifact | Pinned upstream version |
|---|---:|
| `linux-cachyos-eac` | `7.3.5-2` |
| `systemd-boot-cachyos-signed` | `262.2_1-1` |
| `cachyos-eac-signing-key` (public CA) | `1-2` |

The EAC kernel is therefore **7.3.5-2**, not the primary 7.3.7 kernel. The
primary/default boot entry remains the boot-tested
`linux-cachyos-rt-bore-lto-scx-test` derivation with `MAXSMP` disabled and
`NR_CPUS=128`. Keep it as the normal daily entry and recovery path.

The upstream Nix package fetches the official CachyOS binary package archives
and unpacks their already-signed kernel image and module tree. The matching
systemd-boot-cachyos-signed package contains the pre-signed systemd-bootx64.efi.
The public certificate is provided separately as cachyos-eac-ca.der. The
private signing key is not part of these packages and must never enter this
repository, the Nix store, Cachix, or CI artifacts.

### Upstream EAC headers checksum correction

The pinned upstream eac/version.json currently specifies
sha256-F0nwT1vPCVEtlC9f8vEVgtZYlyl16UaV9VWWkyS51DA= for the
linux-cachyos-eac-headers-7.3.5-2-x86_64.pkg.tar.zst archive, but the failed
Nix fetch reported sha256-HNThw9tamHVjliRUVFL1Tj2ygt66h65daqxw6HcUS5I=. The
local flake keeps the upstream EAC package factory and overrides only the
hash for that exact headers URL; the kernel, module tree, signed bootloader,
public EAC CA, and daily kernel definitions are unchanged.

The pinned 7.3.5-2 archives remain listed on
`mirrors.lansing2600.org` under
`/cachyos/repo/x86_64/cachyos`; the CachyOS mirror dashboard currently reports
that mirror as HEALTHY (10/10 checks). The previous canonical
`mirror.cachyos.org` endpoint returned a generic server-setup HTML page instead
of package data. Both manual workflows and the flake's EAC fetch adapter now
redirect every upstream EAC archive URL to the listed Lansing mirror while
preserving the locked package filenames and versions.

Before accepting any header digest, each workflow checks that the response is
not HTML, that the archive is a sufficiently large Zstandard file, and that
the detached signature has a plausible binary size. It imports and pins the
CachyOS package-signing key fingerprint
882DCFE48E2051D48E2562ABF3B607488DB35A47, verifies the detached PGP signature,
and only then compares the archive with the pinned SHA-256
sha256-HNThw9tamHVjliRUVFL1Tj2ygt66h65daqxw6HcUS5I=. The download uses the same
User-Agent convention as upstream's EAC metadata updater. A missing archive,
HTML response, invalid Zstandard header, invalid signature, key-fingerprint
mismatch, or digest mismatch stops the workflow before the Nix build or Cachix
publication.

Manual cache run #47171058273 first observed a digest mismatch before PGP
verification. Run #47172772681 then exposed the root cause: the canonical
mirror endpoint supplied HTML rather than a signed package; its observed
sha256-4Tn6Z+ktyxN7ACj8g0WdfLxSbYh783LGjRC+zsuV84M= is not a package checksum.
Neither run authenticated the archive, so the pinned Nix hash remains
unchanged until a subsequent run verifies the exact package signature and
matching digest.

The live CachyOS repository database can advance independently of this
repository's locked upstream Flake input. The 3 December 2026 cache run showed
the live database at 7.3.7-2 while the locked upstream EAC package remained
7.3.5-2. The workflows therefore validate the immutable version selected by
the Flake lock rather than comparing it with the database's latest version.
This preserves the intentional 7.3.5-2 EAC pin and leaves the daily 7.3.7
SCX kernel and its configuration unchanged. The EAC cache remains
unverified until a manual run completes the archive, package-signature,
Nix-output, and EFI-signature checks.

## Epic well-known-key acceptance is not confirmed

CachyOS documents that its EAC kernel and systemd-boot are signed by the
CachyOS EAC CA, and that enrolling this CA in the firmware Secure Boot
database lets the firmware verify those binaries. That proves the package
signature and firmware trust relationship; it does **not** by itself prove
that EAC accepts the CA as one of Epic's well-known signing keys.

Epic does not directly sign third-party kernels. The distribution signs its
own kernel and modules, and EAC checks whether the signing key is in Epic's
well-known list. Epic's 2 December 2026 EAC Linux v2 launch announcement names
CachyOS among the distributions it has successfully tested. Separately, the
public well-known-key list in Epic's October 14 article (updated December 2)
lists Canonical, Fedora, Universal Blue, Debian, openSUSE, SUSE, Rocky Linux,
Microsoft UEFI CA, and AlmaLinux, but does not identify the CachyOS EAC CA by
name or fingerprint. The launch announcement is positive evidence of
CachyOS-level testing, but the public material does not let this repository
independently map the exact CA certificate to an Epic-recognized key.

Therefore this repository can fetch the official CachyOS-signed kernel and
bootloader and cryptographically verify their signatures against the bundled
public CachyOS CA. It cannot claim that Epic has accepted that CA or that the
protected game will pass EAC Linux v2. Treat the profile as a candidate EAC
boot path until Epic confirms the certificate's acceptance or the public
well-known list is updated. Do not enable Secure Boot or make firmware changes
on the assumption that package-signature verification proves EAC eligibility.

## NixOS integration

The opt-in NixOS specialisation is named `eac-cachyos-signed` and selects
`cachyos-kernel.legacyPackages.x86_64-linux.linuxPackages-cachyos-eac`.
NixOS then builds the specialisation's own initrd using the existing host
configuration, including its NVMe, USB HID, dm-crypt, Btrfs, and LUKS root
requirements. The EAC specialisation clears the primary kernel's local
`boot.kernelPatches`; it does not alter or rebuild the primary kernel.

The EAC specialisation adds the command-line requirements documented by
CachyOS:

- `lockdown=integrity`
- `lsm=landlock,lockdown,yama,integrity,bpf`
- `iommu.passthrough=0`
- `module.sig_enforce=1`
- `sysctl.kernel.kexec_load_disabled=1`

This reference host uses an AMD Ryzen CPU, so it does not add Intel-specific
`intel_iommu=on`. AMD-Vi/IOMMU still has to be enabled in firmware and
verified at runtime. The EAC specialisation disables AppArmor for that entry
and sets the LSM list to the required EAC order; the daily/default system
configuration remains unchanged.

NixOS stages the official signed bootloader at:

```text
/boot/EFI/cachyos-eac/systemd-bootx64.efi
```

It also installs the public CA certificate at
`/etc/cachyos-eac/cachyos-eac-ca.der`. The signed loader is kept separate
from the existing NixOS systemd-boot binary. The configuration does not run
`bootctl install`, replace the normal loader, change BootOrder, enroll
firmware keys, or create a UEFI NVRAM entry automatically.

## Manual firmware integration and safety boundary

The signed loader needs its own UEFI NVRAM entry. The ESP is mounted at
`/boot` on the reference layout. After a successful rebuild has copied the
signed file, inspect the actual ESP device and partition before creating an
entry. CachyOS documents `efibootmgr --create-only` for this purpose; it adds
an entry without replacing the existing BootOrder:

```sh
ESP="$(bootctl --print-esp-path)"
ESP_DEV="$(findmnt -no SOURCE "$ESP")"
ESP_DISK="/dev/$(lsblk -no PKNAME "$ESP_DEV")"
ESP_PART="$(lsblk -no PARTN "$ESP_DEV")"
test -s "$ESP/EFI/cachyos-eac/systemd-bootx64.efi"
sudo efibootmgr --create-only --disk "$ESP_DISK" --part "$ESP_PART" \
  --label "CachyOS EAC" --loader '\EFI\cachyos-eac\systemd-bootx64.efi'
sudo efibootmgr
```

The public CA file is exposed under `/etc/cachyos-eac/`. For a machine
already managed by `sbctl`, the official CachyOS guide documents adding that
certificate to the custom database certificates and appending it to the
firmware `db`. Do this only after backing up the current Secure Boot keys,
checking the current `sbctl` state, and ensuring the existing recovery path
works. The upstream guide warns that repeated enrollment adds duplicate
certificates and that firmware key changes can cause boot or recovery
problems. If the machine is not already managed by `sbctl`, follow the
current official CachyOS guide for the correct board/firmware path; do not
clear or reset existing firmware keys as an experiment.

**Do not enable Secure Boot from this change alone.** The primary/default
7.3.7 kernel and the normal NixOS systemd-boot path are not yet signed through
a separately verified Secure Boot chain. Secure Boot validates the whole
boot path, not just the EAC kernel. A working signed daily/recovery path is
required before enabling Secure Boot, otherwise the normal boot entry may
no longer start.

The user's LUKS recovery passphrase and any Windows BitLocker recovery key
must be available before changing firmware Secure Boot keys or TPM-related
settings. Changing Secure Boot keys changes what the TPM measures and can
trigger recovery prompts for TPM-bound disk unlock or BitLocker. This
repository does not change those firmware or TPM settings.

The official EAC kernel does not support arbitrary DKMS modules. Its module
tree is pre-signed; out-of-tree modules must come from matching
`linux-cachyos-eac-*` packages. The reference host's configured kernel
modules (`nvme`, `xhci_pci`, `ahci`, `usb_storage`, `usbhid`, `sd_mod`,
`btrfs`, `amdgpu`, `dm-crypt`, `kvm-amd`, `vfio-pci`, and `ntsync`) are
in-tree, but any additional network or hardware module must be verified
before selecting this kernel.

## Verification workflow

The manual **CachyOS Kernel Build (manual)** workflow fetches the official Nix
package outputs and verifies the kernel and signed systemd-boot signatures
with `sbverify --cert` against the public CachyOS EAC CA. It does not compile
a custom kernel or sign/re-sign either binary. The manual **CachyOS EAC
kernel binary cache (manual)** workflow performs the same verification and
publishes the official kernel outputs, signed bootloader, and public CA to
the project Cachix cache. Neither workflow activates the specialisation or
changes the machine's firmware settings.

A successful workflow confirms only the package outputs and their EFI
signatures against the public CachyOS CA. It does not prove that Epic has
accepted that CA as a well-known key, that the CA has been enrolled, that a firmware
entry exists, that Secure Boot and TPM measured boot pass on this machine,
or that Fortnite/EAC launches. Verify the hardware path separately before
claiming an EAC result.

## Read-only checks after the EAC path is deliberately configured

After manually enrolling the CA, adding the separate UEFI entry, enabling
Secure Boot, and selecting the EAC boot path, inspect:

```sh
uname -r
cat /proc/cmdline
cat /sys/kernel/security/lockdown
cat /sys/kernel/security/lsm
cat /proc/sys/kernel/kexec_load_disabled
sudo sbctl status
sudo sbctl list-enrolled-keys
sudo efibootmgr
sudo bootctl status
```

Only after Epic's acceptance of the CachyOS CA is confirmed should the EAC
entry be treated as EAC-eligible. The EAC entry should report the
`linux-cachyos-eac` kernel, the required
kernel command line, lockdown integrity, BPF LSM, kexec disabled, active
IOMMU/AMD-Vi, Secure Boot enabled, TPM 2.0 present, and the CachyOS EAC CA
in the firmware database. The official CachyOS `eac-status` tool checks more
of the boot chain than these individual commands; it is not included in this
NixOS integration yet.

## Sources

- [Epic Games: EAC Linux v2 requirements and well-known signing-key list](https://onlineservices.epicgames.com/news/introducing-easy-anti-cheat-linux-v2)
- [Epic Games: EAC Linux v2 / Fortnite Linux Beta update](https://onlineservices.epicgames.com/news/eac-linux-v2-brings-fortnite-to-linux-in-beta)
- [CachyOS: Easy Anti-Cheat Linux v2 requirements and setup](https://wiki.cachyos.org/configuration/easy_anti_cheat/)
- [CachyOS: November 2026 release notes](https://blog.cachyos.org/blog/2611-november-release/)
- [Pinned Nix CachyOS kernel Flake input](https://github.com/xddxdd/nix-cachyos-kernel/tree/d88f87339ebb0e4312c2c9bed72a267ded465b80)
- [CachyOS EAC kernel package source](https://github.com/xddxdd/nix-cachyos-kernel/tree/d88f87339ebb0e4312c2c9bed72a267ded465b80/eac)
