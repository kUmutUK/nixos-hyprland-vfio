# Btrfs and kernel management

This reference configuration uses NixOS-managed Snapper/Btrfs services and a Flake-selected CachyOS kernel. Prefer the declared NixOS interfaces over tools that expect an Arch package manager.

## Btrfs Assistant 2.3.x

The currently locked root Nixpkgs revision provides Btrfs Assistant 2.3.2. Use its privileged launcher for the full GUI:

```bash
btrfs-assistant-launcher
```

The launcher uses the package's Polkit/pkexec policy to start its privileged GUI path. The plain `btrfs-assistant` entry point can run the UI as the ordinary desktop user. On the reference host, that mode produced:

```text
Failed to iterate over the subvolumes of "/" : Could not search B-tree
ERROR: can't perform the search: Operation not permitted
```

The same read-only `btrfs subvolume list -t /` operation failed as the unprivileged user and succeeded under `sudo`, listing the existing root, home, snapshots, and other subvolumes. This indicates a permission boundary for that operation; it does not by itself indicate Btrfs corruption. The Home Manager Fish alias maps `btrfs-assistant` to `btrfs-assistant-launcher`, so the normal terminal command uses the intended 2.3.x authorization path. Run the GUI as your desktop user and let Polkit request authorization; do not start the GUI with `sudo`.

### Hyprland Polkit authentication agent

The graphical authentication agent is a separate user-session service. It must be running for Polkit dialogs to be presented in Hyprland. The reference host's diagnostic log showed `No session for cookie` while `hyprpolkitagent` was absent from the process list. That means the graphical session had no registered Polkit agent when Btrfs Assistant invoked pkexec.

The Nixpkgs `hyprpolkitagent` package installs its executable at `$out/libexec/hyprpolkitagent`, not `$out/bin/hyprpolkitagent`. Home Manager defines `hyprpolkitagent.service` with that exact store path and enables it for `graphical-session.target`. Serpantinum is started by systemd/uwsm on that same target, so the graphical authentication agent starts with the desktop session and stops when the session ends. The Hyprland startup callback also imports `WAYLAND_DISPLAY` and the D-Bus activation environment, then restarts the agent to cover any environment-import race.

After rebuilding and logging into Hyprland, verify the service before opening Btrfs Assistant:

```bash
systemctl --user status hyprpolkitagent.service --no-pager
journalctl --user -b -u hyprpolkitagent.service --no-pager
```

The expected state is `active (running)`. Then start `btrfs-assistant-launcher` from the desktop user session; Polkit should present the graphical authorization dialog.

The host enables `security.polkit` and `security.polkit.enablePkexecWrapper`; the latter creates the setuid entry point at `/run/wrappers/bin/pkexec` used by the Btrfs Assistant launcher and Kernel Manager's restricted helper. It also configures Snapper's `root` and `home` profiles and enables Snapper timeline/cleanup timers. Keep scheduling declarative: `services.btrfs.autoScrub` and `services.snapper` own automatic maintenance and snapshot cadence. Do not enable Btrfs Assistant's traditional-distro cron scheduling on top of those services.

### Why this guide does not force 3.0.0

Upstream Btrfs Assistant 3.0.0 (14 October 2026) changes the package architecture: the GUI becomes rootless and privileged filesystem operations move to a separate D-Bus-activated helper. The upstream changelog explicitly says packaging and operation are affected. The currently locked Nixpkgs package remains 2.3.2. A safe NixOS upgrade therefore needs to package and wire the 3.0.0 helper executable, D-Bus service and system-bus policy, systemd helper unit, and Polkit action together. Merely overriding the version or source hash would leave the authorization architecture incomplete. Keep 2.3.2 and use its launcher until the complete 3.0.0 integration is built and tested.

## CachyOS kernel management on NixOS

Kernel selection remains declarative in `nixos/flake.nix`:

```nix
boot.kernelPackages = rtBoreLtoV3ScxTestKernelPackagesFor config.kumutuk.host.kernelKcfi;
```

### Waydroid Binder on the pinned kernel

The locked CachyOS 7.3.7 RT-Bore-LTO config enables the Rust Binder implementation as a built-in kernel feature (`CONFIG_ANDROID_BINDER_IPC_RUST=y`) and disables the legacy C Binder driver. It retains the standard `binder`, `hwbinder`, and `vndbinder` device names through `CONFIG_ANDROID_BINDER_DEVICES`. There is therefore no legacy `binder_linux.ko` to load: `binder_linux` is intentionally absent from `boot.kernelModules`. This avoids asking `systemd-modules-load` to load a module the selected kernel does not provide; it does not change the selected kernel or Waydroid's userspace configuration.

The `eac-cachyos-signed` specialisation selects the official prebuilt CachyOS `linux-cachyos-eac` package at `7.3.7-2` and the matching `systemd-boot-cachyos-signed` binary. The locked upstream EAC metadata still reports `7.3.5-2`; the local Flake deliberately overrides the EAC kernel and headers to the verified official `7.3.7-2` archives with explicit hashes. This selected package version is therefore a local override, not the upstream version recorded in `flake.lock`. The primary/default 7.3.7 SCX kernel remains unchanged. NixOS builds the EAC entry's LUKS/Btrfs initrd against the existing host config. After NixOS generates its boot entries, the post-install hook replaces the standard systemd-boot and fallback EFI binaries with the CachyOS-signed loader; the existing firmware entry is reused, so no separate EAC NVRAM entry is needed. The public CA is available at `/etc/cachyos-eac/cachyos-eac-ca.der` and is copied as a regular DER file into sbctl's custom DB certificate directory. Once the local sbctl DB key exists, the hook signs normal NixOS kernel EFI images while preserving the official CachyOS-signed EAC kernel unchanged. Firmware key enrollment and Secure Boot activation remain manual. See [CachyOS EAC signed kernel](EAC-RT-BORE-LTO.md).

