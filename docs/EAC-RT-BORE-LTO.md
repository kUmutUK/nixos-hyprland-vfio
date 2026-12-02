# Experimental EAC RT-Bore-LTO kernel profile

This branch adds an opt-in NixOS specialisation named `eac-rt-bore-lto`. It derives a second kernel from the same pinned CachyOS `linux-cachyos-rt-bore-lto` package used by the daily profile. The branch intentionally leaves `nixos/flake.lock` unchanged; the current main-branch lock snapshot resolves the kernel package source to CachyOS 7.3.5. It does not bump the source to match a separately installed or currently running 7.3.6 kernel.

## What the profile changes

The EAC kernel keeps the repository's existing kernel choices:

- CachyOS RT-Bore scheduler patches and `PREEMPT_RT`.
- Clang ThinLTO.
- x86-64-v3 CPU baseline.
- Built-in BBRv3 and the host's existing optional KCFI selection.
- A distinct kernel release/module directory suffix (`-cachyos-lto-eac`) so modules and boot artifacts do not collide with the daily kernel.

It additionally sets the EAC-oriented kernel configuration:

- Lockdown LSM enabled early, with the default mode forced to integrity.
- BPF syscall and BPF LSM enabled.
- Module signing, automatic signing of built modules, SHA-512 signing, and mandatory signature enforcement.
- The secondary trusted keyring is restricted to keys built into the kernel; the machine/MOK keyring is disabled.
- Hibernation and ACPI table upgrade disabled.
- IOMMU passthrough and PCI ACS override disabled.

The specialisation also adds boot parameters for integrity lockdown, translated IOMMU operation, module-signature enforcement, and disabling kexec at boot. Its LSM order retains AppArmor and places BPF last.

## Default boot entry and fallback

The existing `boot.kernelPackages` selection remains the default. NixOS generates a separate systemd-boot entry for `eac-rt-bore-lto`; selecting the specialisation is an explicit boot-time choice. The branch does not silently replace the normal desktop kernel.

The manual **CachyOS Kernel Build (manual)** workflow builds both the default kernel and the EAC specialisation. The manual **CachyOS kernel binary cache (manual)** workflow publishes the EAC profile's declared kernel outputs and runtime closures to the project Cachix cache. Neither workflow activates the kernel on the target machine.

## Important: kernel configuration is not complete EAC attestation

This specialisation only implements the kernel-side configuration. It does **not** provide the complete Secure Boot chain required by Epic:

1. The EFI kernel/UKI must be signed using a key accepted by Epic and enrolled in the firmware trust database.
2. The bootloader must participate in the accepted signed boot chain. A locally generated MOK or self-signed key is not automatically an Epic-trusted key.
3. TPM 2.0 measured boot / measured UKI must be configured and verified.
4. The booted system must actually report Secure Boot enabled, integrity lockdown active, kexec disabled, BPF LSM active, and IOMMU in translated (non-passthrough) mode.
5. Any out-of-tree kernel modules must be signed by a key trusted by this kernel. With `MODULE_SIG_FORCE`, unsigned or untrusted modules will not load.

The repository intentionally does not store private keys or change firmware Secure Boot keys. The reference host currently reports Secure Boot disabled, no measured UKI/OS, and `kexec_load_disabled=0`; therefore this branch must **not** be described as EAC-ready until the remaining signing and measured-boot work is completed and verified.

The host is AMD. The profile deliberately does not add the Intel-only `intel_iommu=on` flag; the owner's current AMD-Vi logs already show IOMMU initialization and interrupt remapping. The profile requests translated IOMMU operation rather than passthrough.

## Read-only verification after a build/boot

After the EAC specialisation has been built and intentionally selected, inspect:

```bash
uname -r
cat /sys/kernel/security/lockdown
cat /sys/kernel/security/lsm
cat /proc/sys/kernel/kexec_load_disabled
cat /sys/module/module/parameters/sig_enforce 2>/dev/null || true
dmesg | grep -Ei 'AMD-Vi|IOMMU'
bootctl status
```

Expected kernel-side indicators include a release ending in `-cachyos-lto-eac`, `integrity` selected in the lockdown file, `bpf` in the active LSM list, kexec disabled, and AMD-Vi/IOMMU using translated domains. These checks do not prove that Epic accepts the signing key or that TPM measurements satisfy its attestation.

Do not enroll, delete, or reset firmware keys as part of this branch's kernel test. Keep the existing default boot entry available as the recovery path.

## Upstream references

- [Epic Games: Easy Anti-Cheat Linux v2 / Fortnite Linux Beta requirements](https://www.epicgames.com/site/en-US/news/easy-anti-cheat-linux-v2-fortnite-beta)
- [CachyOS EAC kernel build configuration](https://github.com/CachyOS/linux-cachyos/blob/master/linux-cachyos-eac/PKGBUILD)
- [Pinned Nix CachyOS kernel package source used by this repository](https://github.com/xddxdd/nix-cachyos-kernel/tree/306480b9096055a06503167f975c027e244dd839/kernel-cachyos)
