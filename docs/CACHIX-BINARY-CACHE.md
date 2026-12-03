# Cachix binary cache

This repository uses a project-owned Cachix cache for custom CachyOS kernel
artifacts. The cache is an optimization only: a missing or untrusted path falls
back to a local Nix build.

Cachix signatures authenticate Nix store paths only. They do **not** sign the
EFI kernel image or boot manager, establish an Epic-trusted signing identity,
or satisfy Secure Boot / TPM measured-boot requirements. Publishing any kernel
derivation to this cache is not the same as publishing an EAC-ready signed boot
path.

## Cache dashboard

Open the cache's Cachix web dashboard:

- https://app.cachix.org/cache/kumutuk-nixos-hyprland-vfio

Use this page to inspect the cache in a browser.

## Nix substituter endpoint

The URL configured for Nix is:

```text
https://kumutuk-nixos-hyprland-vfio.cachix.org
```

The dashboard URL (`app.cachix.org`) is a web interface, not the Nix
substituter endpoint. Keep the `.cachix.org` endpoint in
`nixConfig.extra-substituters` and the daemon-level
`nix.settings.substituters` configuration. Keep the trusted signing public
key in the root-managed NixOS `nix.settings.trusted-public-keys` configuration.

## What the manual publisher caches

The manual **CachyOS kernel binary cache (manual)** workflow
(`.github/workflows/cache.yml`) builds and publishes **only** the
`eac-rt-bore-lto` NixOS specialisation. Before compiling, it generates the
EAC kernel `.config` and requires:

- RT-Bore, `CONFIG_PREEMPT_RT=y`, and `CONFIG_LTO_CLANG_THIN=y`.
- Lockdown LSM, BPF syscall/BPF LSM, module signing, and the secondary trusted
  keyring options to be enabled.
- `CONFIG_MODULE_SIG_HASH="sha512"` and `CONFIG_MODULE_SIG_ALL=y`.
- `CONFIG_MODULE_SIG_FORCE` and forced lockdown integrity to remain disabled,
  along with the machine keyring, hibernation, ACPI table upgrade, IOMMU
  passthrough, and PCI ACS override.

`MODULE_SIG_ALL` signs built kernel modules with the build's configured
module-signing certificate. It does **not** sign the EFI kernel image with an
Epic-accepted key, sign the boot manager, or establish Secure Boot/TPM
measured-boot readiness. Signature enforcement remains disabled because the
previous enforced-signature EAC experiment rejected initrd modules and made
the host unbootable.

The publisher collects every declared EAC kernel output (`out`, `modules`,
and `dev`) through Nix's `^*` selector and pushes those paths plus their
runtime closures. It does **not** build or publish the primary daily/default
kernel, the two inactive legacy kernel alternatives, the complete NixOS
system toplevel, LSFG-VK, MAKO Renderer, or unrelated packages.

The daily/default kernel (the primary/default kernel) is the boot-tested CachyOS 7.3.7
`linux-cachyos-rt-bore-lto-scx-test` derivation. It retains the diagnostic
cpumask settings (`MAXSMP` disabled and `NR_CPUS=128`) and is now the normal
daily boot entry rather than a separate specialisation. On the reference
host, the kernel booted, `systemctl --failed` reported no failed units, the
AMD GPU was bound to `amdgpu`, and the VFIO/KVM modules and USB keyboard/mouse
were detected. Bpfland 1.1.5 initially returned `ops.init() failed (-12)`;
SCX Loader retried and then reported the scheduler attached. This is a
successful boot/runtime smoke test, not a benchmark or proof that the
cpumask setting fixed the original allocator issue.

The current `nixos/flake.lock` pins the CachyOS source to
`d88f87339ebb0e4312c2c9bed72a267ded465b80`, its nested
`nixos-unstable-small` Nixpkgs package set to
`43844b09b2316c3e6c5949429378742b263e003d`, and the root
`nixos-unstable` Nixpkgs package set to
`c555305170f8bdcc9d420912c04cdf3d6d61d08c`. These are distinct lock nodes.
The selected RT-Bore package is 7.3.7. Dispatch the EAC publisher manually
from the current `main` branch after the EAC profile or its derivation changes. No successful publication of the current EAC derivation
is claimed yet; treat its remote store paths as unconfirmed until the manual
run completes.

The separate **CachyOS Kernel Build (manual)** workflow also validates and
builds **only** the EAC kernel package; it does not build the primary kernel
or publish to Cachix. The **Full NixOS System Build** workflow consumes the
public cache read-only. A cache miss for the main kernel in that workflow may
still require a local build.

## Credentials and verification

The publisher is manual and requires a GitHub Actions secret named
`CACHIX_AUTH_TOKEN` with write permission. The signing public key is read-only
in the workflow; restricted daemon trust remains in
`nixos/hosts/nixos/configuration.nix`, not in a client-supplied flake setting.

Use the [README maintainer binary-cache section](../README.md#maintainer-binary-cache-cachix-activation)
for the Fish commands that inspect every declared EAC kernel output
through the local store and remote Cachix store, and for the matching dry-run
substitution check. A successful remote `nix path-info --store` query proves
that Cachix advertises the path; it does not alone prove that Nix will choose
it during a build.
