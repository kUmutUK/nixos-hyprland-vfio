# Official CachyOS EAC-signed kernel on NixOS

## Status

The EAC entry uses the official, prebuilt CachyOS EAC kernel package and its
matching signed systemd-boot binary from the repository's pinned
`cachyos-kernel` Flake input. It does **not** derive a local RT-Bore-LTO
kernel and does **not** replace the tested daily kernel.

This NixOS integration does not compile a custom EAC kernel: it selects the
pinned upstream prebuilt, already-signed EAC package. It does not enroll
firmware keys or enable Secure Boot automatically. It reuses the existing
systemd-boot NVRAM entry rather than creating a second EAC-specific entry.

The current source lock pin is CachyOS
`241f3250c2a700c5b9deb0db559b3ddff73528f4`. Its upstream EAC metadata now
records kernel and headers `7.3.7-2`; their hashes match the explicit local
pins. The local flake preserves the package factory and keeps explicit
version/hash overrides as a reproducibility guard.

| Artifact | Active version |
|---|---:|
| `linux-cachyos-eac` | `7.3.7-2` |
| `systemd-boot-cachyos-signed` | `262.2_1-1` |
| `cachyos-eac-signing-key` (public CA) | `1-2` |

The EAC kernel is therefore **7.3.7-2**, separate from the primary
`linux-cachyos-rt-bore-lto-scx-test` derivation. The primary/default boot entry
remains the boot-tested daily kernel with `MAXSMP` disabled and
`NR_CPUS=128`. Keep it as the normal daily entry and recovery path.

The upstream Nix package fetches the official CachyOS binary package archives
and unpacks their already-signed kernel image and module tree. The matching
systemd-boot-cachyos-signed package contains the pre-signed systemd-bootx64.efi.
The public certificate is provided separately as cachyos-eac-ca.der. The
private signing key is not part of these packages and must never enter this
repository, the Nix store, Cachix, or CI artifacts.

### Local EAC package pin and mirror correction

The earlier manual cache attempts exposed the retired `7.3.5-2` headers
package and a stale mirror entry. The merged CachyOS release metadata now
lists the official `7.3.7-2` kernel and matching headers. The local flake
continues to pin those two metadata entries explicitly and redirects package
fetches to the official CDN77 mirror; the upstream package factory, signed
bootloader version, and public EAC CA remain intact.

