# Experimental EAC RT-Bore-LTO kernel profile

## Status

This repository has an **active, opt-in NixOS specialisation** named `eac-rt-bore-lto`. It is derived from the locked CachyOS `linux-cachyos-rt-bore-lto` package and remains separate from the primary daily/default kernel.

**It is not yet an EAC-ready signed boot path.** The Nix derivation enables EAC-related kernel configuration and the build workflow checks the generated `.config`, but the Nix-built EAC kernel image is not signed with an Epic-accepted key. This repository also does not yet provide the matching distribution-signed boot manager or a configured and verified TPM measured-boot chain.

| Area | Repository status |
|---|---|
| CachyOS RT-Bore scheduler + PREEMPT_RT | Configured; build validation is required for each locked input |
| Clang ThinLTO | Configured; build validation is required for each locked input |
| EAC-oriented kernel Kconfig | Configured and checked by the manual kernel-build workflow |
| Automatic module signing / mandatory signature enforcement | Kconfig enabled; this does not establish a well-known signing identity |
| EFI kernel image signed by an Epic-trusted key | **Not implemented** |
| Matching signed boot manager / Secure Boot chain | **Not implemented** |
| TPM 2.0 measured-boot verification | **Not implemented** |
| Fortnite/EAC launch on this NixOS host | **Not validated** |

Do not describe the profile, its kernel image, or the Cachix outputs as Epic-signed or Fortnite-ready.

## Known boot failure with enforced signatures (3 December 2026)

An earlier revision of this profile forced module-signature enforcement. Booting it on the reference host failed in the initrd with `Failed to insert module 'autofs4': Key was rejected by service`. The NVMe/btrfs/USB-HID modules were rejected the same way, so the LUKS and root devices timed out (`Timed out waiting for device /dev/disk/by-uuid/...`), systemd entered emergency mode, the locked root account gave no shell, and the USB keyboard/mouse were dead. Recovery is to pick the default (daily) entry in the systemd-boot menu.

Enforcement must stay off until modules are signed with a key the kernel trusts through a controlled signing pipeline (see the steps below). Re-enable it only after verifying the signed initrd modules load in a VM or from a rescue entry.

## Kernel source and configuration

The EAC profile keeps the project's kernel choices:

- CachyOS RT-Bore scheduler patches and `PREEMPT_RT`.
- Clang ThinLTO.
- x86-64-v3 CPU baseline.
- BBRv3 and the host's existing optional KCFI selection.
- A distinct kernel release/module suffix (`-cachyos-lto-eac`) so its artifacts do not collide with the daily kernel.

It additionally enables the EAC-oriented kernel configuration:

- Lockdown LSM compiled in and enabled early, but **not** forced (`LOCK_DOWN_KERNEL_FORCE_NONE`).
- BPF syscall and BPF LSM enabled.
- Module signing and signing of built modules with SHA-512. Signature enforcement (`MODULE_SIG_FORCE`, `module.sig_enforce=1`, `lockdown=integrity`) is deliberately **off**: see the boot-failure note below.
- The secondary trusted keyring restricted to built-in keys; the machine/MOK keyring disabled.
- Hibernation and ACPI table upgrade disabled.
- IOMMU passthrough and PCI ACS override disabled.

The separate specialisation also adds `iommu.passthrough=0` and `sysctl.kernel.kexec_load_disabled=1`. Its LSM order retains AppArmor and places BPF last.

### Relationship to CachyOS's EAC PKGBUILD

CachyOS's current `linux-cachyos-eac/PKGBUILD` exposes `rt-bore` as a scheduler choice and `thin` as an LLVM LTO choice. Those upstream options establish that RT-Bore + PREEMPT_RT + ThinLTO can coexist with the EAC configuration.

That PKGBUILD also has a separate Secure Boot signing stage: EAC mode requires `_eac_sbsign_key` and `_eac_sbsign_cert`, stops if either is missing, and uses `sbsign` for the kernel image. Its packaging functions also sign supported out-of-tree modules. The Nix expression in this repository derives from the Nix CachyOS `linux-cachyos-rt-bore-lto` package; it does **not** automatically inherit the Arch PKGBUILD's signing, package-installation, signed-systemd-boot, or `eac-setup` machinery.

`MODULE_SIG_ALL = yes` means the kernel build signs modules using its configured module-signing certificate. It does not prove that the certificate is one Epic accepts. Cachix signatures authenticate Nix store paths only; they do not sign the EFI kernel image or boot manager.

## Signing-key trust: what is known and what remains to confirm

Epic's EAC Linux v2 requirements say that the kernel and required kernel modules must be signed with a well-known key, Secure Boot must validate the boot chain, and the boot manager must measure the boot components into the TPM. Epic's published well-known-key list includes Canonical, Fedora, Universal Blue, Debian, openSUSE, SUSE, Rocky Linux, Microsoft UEFI CA, and AlmaLinux. The published list does not name CachyOS.

CachyOS's EAC guide describes a CachyOS EAC CA certificate and a signed kernel/systemd-boot path. Because the name of that CA is not present in Epic's currently published well-known-key list, this repository must not infer that a custom NixOS kernel is accepted. The project needs confirmation from Epic that the exact signing CA and boot-chain arrangement are accepted before claiming eligibility.

Epic invites distribution maintainers to contact `linux-gaming@epicgames.com` about getting signing keys added to its well-known list. The maintainer should seek confirmation for the project/distribution identity and the exact certificate chain before implementing signing.

