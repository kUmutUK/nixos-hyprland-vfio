# Cachix binary cache

This repository uses a project-owned Cachix cache for the custom CachyOS RT-Bore-LTO kernel artifacts.

## Cache dashboard

Open the cache's Cachix web dashboard:

- https://app.cachix.org/cache/kumutuk-nixos-hyprland-vfio

Use this page to inspect the cache in a browser.

## Nix substituter endpoint

The URL configured for Nix is:

```text
https://kumutuk-nixos-hyprland-vfio.cachix.org
```

**Important:** the dashboard URL (`app.cachix.org`) is a web interface, not the Nix substituter endpoint. Keep the `.cachix.org` endpoint in `nixConfig.extra-substituters` and the daemon-level `nix.settings.substituters` configuration. Keep the trusted signing public key in the root-managed NixOS `nix.settings.trusted-public-keys` configuration.

The cache workflow and verification commands are documented in the [README's maintainer binary-cache section](../README.md#maintainer-binary-cache-cachix-activation).
