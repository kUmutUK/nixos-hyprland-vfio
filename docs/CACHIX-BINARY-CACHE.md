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
`scx-cpumask-test` NixOS specialisation. Before compiling, it generates the
kernel `.config` and requires all of the following:

- `CONFIG_MAXSMP` is disabled.
- `CONFIG_NR_CPUS=128`.
- `CONFIG_SCHED_CLASS_EXT=y`, `CONFIG_PREEMPT_RT=y`, `CONFIG_SCHED_BORE=y`,
  and `CONFIG_LTO_CLANG_THIN=y` remain enabled.

The profile intentionally does not require `CONFIG_CPUMASK_OFFSTACK=y`. On
x86, `MAXSMP` selects `CPUMASK_OFFSTACK`; disabling `MAXSMP` removes that
implicit selection. The profile does not enable `DEBUG_PER_CPU_MAPS` merely
to expose the optional `CPUMASK_OFFSTACK` prompt: upstream Kconfig documents
that debug option as adding a fair amount of code and decreasing performance.
The workflow therefore fails only if `CPUMASK_OFFSTACK` is unexpectedly
enabled.

The publisher collects every declared kernel output (`out`, `modules`, and
`dev`) through Nix's `^*` selector and pushes those paths plus their runtime
closures. It does **not** build or publish the daily/default kernel or the EAC specialisation, nor the complete NixOS system toplevel, LSFG-VK, MAKO Renderer, or unrelated packages. A cache miss for those other profiles can still require a local build.

The SCX profile is a diagnostic experiment based on the observed
`bpf_cpumask_create()` allocation failures. It changes only `MAXSMP` and
`NR_CPUS` from the daily kernel's configuration, using a distinct
`-cachyos-lto-scx-test` release/module suffix. The test is intended to help
determine whether the very large configured CPU bitmap is related to the
scheduler allocator failures. It is **not** a proven root-cause fix and has not
passed physical-host boot or scheduler validation merely because CI can build
it.

The current `nixos/flake.lock` pins the CachyOS source to `d88f87339ebb0e4312c2c9bed72a267ded465b80`, its nested `nixos-unstable-small` Nixpkgs package set to `43844b09b2316c3e6c5949429378742b263e003d`, and the root `nixos-unstable` Nixpkgs package set to `c555305170f8bdcc9d420912c04cdf3d6d61d08c`. These are distinct lock nodes. The selected RT-Bore package is 7.3.7. The cache publisher must be dispatched manually from the current
`main` branch after the profile is introduced or its derivation changes. No
successful publication of the new SCX test derivation is recorded yet, so its
remote store paths must be treated as unconfirmed until the manual run
completes.

The separate **CachyOS Kernel Build (manual)** workflow still validates and
builds the daily/default and EAC kernel profiles; it does not publish to
Cachix. The **Full NixOS System Build** workflow also consumes the public
cache read-only. Neither workflow changes the manual publisher's one-profile
scope.

## Credentials and verification

The publisher is manual and requires a GitHub Actions secret named
`CACHIX_AUTH_TOKEN` with write permission. The signing public key is read-only
in the workflow; restricted daemon trust remains in
`nixos/hosts/nixos/configuration.nix`, not in a client-supplied flake setting.

Use the [README maintainer binary-cache section](../README.md#maintainer-binary-cache-cachix-activation)
for the Fish commands that inspect every declared SCX test kernel output
through the local store and remote Cachix store, and for the matching dry-run
substitution check. A successful remote `nix path-info --store` query proves
that Cachix advertises the path; it does not alone prove that Nix will choose
it during a build.