The repository includes a **native Qt 6 NixOS Kernel Manager desktop app**. Its layout follows the compact, table-first approach of CachyOS Kernel Manager: one main window, a kernel/version/category/status table, a short status line, and a small row of action buttons. System information and the Flake kernel expression open in separate read-only dialogs rather than occupying permanent navigation pages. The layout borrows the visual simplicity, not CachyOS's Arch package-install behavior: this app manages the daily/default kernel declared by `boot.kernelPackages` and does not install or remove arbitrary kernel packages. The opt-in EAC specialisation is a separate systemd-boot entry, not a second package row or selectable package in this GUI. Launch it from the application menu (**NixOS Kernel Manager**) or run:

```bash
nixos-kernel-manager
```

At startup, the app opens one restricted Polkit helper session through `/run/wrappers/bin/pkexec`. The Hyprland Polkit agent presents the graphical administrator-authentication dialog before the Kernel Manager window is shown. The main window remains hidden until the helper confirms successful authentication; cancelling the prompt closes the hidden app without showing the manager. The helper then stays alive for the lifetime of the Kernel Manager window and serves the initial systemd-boot/generation inspection plus subsequent lock updates and system switches over a narrow, fixed command protocol. The app does not launch a new `pkexec` process for each action; closing the app terminates the helper session and the next launch asks once again. Those two commands (`bootctl list` and `nix-env --profile /nix/var/nix/profiles/system --list-generations`) run inside the restricted helper as root, fixing the permission failures on `/boot/loader/loader.conf` and `/nix/var/nix/profiles/system.lock`. The Qt window itself always runs as the desktop user; do not launch the whole GUI with `sudo` or `pkexec`. On NixOS, the app calls the setuid wrapper at `/run/wrappers/bin/pkexec` explicitly rather than resolving the ordinary, non-setuid `pkexec` executable from the Nix store. If an authenticated session later ends, **Refresh status** requests a new one.

The manager reports the running kernel plus the Flake expression for the daily/default `boot.kernelPackages` profile and the locked `cachyos-kernel` revision using ordinary read-only inspection. Its evaluated profile path is `nixosConfigurations.nixos.config.boot.kernelPackages.kernel`; it does not evaluate the separate `specialisation."eac-cachyos-signed"` path. When the EAC entry is booted, `uname -r` reports that running kernel, but the manager's declared-profile view remains the daily/default kernel. Kernel actions remain separate: updating only the `cachyos-kernel` input in `flake.lock`, building only the daily/default selected kernel without activation, or running an explicit full-system `nixos-rebuild switch`. Each mutating action has a Qt confirmation dialog and Kitty shows the complete command output. The lock update and system switch reuse the already-authorized helper process, so neither action triggers another password prompt while the window remains open. The kernel-only build stays unprivileged. The graphical prompt is provided by the Hyprland Polkit agent, not a terminal sudo prompt.

**Safety boundaries:**

- Kernel selection remains in the Flake; the manager does not install Arch/AUR packages, write boot entries, or edit `boot.kernelPackages`.
- Updating changes only the CachyOS Flake lock entry through the restricted Polkit helper. It does not build or activate a kernel.
- Kernel-only build runs as the desktop user through the Nix daemon; it does not request administrator authorization or switch the running system.
- Full-system rebuild is a separate, explicit activation through the restricted `pkexec` helper and the graphical Polkit agent. It does not update the lock file.
- The helper accepts only three fixed operations during the single authenticated session: read-only system inspection, CachyOS lock-input update, and the configured `#nixos` system switch. Requests contain no user-supplied command or filesystem path. It does not provide a root shell, arbitrary command execution, or passwordless sudo.
- The manager reflects the current Flake's daily/default kernel expression. It does not offer an LTS choice because the old LTS specialisation has been removed, and it does not expose the EAC specialisation as a package-management choice. Use the separate systemd-boot entry and the documented manual kernel-build/cache workflows for the EAC experiment.

The existing Fish aliases remain available: `nup` updates the pinned CachyOS Flake input and lock metadata only; **it does not activate the new kernel**. `nrs` builds and activates the currently declared system. The manager is a NixOS front-end, not a port of the CachyOS Kernel Manager.

## Read-only checks

These commands inspect the current state without changing the filesystem or boot configuration:

```bash
# Confirm the active kernel release.
uname -r

# Confirm the installed Snapper configurations.
sudo snapper list-configs

# Confirm Btrfs subvolume visibility with the privileges required by btrfs-progs.
sudo btrfs subvolume list -t /

# Confirm the authorization and snapshot timers.
systemctl is-active polkit.service snapper-timeline.timer snapper-cleanup.timer
```

A successful read-only listing is not a substitute for testing Btrfs Assistant's GUI actions. Do not test delete, restore, balance, or scrub actions merely to validate the application; keep GUI verification to opening the app, reading the Overview/Subvolumes/Snapper views, and confirming that the two Snapper profiles appear.
