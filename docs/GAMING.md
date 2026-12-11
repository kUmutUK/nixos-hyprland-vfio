# Gaming guide

How the host-side gaming stack in this repository is wired, and which knobs
are per-game. This guide documents the behavior introduced by the 24 November
feature waves and the later Flake lock refresh; the README keeps provenance and
validation records, and INSTALLATION.md keeps the machine setup steps.

## Experimental Darling-LoL (opt-in)

This repository can expose the upstream [Darling-LoL](https://github.com/lucannez64/darling-lol)
launcher, but it is **disabled by default**. Darling is a macOS compatibility
layer, not Wine/Proton and not a Windows emulator. The project targets the
macOS League of Legends client on x86-64 Linux.

To add only the pinned launcher command to the system profile, set this in
`nixos/hosts/nixos/configuration.nix`:

```nix
programs.darling-lol.enable = true;
```

Then rebuild and launch it as the normal `localhost` user (never with
`sudo`):

```bash
sudo nixos-rebuild switch --flake /etc/nixos/nixos#nixos
darling-lol
```

The module pins upstream commit
`152173b2992e301e2a6b6242b47bfa79ae775f10` and calls the upstream Nix flake;
it does not add a moving input to this repository's lock file. The upstream
launcher builds Darling in a writable per-user workspace on first setup; it
does **not** provide a prebuilt Darling runtime or Riot/game files. Upstream
currently asks for roughly 40–50 GiB for the runtime build and installation.
The system module enables `autoSubUidGidRange` for `localhost` only while the
feature is enabled. Run the upstream `darling-lol --doctor` and
`darling-lol --perf` diagnostics before drawing conclusions about compatibility.

**Do not launch it while this upstream warning remains in place.** The
upstream README reports 3-day suspensions for unsupported third-party tools,
warns that permanent account restrictions are possible, and explicitly says
`DON'T USE IT RN`. This repository therefore exposes only an opt-in launcher:
it does not enable or autostart it, and it does not change any anti-cheat,
kernel, Mesa/RADV, Proton, VFIO, or game-client files. Even after the upstream
warning changes, this integration is not Riot approval and cannot guarantee
account safety. AMD RADV has been exercised upstream, but its published
performance result is from an RX 6600 system; that is not a performance or
compatibility guarantee for this host's RX 6700 XT.

## System-wide Mesa and RADV

The host now selects a repository-pinned **Mesa 26.3.1 with the RADV PFP_SYNC_ME restoration** for both graphics ABIs:

- `hardware.graphics.package = mesaRadvPfp.mesa64` supplies the 64-bit system graphics stack.
- `hardware.graphics.package32 = mesaRadvPfp.mesa32` supplies the corresponding i686 stack for Wine/Proton and 32-bit Vulkan applications.
- Both derivations start from the same SHA-256-pinned upstream Mesa 26.3.1 source archive and apply the same PFP change to `src/amd/vulkan/radv_cs.c`.
- The override preserves the Nixpkgs Mesa build features and patches, including the host's OpenGL/Gallium/EGL/GBM components. The minimal local `~/radv-pfp` Meson options (`opengl=false`, empty Gallium drivers, `egl=false`, `glx=false`, and `gbm=false`) are intentionally not copied into the system packages.
- `AMD_VULKAN_ICD=RADV` selects RADV; `RADV_PERFTEST=gpl` remains the only enabled RADV performance-test flag. Do not re-add `nggc`: it is already enabled by default for the RX 6700 XT's GFX10.3 generation.
- `MESA_SHADER_CACHE_MAX_SIZE=12G` controls the per-user Mesa disk shader cache. DXVK/Proton caches remain separate.

### Patched RADV-PFP source and package

The source archive is `https://archive.mesa3d.org/mesa-26.3.1.tar.xz`, locked by SRI SHA-256:

```text
sha256-Tk5Djqx7hAqTg5iMu3wI2tgEHaVEuTGfwm0xn6c0iWE=
```

The patch restores `AC_BARRIER_PFP_SYNC_ME` for GFX-engine cache flushes when the flush includes the color/depth, vertex, pixel, or compute synchronization bits. The patch is restricted to the cache-flush function and is applied identically to the 64-bit and 32-bit Mesa derivations. The original local source directory had no Git metadata or upstream commit identity; the pinned release archive hash and the exact patch logic are therefore the reproducible provenance recorded here.

The source transformation is maintained in `scripts/apply-radv-pfp.py` and invoked by the Mesa derivation. The existing `scripts/test-radv-config.py` regression test executes that exact helper against temporary Mesa-like source trees: it verifies a single successful insertion and fail-closed behavior for an already-patched file, a missing target function, and duplicate target definitions. These fixture tests validate the patching logic; they do not replace building either Mesa ABI or testing the resulting driver with the live Vulkan loader.

The Flake exposes the exact host-selected packages for explicit builds:

```bash
cd nixos
nix build --no-link .#mesa-radv .#mesa-radv-32
nix build --no-link .#nixosConfigurations.nixos.config.system.build.toplevel
```

The second command builds the complete system closure. Normal push/PR CI evaluates the exact host-selected Mesa/RADV derivations for both ABIs and the pinned application-package derivations, and runs the configuration regression checks, but deliberately does not compile package outputs. The separate manual `.github/workflows/cache-mesa-radv.yml` workflow builds every declared output of both host-selected Mesa ABIs and publishes them to the project Cachix cache; it verifies the two derivation aliases before building and checks the remote paths after upload. The manually dispatchable and weekly `.github/workflows/full-system-build.yml` workflow still builds the complete NixOS toplevel, including both graphics ABIs and active system packages. It consumes matching kernel/Mesa cache paths read-only and builds misses; neither workflow activates the host configuration or proves live Vulkan-loader selection.

After deploying the repository change and successfully rebuilding the host, inspect the system-managed driver directories and Vulkan loader choice:

```bash
find -L /run/opengl-driver/share/vulkan/icd.d -maxdepth 1 -type f -name 'radeon_icd*.json' -print
find -L /run/opengl-driver-32/share/vulkan/icd.d -maxdepth 1 -type f -name 'radeon_icd*.json' -print
VK_LOADER_DEBUG=driver vulkaninfo --summary 2>&1
```

Do not point global `VK_ICD_FILENAMES` or `LD_LIBRARY_PATH` at the old `~/radv-pfp/install` prefix. NixOS owns the system ICD paths through `hardware.graphics`; the local installation is no longer the system's package source.

## NTSync (kernel-side game synchronization)

`boot.kernelModules` loads the mainline `ntsync` driver and a udev rule grants
the `users` group 0660 access to `/dev/ntsync`. Proton 10+ and recent Wine
builds detect the device automatically and move the Windows synchronization
primitives (the `WaitForSingleObject` family) into the kernel, which reduces
spin-wait latency and improves frame-time consistency. Older Proton versions
silently keep the userspace implementation; nothing breaks when the module is
absent, so NTSync is an optimization, not a dependency.

- Diagnostics: `WINEDEBUG=+ntsync` in a game's launch options logs whether the
  ntsync path is used; `modinfo ntsync` checks module availability on the
  running kernel.
- Per-game opt-out for a game that misbehaves with ntsync: set
  `PROTON_NO_NTSYNC=1 %command%` in the game's Steam launch options.
- VFIO: ntsync owns no PCI device; the Windows VM's GPU handoff is unaffected.

## GE Proton (declarative, per game)

`programs.steam.extraCompatPackages = [ pkgs.proton-ge-bin ]` installs the
nixpkgs GE Proton binary package (GE-Proton11-15 at the 2 December locked
nixpkgs revision) as a Steam compatibility tool. Select it per game: Steam →
game Properties → Compatibility → force the use of a specific Steam Play
compatibility tool → GE-Proton. Valve's Proton remains the global default, and
`protonup-qt` remains available for ad-hoc, unpinned installs outside the
flake. GE updates arrive with the flake lock: the weekly `nup` (flake update)
plus a rebuild upgrades GE Proton together with everything else.

## Gamescope Steam session (console experience)

`programs.steam.gamescopeSession` adds one additional entry to the greetd
session list; the default login remains Hyprland, and the desktop layer
(Waybar, mpvpaper, Pyprland) is untouched. Log out and pick the Gamescope +
Steam session for a console-style session: Gamescope is the only compositor,
games get direct fullscreen page flips at 2560x1440 with immediate flips and a
grabbed cursor, and MangoHud/GameMode still apply through launch options.
The CS2 `gamescope -f -w 1440 -h 1440 -W 2560 -H 1440 -S stretch ...` launch
line is unnecessary inside this session — Gamescope already is the session;
use `gamemoderun mangohud %command%` there instead.

## GameMode and the coordinated host profiles

GameMode continues to raise scheduling priority (`renice = 10`), I/O priority,
and the AMD GPU performance level while a game runs. Its `custom.start` and
`custom.end` hooks now call the shared `host-profile` helper. The first active
GameMode client stores the selected manual profile, temporarily enters Gaming,
and restores the previous profile when the final client exits. A failed profile
switch is best-effort and does not block the game. The mpvpaper watchdog — not
GameMode — remains the single authority for the live-wallpaper service.

| Command | PPD | sched_ext |
|---|---|---|
| `host-profile desktop` | Balanced | Restore configured default |
| `host-profile gaming` | Performance | Gaming |
| `host-profile low-latency` | Performance | LowLatency |
| `host-profile vm` | Performance | Server |

Use `host-profile status` to inspect the saved profile, scx-loader state, and
PPD mode. The VM profile is manual; it is not automatically coupled to
libvirt. The existing PPD and scx-loader services remain the only authorities:
this adds no second GameMode daemon, no Ananicy-cpp, and no second sched_ext
manager.

The scx-loader D-Bus scheduler-management action is protected by Polkit.
NixOS grants only `org.scx.loader.manage-schedulers` to the `localhost`
Unix account. This lets GameMode's per-user daemon run the `game-start` /
`game-end` hooks to change and restore sched_ext without a password dialog.
The same narrowly scoped grant also covers manual `scxctl`
scheduler-management calls made as that account; it does not grant general
sudo or passwordless root access.

## AMD GPU Waybar telemetry

The `custom/amdgpu` Waybar module reads the kernel's AMDGPU sysfs interface
without changing power, clocks, fan policy, or performance state. It reports
GPU busy percentage, VRAM used/total, Edge and Junction temperatures when
exposed, the current graphics clock, average/instantaneous power, and fan RPM.
The optional sensor fields are shown as unavailable when the driver does not
export them. The module refreshes every two seconds; clicking it opens the
AMD-enabled `nvtop` TUI in Kitty.

The reader selects the first AMD DRM card exposed under
`/sys/class/drm/card*/device`. On a single-GPU VFIO host, the module reports
telemetry as unavailable when no AMD DRM card is present (for example while
the GPU is bound to `vfio-pci`). It does not write to sysfs. The underlying
interfaces are documented in the
[Linux kernel AMDGPU monitoring documentation](https://www.kernel.org/doc/html/latest/gpu/amdgpu/thermal.html).

## NVMe I/O scheduler and kernel options

The pinned CachyOS kernel already compiles ADIOS (`MQ_IOSCHED_ADIOS`). The
reference default remains `none`; the optional `kumutuk.host.nvmeScheduler`
setting accepts `none` or `adios`. First confirm that the running kernel
exposes ADIOS with:

```bash
cat /sys/block/nvme0n1/queue/scheduler
```

Compare both schedulers using the same workload. Keep `none` unless repeated
measurements on the MP600 CORE XT justify changing the default. CachyOS
Settings 1.4.9 also uses `none` for NVMe, `mq-deadline` for non-rotational
SATA/eMMC, and `bfq` for rotational disks; the host udev rules follow that
device-class policy.

### Memory, ZRAM, and writeback policy

The host follows the CachyOS sysctl baseline for its ZRAM-first swap layout:
`vm.swappiness=100`, `vm.vfs_cache_pressure=50`,
`vm.page-cluster=0`, `vm.dirty_background_ratio=3`, and
`vm.dirty_ratio=10`. These tune reclaim and writeback behavior; they are not
guaranteed FPS increases. ZRAM keeps priority 100 above encrypted disk swap
(priority 10). Device-specific dirty-page caps apply only to removable media,
HDDs, SD/eMMC, and USB storage; the internal MP600 NVMe is not capped by those
rules. Re-test workload latency and memory pressure after changing this policy.

BBRv3 is selected explicitly through the pinned CachyOS kernel derivation.
This is TCP congestion control, not a CS2 FPS optimization or a change to the
game's UDP traffic. KCFI is available as the opt-in `kernelKcfi` host option
and remains disabled by default. AutoFDO remains disabled.

## Benchmark capture and reporting

Use the same CS2 scene, resolution, graphics settings, warm-up, and capture
duration for each comparison. Save a MangoHud CSV, then capture the host state
and summarize the samples:

```bash
bash scripts/benchmark-capture.sh none path/to/none.csv
bash scripts/benchmark-capture.sh adios path/to/adios.csv
```

The local report stores the kernel, NixOS system generation, CPU/RAM, PPD,
scx-loader, GameMode, NVMe scheduler, and available AMDGPU sysfs readings.
When a CSV is supplied it reports average FPS, 1% low FPS (mean of the lowest
1% of samples), average frametime, and frametime p99. The standalone report
can also be run directly:

```bash
python3 scripts/benchmark-report.py path/to/mangohud.csv
```

The tool is local-only and does not upload data.

## Shader cache sizing

`MESA_SHADER_CACHE_MAX_SIZE=12G` (system-wide environment) keeps large games
from evicting compiled shaders from Mesa's on-disk cache; eviction would force
recompiles and startup stutter on later launches. The cache is per-user under
`~/.cache` and can reach 12 GiB; DXVK/Proton keep their separate caches inside
game prefixes.

## VM backup and health checks

`scripts/backup-vm.sh` now checks the converted qcow2 before publishing,
writes and verifies a SHA-256 sidecar, and prunes only older backups whose own
sidecars verify. The weekly `vm-backup.timer` is disabled until both an
external mountpoint and its expected filesystem UUID are set in
`host-settings.nix`. At run time, an absent mount is a safe skip and a
different mounted UUID is rejected. Use a dedicated external disk, never the
partition holding the live Windows image.

The backup helper and VFIO QEMU hook share
`/run/lock/vfio-win10-domain.lock`. VM `prepare` starts the persistent
`vfio-win10-domain-lock.service` before stopping the desktop, and `release`
stops it only after GPU and desktop recovery. A manual or timer-driven backup
takes an exclusive `flock` on the same file before checking the guest state
and holds it through conversion, checksum verification, and retention. This
prevents a new VM start while an offline backup is reading the disk and
prevents a backup from starting while the VM owns the GPU. If a hook is
interrupted and the lock unit remains active, first verify that `win10` is
shut off and the GPU/desktop are recovered, then inspect and stop
`vfio-win10-domain-lock.service` deliberately; do not delete the lock file.

USBGuard remains audit-safe by default (`allow/keep`). The optional
`usbguardMode = "enforce"` must only be selected after generating and reviewing
a rules file that explicitly covers the host keyboard, Razer mouse, and VM
passthrough devices. Do not enable enforcement with an incomplete policy.

WirePlumber now gives the onboard analog output higher session priority than
the monitor HDMI sink while retaining the separate VG27AQ1A no-suspend rule.
A previously saved user default may override the priority; run
`wpctl clear-default` once if necessary, then reconnect the headphones.

`scripts/vfio-health.sh` is a read-only health report for the host and VFIO
handoff. It reads GPU/audio PCI addresses from the deployed libvirt hook and
the Windows primary `vda` disk path from the registered libvirt XML; explicit
`VFIO_HEALTH_*` overrides remain available for tests. It reports IOMMU groups,
current drivers, and hook-log errors. The Windows disk check runs only when
`virsh domstate win10` confirms that the guest is `shut off`; while the VM is
running or paused, the disk check is explicitly skipped so `qemu-img` never
inspects a live image. A missing disk, unavailable `qemu-img`, or unresolved
registered disk path is an anomaly rather than a successful skip. If libvirt
is unavailable or the VM state cannot be determined, the report fails closed.
Run it at any time; a live VM's `vfio-pci` bindings are still reported as
healthy.

## Host file share and the Windows 11 template

The Win10 template exposes five separate VirtIOFS shares. Their
read/write policy is per share; do not treat the whole Win10 export as
read-only.

### Windows 10 VirtIOFS share permissions

| Guest tag | Host source | XML access |
|---|---|---|
| `host-share` | `/mnt/media/win-share` | Read/write |
| `home-localhost` | `/home/localhost` | Read/write |
| `etc-root` | `/etc` | Read-only |
| `etc-nixos` | `/etc/nixos` | Read/write |
| `nix-store` | `/nix/store` | Read-only |

“Read/write” means the XML does not set `<readonly/>`; effective writes
remain subject to host filesystem ownership and ACLs. The writable home and
NixOS configuration shares expose host data to the guest, so use them only
with a trusted Windows installation. Windows needs the virtio-fs driver from
the VirtIO driver ISO before these shares appear in the guest.

### Windows 11 VirtIOFS share permissions

The experimental Win11 template is intentionally different: it exposes only
one VirtIOFS share.

| Guest tag | Host source | XML access |
|---|---|---|
| `host-share` | `/mnt/media/win-share` | Read-only |

The XML declares `<readonly/>` for this share, so it is read-only in the
guest. The XML validator checks the tags, source paths, and access flags for
both templates.

`vm-xml/win11.xml` exists for the post-ESU Windows migration: the same
GPU-passthrough topology with the MS-keys Secure Boot OVMF firmware, SMM, and
swtpm TPM 2.0 (already enabled host-side). Nothing about the win10 gaming VM
changes; the win11 template is a separate domain with its own disk and
identity, not currently bootable through the shipped hook: the hook explicitly refuses
Win11 prepare/restore because its GPU/desktop handoff and recovery lifecycle
have not been implemented or tested. Do not define/start it as a passthrough VM
yet. Keep the supported Windows 10 guest on the virtio `vda` disk with the
VirtIO drivers.