The active source is the official CachyOS CDN77 repository endpoint, listed
as a Tier-1 mirror in the
[CachyOS mirror list](https://github.com/CachyOS/CachyOS-PKGBUILDS/blob/master/cachyos-mirrorlist/cachyos-mirrorlist).
Both manual workflows download the kernel and headers packages plus their
detached signatures. They reject HTML, unexpected sizes, and invalid
Zstandard magic; import the pinned CachyOS package-signing fingerprint
`882DCFE48E2051D48E2562ABF3B607488DB35A47`; verify both detached PGP
signatures; and only then compare both archive hashes.

| Artifact | Active SHA-256 SRI |
|---|---|
| EAC kernel `7.3.7-2` | `sha256-F0tSYYjsobYz0JxiVoXHLpS7inQElZCSAFJGyK2CUT8=` |
| EAC headers `7.3.7-2` | `sha256-KTaJTo9D6PPK6Am0BeDYnh1IfO2i34+rwHSuJUw6U4I=` |

The hashes are pins, not a substitute for signature verification. A missing
archive, HTML response, invalid Zstandard header, key-fingerprint mismatch,
invalid package signature, or digest mismatch stops both workflows before
Nix builds or Cachix publication. A successful PGP and SHA check must still
be observed on a manual run before EAC cache publication is claimed.

This version alignment does not change the primary/default daily
`7.3.7` RT-Bore-LTO SCX kernel, its Kconfig, or the CachyOS source
`flake.lock` revision.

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
the official prebuilt `linux-cachyos-eac` package from the pinned CachyOS
Flake input. NixOS builds the specialisation's own initrd using the existing
host configuration, including its NVMe, USB HID, dm-crypt, Btrfs, and LUKS
root requirements. The daily/default kernel remains the boot-tested
`linux-cachyos-rt-bore-lto-scx-test` 7.3.7 build.

NixOS remains responsible for generating the normal and specialisation boot
entries. Its `boot.loader.systemd-boot.extraInstallCommands` hook runs after
the NixOS bootloader installer and then:

1. Converts the public CachyOS CA from DER to PEM and verifies the supplied
   `systemd-boot-cachyos-signed` binary with `sbverify --cert`.
2. Installs that exact, unmodified binary over the standard ESP paths:
   `EFI/systemd/systemd-bootx64.efi` and `EFI/BOOT/BOOTX64.EFI`.
3. Verifies both installed copies against the public CachyOS EAC CA.
4. If `EFI/systemd/systemd-boot-fallbackx64.efi` exists as bootctl's retained
   previous-loader recovery copy, preserves that binary and signs it with the
   local sbctl DB key unless it already verifies against the CachyOS CA or the
   local DB certificate. This file is distinct from the removable-media
   fallback at `EFI/BOOT/BOOTX64.EFI`.
5. If the host's `/var/lib/sbctl/keys/db/db.key` and `db.pem` exist, signs
   the NixOS kernel EFI images in `EFI/nixos/*-bzImage.efi` with the local
   sbctl DB key and verifies those signatures against the matching local DB
   certificate.

The existing `Linux Boot Manager` firmware entry continues to point to
`EFI/SYSTEMD/SYSTEMD-BOOTX64.EFI`; the standard fallback entry continues to
use `EFI/BOOT/BOOTX64.EFI`. Both paths now contain the CachyOS-signed loader,
so a separate `CachyOS EAC` NVRAM entry and a BootOrder change are not needed.
The same menu can select the normal daily kernel or the
`eac-cachyos-signed` specialisation.

The signing hook checks every NixOS kernel image against the CachyOS EAC CA
first. An image already signed by that CA is left byte-for-byte unchanged.
Old local EAC experiments whose signatures do not verify against the official
CachyOS CA are also left untouched and unsigned; they are not the supported
EAC entry. Other NixOS kernel images are signed with the host's sbctl DB key.
If that local key pair does not exist yet, the hook installs and verifies the
CachyOS-signed bootloader but emits a warning and leaves normal kernels
unsigned. A retained previous-loader fallback copy is not locally signed
until the local DB keys exist and a subsequent rebuild signs it, unless it
already carries a valid CachyOS CA signature. Secure Boot must remain disabled
until the local keys have been created/enrolled and a subsequent rebuild has
signed the normal boot path.

The public certificate is installed at
`/etc/cachyos-eac/cachyos-eac-ca.der`. A NixOS activation script copies it
as a regular DER file to
`/var/lib/sbctl/keys/custom/db/cachyos-eac-ca.der`, the directory read by
`sbctl enroll-keys --custom`. This must be a regular file because sbctl
ignores symlinks when importing custom certificates. Only the public CA is exposed; the private
CachyOS signing key is not present in this package, the Nix store, or this
repository. The local sbctl private key remains on the host under
`/var/lib/sbctl/keys/db/`.

## Secure Boot enrollment on the ASUS host

Firmware key enrollment is deliberately manual. Do not enable Secure Boot
until both signer chains have been enrolled and the normal daily kernel has
been signed and verified.

Before changing firmware keys, back up the ESP and the current UEFI Secure
Boot variables (`PK`, `KEK`, `db`, and `dbx`). The reference ASUS board
currently starts with an ASUS PK/KEK and Microsoft/Canonical database
certificates. Enter UEFI Setup Mode using the board's Secure Boot key-management
controls while leaving Secure Boot verification disabled. Deleting the
existing firmware keys changes the Secure Boot trust database; it does not
format or modify the NixOS disks, but it does replace the factory trust
configuration.

After the flake activation has copied the public CA file, create the local
sbctl key hierarchy (only if it does not already exist), then enroll the
owner keys, Microsoft vendor certificates, and CachyOS EAC CA:

```sh
sudo sbctl create-keys
sudo sbctl enroll-keys --microsoft --custom
sudo sbctl list-enrolled-keys
```

**ASUS-specific rule:** do not add `--firmware-builtin` to the enrollment
command. The CachyOS guide warns that ASUS and Gigabyte firmware can receive
duplicate built-in certificates when this flag is combined with
`--microsoft --custom`, causing a Secure Boot Violation. The ASUS factory
PK/KEK are replaced by the local sbctl hierarchy; `--microsoft` re-adds
Microsoft's vendor certificates, and `--custom` adds the CachyOS EAC CA.
Check that `CachyOS EAC CA` appears under the enrolled `db` list before
continuing. Do not restore factory keys after this enrollment.

Then rebuild the active NixOS configuration so the post-install hook signs
the current daily and recovery kernel images with the local DB key:

```sh
sudo nixos-rebuild switch --flake /etc/nixos/nixos#nixos
```

Before enabling Secure Boot, verify the loader and both kernel trust chains
separately; when the retained previous-loader copy exists, verify it too:

- CachyOS-signed systemd-boot: `sbverify --cert <CachyOS-CA-PEM> /boot/EFI/systemd/systemd-bootx64.efi`
- Removable-media fallback loader: `sbverify --cert <CachyOS-CA-PEM> /boot/EFI/BOOT/BOOTX64.EFI`
- Retained previous-loader recovery copy (optional): `sbverify --cert /var/lib/sbctl/keys/db/db.pem /boot/EFI/systemd/systemd-boot-fallbackx64.efi`
- Normal NixOS kernel: `sbverify --cert /var/lib/sbctl/keys/db/db.pem /boot/EFI/nixos/<daily-kernel>-bzImage.efi`
- Official EAC kernel: `sbverify --cert <CachyOS-CA-PEM> /boot/EFI/nixos/<official-eac-kernel>-bzImage.efi`

The public CA is shipped as DER; convert it to PEM for `sbverify` with:

```sh
sudo openssl x509 -inform DER \
  -in /etc/cachyos-eac/cachyos-eac-ca.der \
  -out /tmp/cachyos-eac-ca.pem
```

The `sbctl verify` command checks files against the local sbctl DB key.
It can therefore report CachyOS-signed systemd-boot or the official EAC
kernel as not signed by the local key. That is expected; verify those files
against the CachyOS CA as shown above. The retained previous-loader copy is
signed with the local DB key unless it already carries a valid CachyOS CA
signature. Never run `sbctl sign` or `sbctl sign-all` on the CachyOS-signed
primary systemd-boot or official EAC kernel.

Only after the enrolled-key list and all required signature checks pass should
Secure Boot be enabled in firmware. On ASUS firmware, use the Secure Boot
option that enforces UEFI signatures (commonly exposed through
`Windows UEFI Mode`); retain the custom-enrolled keys and do not restore
factory keys. Firmware menu labels vary by BIOS revision. Leave Secure Boot
disabled if the board's key state or the signature checks differ from these
instructions.

The primary kernel signing hook signs kernel EFI images, not the separate
initrd files. systemd-boot measures the files it loads into the TPM, but this
configuration does not package the kernel, initrd, and command line into a
single signed UKI. TPM measured-boot behavior and the complete target-host
firmware path still require physical verification.

## Read-only checks after the EAC path is deliberately configured

After the CA and local keys are enrolled, the rebuild hook has installed the
signed primary loader, Secure Boot is enabled, and the normal/EAC kernel
signatures have been checked, inspect:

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

The EAC entry should report the `linux-cachyos-eac` kernel, the required
kernel command line, lockdown integrity, BPF LSM, kexec disabled, active
IOMMU/AMD-Vi, Secure Boot enabled, TPM 2.0 present, and the CachyOS EAC CA
in the firmware database. The official CachyOS `eac-status` tool checks more
of the boot chain than these individual commands; it is not included in this
NixOS integration yet.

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
accepted that CA as a well-known key, that firmware key enrollment and the
NixOS post-install steps have run on the target host, that normal kernels are
signed with the local DB key, that Secure Boot and TPM measured boot pass on
this machine, or that Fortnite/EAC launches. Verify the hardware path
separately before claiming an EAC result.

## Sources

- [Epic Games: EAC Linux v2 requirements and well-known signing-key list](https://onlineservices.epicgames.com/news/introducing-easy-anti-cheat-linux-v2)
- [Epic Games: EAC Linux v2 / Fortnite Linux Beta update](https://onlineservices.epicgames.com/news/eac-linux-v2-brings-fortnite-to-linux-in-beta)
- [CachyOS: Easy Anti-Cheat Linux v2 requirements and setup](https://wiki.cachyos.org/configuration/easy_anti_cheat/)
- [CachyOS: November 2026 release notes](https://blog.cachyos.org/blog/2611-november-release/)
- [Pinned Nix CachyOS kernel Flake input](https://github.com/xddxdd/nix-cachyos-kernel/tree/241f3250c2a700c5b9deb0db559b3ddff73528f4)
- [CachyOS EAC kernel package source](https://github.com/xddxdd/nix-cachyos-kernel/tree/241f3250c2a700c5b9deb0db559b3ddff73528f4/eac)
