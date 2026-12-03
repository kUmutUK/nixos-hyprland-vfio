# Cachix binary cache

This repository uses a project-owned Cachix cache for selected Nix store
artifacts. The cache is an optimization only: a missing or untrusted path
falls back to a local Nix build.

Cachix signatures authenticate Nix store paths only. They do **not** create or
replace an EFI signature, sign a kernel image or boot manager, enroll a
Secure Boot certificate, or prove TPM measured boot.

## Cache dashboard

- https://app.cachix.org/cache/kumutuk-nixos-hyprland-vfio

## Nix substituter endpoint

The URL configured for Nix is:

```text
https://kumutuk-nixos-hyprland-vfio.cachix.org
```

Keep the `.cachix.org` endpoint in `nixConfig.extra-substituters` and the
daemon-level `nix.settings.substituters` configuration. Keep the trusted
Cachix signing key in root-managed NixOS `nix.settings.trusted-public-keys`.
This key is only for Nix store-path verification; it is not the EAC CA.

## What the manual publisher caches

The manual **CachyOS EAC kernel binary cache (manual)** workflow
(`.github/workflows/cache.yml`) fetches and packages only the official
prebuilt artifacts from the pinned CachyOS kernel Flake input:

- `linux-cachyos-eac`: all declared kernel outputs (`out`, `dev`, `modules`);
- `systemd-boot-cachyos-signed`: the pre-signed `systemd-bootx64.efi`;
- `cachyos-eac-signing-key`: the public `cachyos-eac-ca.der` certificate.

Before publishing, the workflow converts the DER certificate to PEM and uses
`sbverify --cert` to verify the kernel EFI image and signed systemd-boot
against that certificate. It never compiles a custom EAC kernel and never
re-signs either upstream binary. Nix fetches the official CachyOS package
archives and unpacks their already-signed contents into immutable store paths.
The publisher does not build or publish the primary daily kernel; it is limited
to the upstream EAC kernel outputs, signed bootloader, and public CA.

The locked upstream EAC metadata has a stale SHA-256 for its 7.3.5-2 headers
archive. The local flake calls the same upstream eac/default.nix package
factory and changes only the fetch hash for that exact URL. Before either
manual EAC workflow builds anything, it downloads the exact lock-pinned
7.3.5-2 archive and detached signature from the CachyOS-listed
`mirrors.lansing2600.org` endpoint, which is currently HEALTHY (10/10) on the
CachyOS mirrors dashboard. The former `mirror.cachyos.org` endpoint is serving
a generic HTML setup page, so the flake and both manual workflows now remap
the upstream EAC URL prefix to the Lansing mirror. The download gate rejects
HTML, checks the archive's Zstandard magic and minimum size, verifies the
detached PGP signature with the pinned CachyOS package-signing fingerprint,
and only then compares the archive with the pinned SHA-256. A missing archive,
invalid signature, fingerprint mismatch, or digest mismatch aborts before
Nix build or cache publication.

Manual cache run #47171058273 stopped on a digest mismatch before PGP
verification. Run #47172772681 showed that the downloaded response was the
mirror's HTML setup page rather than a package; its
sha256-4Tn6Z+ktyxN7ACj8g0WdfLxSbYh783LGjRC+zsuV84M= value is not a package
checksum. Neither run authenticated the archive, so the pinned Nix hash must
not be replaced until PGP verification succeeds on the exact package bytes.

The live CachyOS repository database may advertise a newer EAC package than
the repository's locked upstream Flake input. On 3 December 2026 it reported
7.3.7-2 while the locked EAC package remained 7.3.5-2. The manual workflows
therefore verify the immutable package selected by the Flake lock instead of
requiring it to match the mutable latest-package database. This does not
upgrade or rebuild the primary daily kernel.

CachyOS's published guide says its EAC kernel and signed systemd-boot
use the CachyOS EAC CA. Epic's public EAC Linux v2 article currently lists
Canonical, Fedora, Universal Blue, Debian, openSUSE, SUSE, Rocky Linux,
Microsoft UEFI CA, and AlmaLinux, but does not name CachyOS. Epic asks distro
maintainers to contact it to have keys added to the well-known list. Until an
official update or confirmation is available, the publisher's signature
verification proves only that the binaries match the CachyOS CA—not that Epic
accepts that CA or that a protected game will pass EAC.

The current `nixos/flake.lock` pins CachyOS source
`d88f87339ebb0e4312c2c9bed72a267ded465b80`. The pinned upstream metadata
currently resolves to EAC kernel `7.3.5-2`, signed systemd-boot
`262.2_1-1`, and public CA package `1-2`. These are distinct from the
boot-tested primary/default kernel: CachyOS 7.3.7
`linux-cachyos-rt-bore-lto-scx-test` (`MAXSMP` disabled, `NR_CPUS=128`).
The daily kernel remains the default and is not a target of this publisher.

The publisher collects every declared EAC kernel output through Nix's `^*`
selector, then publishes those paths together with the signed bootloader
and public CA outputs plus runtime closures. It does **not** build or publish
the primary daily kernel, the two inactive legacy kernel alternatives, the
complete NixOS system toplevel, LSFG-VK, MAKO Renderer, or unrelated packages.

The official EAC kernel only loads modules signed for that kernel; arbitrary
DKMS/custom out-of-tree modules are not compatible unless CachyOS ships a
matching `linux-cachyos-eac-*` package. The configured reference-host
modules (NVMe, USB HID, AHCI, Btrfs, dm-crypt, amdgpu, KVM, VFIO, and
ntsync) are in-tree. Any additional hardware/network module must still be
checked before selecting the EAC entry.

A successful signature-verification/cache run proves that the locked
upstream kernel and bootloader artifacts build into Nix store paths and that
their EFI signatures verify against the accompanying public CA. It does
**not** enroll the CA in firmware, create a UEFI NVRAM boot entry, enable
Secure Boot, prove TPM measured boot, validate the host's other boot entries,
or prove a game launches.

## Credentials and verification

The publisher is manual and requires the GitHub Actions secret
`CACHIX_AUTH_TOKEN` with write permission. The Cachix signing key authenticates
Nix store paths only. The CachyOS EAC CA is a separate public certificate used
to verify the upstream-signed kernel and systemd-boot; no private EAC signing
key is stored in Git, Nix, Cachix, or GitHub Actions.

The README maintainer-cache section contains Fish commands to inspect every
declared EAC store output and verify both EFI signatures with the public CA.
The **CachyOS Kernel Build (manual)** workflow verifies the same official
artifacts without publishing them. The **Full NixOS System Build** workflow
consumes the project cache read-only.

