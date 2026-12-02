# Cachix binary cache

This repository uses a project-owned Cachix cache for custom CachyOS kernel
artifacts. The cache is an optimization only: a missing or untrusted path falls
back to a local Nix build.

Cachix signatures authenticate Nix store paths only. They do **not** sign the
EFI kernel image or boot manager, establish an Epic-trusted signing identity,
or satisfy Secure Boot / TPM measured-boot requirements. Publishing an EAC
kernel derivation to this cache is not the same as publishing an EAC-ready
signed boot path.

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

The manual **CachyOS kernel binary cache** workflow
(`.github/workflows/cache.yml`) builds every declared output
(`out`, `modules`, and `dev`) from **both** kernel derivations:

```nix
nixosConfigurations.nixos.config.boot.kernelPackages.kernel
nixosConfigurations.nixos.config.specialisation."eac-rt-bore-lto".configuration.boot.kernelPackages.kernel
```

It publishes the daily/default RT-Bore-LTO kernel and the separate EAC
RT-Bore-LTO specialisation, including both profiles' declared outputs and
runtime closures. It does **not** publish the complete NixOS system toplevel,
LSFG-VK, MAKO Renderer, or unrelated packages. The separate
**CachyOS Kernel Build (manual)** workflow still builds both kernels as a
build-validation job; it does not publish to Cachix.

At the 2 December 2026 lock snapshot, the CachyOS source is pinned to
`74cacfa307a5632b0959ad548b7e80a60e637ce7`; its RT-Bore kernel package is
7.3.7. The EAC specialisation uses a distinct
`-cachyos-lto-eac` release/module suffix and therefore has store paths
different from the daily kernel.

The historical Cachix run [#6](https://github.com/kUmutUK/nixos-hyprland-vfio/actions/runs/45585464741)
completed on 25 November 2026 and published the then-selected daily
RT-Bore-LTO 7.3.5 output. It predates the EAC specialisation and the 2 December
lock refresh; it does not prove that the current 7.3.7 daily or EAC outputs are
present. The updated publisher now builds and publishes both profiles. Dispatch
it from the current `main` branch and verify all outputs for both derivations
before relying on a cache hit.

## Credentials and verification

The publisher is manual and requires a GitHub Actions secret named
`CACHIX_AUTH_TOKEN` with write permission. The signing public key is read-only
in the workflow; restricted daemon trust remains in
`nixos/hosts/nixos/configuration.nix`, not in a client-supplied flake setting.

Use the [README maintainer binary-cache section](../README.md#maintainer-binary-cache-cachix-activation)
for the Fish commands that inspect every declared daily and EAC kernel output
through the local store and remote Cachix store, and for both dry-run checks. A
successful remote `nix path-info --store` query proves that Cachix advertises
the path; it does not alone prove that Nix will choose it during a build.