**Do not** copy a private key into the repository, a Nix derivation, a Cachix cache, a build artifact, or ordinary workflow logs. The future signing design must keep private material outside the Nix store and use a controlled signer (for example, an appropriately protected hardware-backed/PKCS#11 signing service). The current workflows intentionally do not sign EFI images.

## Boot profile and fallback

The primary `boot.kernelPackages` selection remains the boot-tested CachyOS 7.3.7 `linux-cachyos-rt-bore-lto-scx-test` derivation, with `MAXSMP` disabled and `NR_CPUS=128`. NixOS generates a separate systemd-boot entry for `eac-rt-bore-lto`; selecting it is an explicit boot-time choice. The primary entry remains the normal desktop kernel and recovery fallback.

The CachyOS `eac-setup` utility is part of its own distribution packaging and boot integration; it is not a drop-in NixOS installer. This repository does not run it or automatically enroll, delete, or reset firmware keys.

Any future EAC boot integration must preserve the default entry as a recovery path and must not alter firmware keys without a separately reviewed, explicit host-side migration plan. Changing Secure Boot keys can change TPM measurements and can trigger recovery prompts for TPM-bound disk unlock or Windows BitLocker.

## Build and CI validation

Both manual kernel workflows are deliberately scoped to **only** the
`eac-rt-bore-lto` specialisation during the current EAC build phase:

- `CachyOS Kernel Build (manual)` generates and checks the EAC
  `kernel.configfile`, then builds **only** the EAC kernel package.
- `CachyOS kernel binary cache (manual)` performs the same EAC Kconfig
  assertions, builds every declared `out`, `modules`, and `dev` output,
  and publishes those outputs plus their runtime closures to Cachix.
- The workflow pair does not build the primary kernel or the two inactive legacy
  kernel alternatives. The primary kernel remains the default boot entry and is
  untouched by this EAC-only phase.

The generated EAC configuration assertions require RT-Bore, PREEMPT_RT,
ThinLTO, lockdown LSM, BPF syscall/BPF LSM, module-signing and secondary
trusted-keyring options, and SHA-512 module signing. They also require
`MODULE_SIG_FORCE` and forced lockdown integrity to remain disabled, along
with the machine keyring, hibernation, ACPI table upgrade, IOMMU passthrough,
and PCI ACS override.

A successful workflow proves that the locked source evaluates, the generated
EAC kernel configuration matches these assertions, and the requested kernel
outputs build. It does **not** prove that the EFI image is signed with an
Epic-accepted key, that Secure Boot/TPM measurements pass, or that Fortnite
launches. `MODULE_SIG_ALL` signs built modules with the build's configured
module-signing certificate; Cachix signatures authenticate Nix store paths
only. Neither signature signs the EFI image or boot manager. The EAC cache
publication remains unconfirmed until the manual publisher completes
successfully.

## Required next steps before claiming EAC readiness

1. Run the manual kernel-build workflow on the current `main` commit and retain its exact result. Resolve any generated-config or compilation failure before proceeding.
2. Obtain written confirmation from Epic about the signing CA that may be used for this project's EAC boot path.
3. Implement a separate, controlled signing pipeline for the kernel image, required modules, and a boot manager accepted by the verified trust chain. Keep private signing material outside Git, Nix store paths, CI artifacts, and Cachix.
4. Configure and verify UEFI Secure Boot, TPM 2.0, measured boot, translated IOMMU mode, lockdown integrity, active BPF LSM, and disabled kexec on the target host.
5. Boot the separate EAC entry and record read-only status checks before attempting a protected game. Only then report an actual Fortnite/EAC result.

## Read-only verification after a future signed build/boot

After a signed EAC boot path has been implemented and intentionally selected, inspect:

```bash
uname -r
cat /sys/kernel/security/lockdown
cat /sys/kernel/security/lsm
cat /proc/sys/kernel/kexec_load_disabled
cat /sys/module/module/parameters/sig_enforce 2>/dev/null || true
dmesg | grep -Ei 'AMD-Vi|IOMMU'
bootctl status
```

Expected kernel-side indicators include a release ending in `-cachyos-lto-eac`, `integrity` selected in the lockdown file (only after enforcement is deliberately re-enabled), `bpf` in the active LSM list, kexec disabled, and AMD-Vi/IOMMU using translated domains. These checks alone do not prove Epic accepts the key or that TPM measurements meet its attestation requirements.

The host is AMD. The profile deliberately does not add the Intel-only `intel_iommu=on` option; it requests translated IOMMU operation rather than passthrough.

## Upstream references

- [Epic Games: Easy Anti-Cheat Linux v2 requirements and well-known signing keys](https://onlineservices.epicgames.com/news/introducing-easy-anti-cheat-linux-v2)
- [CachyOS: Easy Anti-Cheat Linux v2 setup and verification](https://wiki.cachyos.org/configuration/easy_anti_cheat/)
- [CachyOS EAC kernel PKGBUILD](https://github.com/CachyOS/linux-cachyos/blob/master/linux-cachyos-eac/PKGBUILD)
- [CachyOS November 2026 release notes](https://blog.cachyos.org/blog/2611-november-release/)
- [Pinned Nix CachyOS kernel package source](https://github.com/xddxdd/nix-cachyos-kernel/tree/d88f87339ebb0e4312c2c9bed72a267ded465b80/kernel-cachyos)
