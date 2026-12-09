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

## Separate manual publishers

The project has three independent manual GitHub Actions workflows. They share
the same Cachix cache and `CACHIX_AUTH_TOKEN` secret, but their build targets
and output sets are intentionally isolated.

### System Mesa/RADV packages

The **Mesa RADV binary cache (manual)** workflow
(`.github/workflows/cache-mesa-radv.yml`) is restricted to manual dispatch
from `main`. It builds the exact 64-bit and 32-bit package outputs exposed as
`.#mesa-radv` and `.#mesa-radv-32`, which resolve to the host's selected
`hardware.graphics.package` and `hardware.graphics.package32` derivations.

Before building, the workflow compares both Flake alias `drvPath` values
against the NixOS configuration's selected package `drvPath` values and
checks that both packages retain the pinned `26.3.1-radv-pfp` version. It
uses the project's Cachix endpoint as a read-only substituter and
`--fallback` so only uncached outputs are compiled. Nix's `^*` selector
collects every declared output for each ABI; the publisher uploads those
paths and their runtime closures to the same project cache.

The Cachix action uploads in its post-job hook. A dependent verification job
therefore checks every declared 64-bit and 32-bit store output against the
remote cache only after publication has completed. The workflow does not
build the NixOS toplevel, kernel or EAC artifacts, change `flake.lock`, sign
EFI images, activate the host, or prove that the live Vulkan loader selected
the rebuilt driver.

The Full NixOS System Build consumes this cache read-only alongside the
primary-kernel cache. A matching Mesa store path is substituted; a changed
Mesa derivation gets a new store path and is built as part of the complete
system closure on a cache miss. Cache publication does not replace the
full-system build or target-host driver validation.

### Primary/default daily kernel

The **CachyOS main kernel binary cache (manual)** workflow
(`.github/workflows/cache-main-kernel.yml`) builds only
`.#cachyos-main-kernel` and all declared outputs selected by
`.#cachyos-main-kernel^*`.

The flake alias is tied to the NixOS module result:

```nix
cachyos-main-kernel = self.nixosConfigurations.nixos.config.boot.kernelPackages.kernel;
```

It therefore follows the actual primary/default kernel selected by the host
configuration. It currently resolves to the boot-tested CachyOS 7.3.7
`linux-cachyos-rt-bore-lto-scx-test` profile with RT-Bore, PREEMPT_RT,
ThinLTO, sched_ext, `MAXSMP` disabled, and `NR_CPUS=128`. It does not select
the EAC specialisation or either inactive legacy kernel.

The workflow explicitly accepts the flake's configured Cachix and
nix-community substituters, asks Nix to use matching cached store paths first,
and enables `--fallback` so unavailable paths are built locally. The workflow
builds the declared `out`, `dev`, and `modules` outputs and publishes those
paths plus runtime closures. It does not build the complete
NixOS system toplevel or unrelated desktop packages. The Cachix action uploads
during its post-job hook, so a dependent verification job checks all three
remote store paths only after that upload finishes. The full-system build
workflow consumes this cache read-only; a changed kernel derivation gets a new
store path and is built on a cache miss.

This is a binary-cache build/publish workflow, not a Secure Boot signing
workflow. Publishing to Cachix does not make the normal RT-Bore-LTO kernel
EFI-signed. Firmware trust, signing of the normal boot chain, and Secure Boot
activation remain separate host-level tasks.

### Official CachyOS EAC kernel publisher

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

The current locked upstream `eac/version.json` reports `7.3.5-2`; the local
flake deliberately overrides only the EAC kernel and headers to the tested
`7.3.7-2` packages with explicit SHA-256 pins. Those exact payloads and
detached signatures are retained in the official CachyOS archive. The signed
bootloader and public CA continue to use the CDN77 mirror.

Before building anything, both manual workflows download the EAC kernel and
headers archives and their detached signatures. They reject HTML and
unexpected file sizes, check Zstandard magic, verify both signatures with
the pinned CachyOS package-signing fingerprint, and only then compare the
SHA-256 values with the pins in the flake. A failed download, signature,
fingerprint, or hash check aborts before Nix build or cache publication.

The first attempts exposed the retired `7.3.5-2` headers package and
incorrect archive-size assumptions; those checks were corrected. Manual run
[`#47188193664`](https://github.com/kUmutUK/nixos-hyprland-vfio/actions/runs/47188193664)
then passed both package PGP signatures and pinned hashes, verified the kernel
and signed bootloader EFI signatures against the CachyOS EAC CA, and confirmed
the published EAC store paths in the dependent verification job.
Keep the daily 7.3.7 RT-Bore-LTO SCX kernel and `flake.lock` unchanged.

CachyOS's published guide says its EAC kernel and signed systemd-boot
use the CachyOS EAC CA. Epic's public EAC Linux v2 article currently lists
Canonical, Fedora, Universal Blue, Debian, openSUSE, SUSE, Rocky Linux,
Microsoft UEFI CA, and AlmaLinux, but does not name CachyOS. Epic asks distro
maintainers to contact it to have keys added to the well-known list. Until an
official update or confirmation is available, the publisher's signature
verification proves only that the binaries match the CachyOS CA—not that Epic
accepts that CA or that a protected game will pass EAC.

The 10 December 2026 `nixos/flake.lock` snapshot, after weekly PR #90, pins
CachyOS source `b1a0c978e67b5f91f017e675e1c3a95745c439a0` and its nested Nixpkgs package set
`76e5f03029dfcfad3daca73b0818d87b838c54f1`. The root system/userland Nixpkgs is the separate revision
`f13cc2263db2091fb4650f8029eb334455cbde33`. Resolve each package set through the input that owns it:
`cachyos-kernel.inputs.nixpkgs` for the nested CachyOS package set and
`root.inputs.nixpkgs` for the system/userland package set. These are distinct
lock nodes and must not be interchanged. The prior source pin
`478b9f7d63f69c4db8a502626db02bd6c457cfbc` was the basis for the earlier
`7.3.5-2` EAC metadata observation; that value is historical and has not been
re-verified against the new source revision. The local flake continues to pin
the tested official EAC kernel `7.3.7-2`, signed systemd-boot `262.2_1-1`,
and public CA package `1-2` with explicit archive hashes.
These are distinct from the boot-tested primary/default kernel: CachyOS 7.3.7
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
**not** enroll the CA or local sbctl keys in firmware, install the signed
loader on a target ESP, sign that host's normal NixOS kernels, enable Secure
Boot, prove TPM measured boot, validate the host's boot entries, or prove a
game launches. The NixOS post-install hook performs the loader replacement
and normal-kernel signing locally during a rebuild after the host DB key
exists; cache publication does not perform those host actions.

## Credentials and verification

The publisher is manual and requires the GitHub Actions secret
`CACHIX_AUTH_TOKEN` with write permission. The Cachix signing key authenticates
Nix store paths only. The CachyOS EAC CA is a separate public certificate used
to verify the upstream-signed kernel and systemd-boot; no private EAC signing
key is stored in Git, Nix, Cachix, or GitHub Actions.

The README maintainer-cache section contains Fish commands to inspect every
declared EAC store output and verify both EFI signatures with the public CA.
The **CachyOS EAC kernel verification (manual)** workflow verifies the same official
artifacts without publishing them. The **Full NixOS System Build** workflow
consumes the primary-kernel and Mesa/RADV caches read-only. The EAC verification and
publisher remain separate manual workflows.

