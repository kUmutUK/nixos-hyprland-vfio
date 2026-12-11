# NixOS · Hyprland · AMD GPU Passthrough (VFIO)

A flake-based NixOS gaming desktop that passes its single AMD Radeon GPU through to a Windows 10 virtual machine, while using Hyprland for the host desktop.

**Releases:** [GitHub Releases](https://github.com/kUmutUK/nixos-hyprland-vfio/releases/latest) always resolves to the latest published release; each release records its version, workflow run, exact source commit, and asset checksum. [CHANGELOG.md](CHANGELOG.md) documents notable changes per version.


## Contents

- [Purpose and safety](#purpose-and-safety)
- [Requirements](#requirements)
- [Installation](#installation)
- [Preparing and starting the VM](#preparing-and-starting-the-vm)
- [Keyboard shortcuts](#keyboard-shortcuts)
- [Serpantinum desktop shell](#serpantinum-desktop-shell)
- [Gaming stack](#gaming-stack)
- [MAKO Renderer for Proton games](#mako-renderer-for-proton-games)
- [OptiScaler for Proton games](#optiscaler-for-proton-games)
- [Important configuration decisions](#important-configuration-decisions)
- [Known limitations](#known-limitations)
- [Repository map](#repository-map-selected-entry-points-non-exhaustive)
- [Validation](#validation)
- [Releasing](#releasing)
- [Cachix binary cache](docs/CACHIX-BINARY-CACHE.md)
- [License](#license)

## Purpose and safety

The host is used for gaming and daily desktop work. When the VM starts, the QEMU hook stops the host graphical session and attaches the GPU functions to `vfio-pci`. When the VM stops, the hook attempts to return the GPU to the host drivers and restore the session. Libvirt saved-state restores use the separate `restore begin` XML-filter event; the hook now performs the same GPU handoff there and returns the original domain XML unchanged. A failed preparation step aborts the start/restore and attempts to roll back. The restore path has mocked regression coverage but still needs a saved-state test on the target machine.

This is a personal, hardware-specific configuration, not a universal NixOS installer. The included configuration sets `networking.hostName = "nixos"`; change it in `nixos/hosts/nixos/configuration.nix` if the target host should use a different name. Incorrect disk identifiers can destroy data; incorrect filesystem UUIDs can prevent boot; and a failed single-GPU reset can leave the host without graphics. **UUID warning:** the committed host storage UUIDs are intentional for this machine; do not regenerate or replace them casually. Filesystem UUIDs, LUKS UUIDs, PARTUUIDs, and the Windows VM's libvirt domain UUID have different roles. Read [UUID and machine-identity safeguards](docs/UUID-AND-MACHINE-IDENTITY.md) before changing any identifier. Back up important data and keep a physical recovery TTY available before testing. SSH password and keyboard-interactive login are disabled by default; add a trusted public key under `users.users.localhost.openssh.authorizedKeys.keys` before relying on SSH. Root login is disabled. TCP 22 is allowed by the host firewall, so also restrict source networks at the router or by adapting the host firewall. The QEMU hook terminates only the local `seat0` sessions so a headless SSH session should survive VM startup. Test remote access before relying on it; the hook will abort and roll back if a process still holds the GPU device nodes. The configured Home Manager account is intentionally `localhost` with home directory `/home/localhost`; changing `networking.hostName` does not rename this account, and account renaming is not supported by a hostname-only edit. Review the user definition, Home Manager settings, greetd wrapper, and installer paths before attempting any account migration. The LSFG-VK DLL default derives from `config.home.homeDirectory`, but a non-default Steam library still needs its own path adjustment.

The repository is MIT-licensed and is provided “as is,” without warranty. Use it at your own risk.

## Requirements

| Component | Target / notes |
|---|---|
| CPU | AMD Ryzen desktop CPU. Intel is not supported by this configuration: `kvm-amd` and `amd_pstate` are AMD-oriented. |
| Desktop environment | Hyprland 0.55 or newer; this configuration uses the native Lua API introduced in [Hyprland 0.55](https://hypr.land/news/update55/). Legacy hyprlang `.conf` files remained supported temporarily after 0.55, but [Hyprland 0.57 removed `.conf` configuration support](https://hypr.land/news/update57/); this repository therefore uses Lua. |
| GPU | AMD Radeon RX 6700 XT (Navi 22) is the documented target; its native LLVM target is `gfx1031`. The configured `rocmOverrideGfx = "10.3.0"` selects the `gfx1030` compatibility target, not the card's native identity. This is a compatibility workaround, not proof of official ROCm support; the RX 6700 XT is not listed in AMD's [current Linux ROCm support matrix](https://rocm.docs.amd.com/projects/install-on-linux/en/latest/reference/system-requirements.html). Do not copy this override to another GPU. |
| Firmware | UEFI. Enable IOMMU / AMD-Vi in firmware and verify it after boot with `dmesg` and `/sys/kernel/iommu_groups/`. |
| Storage | Reference layout: 1 GiB EFI, 16 GiB swap (random-key encrypted at boot), an 800 GiB LUKS2/Btrfs system volume, and an optional ext4 `/mnt/media` partition using the remaining space. The three system partitions total 817 GiB; a 931.5 GiB disk leaves about 114.5 GiB for media. Use a disk with at least 818 GiB of total capacity; when enabled, the media partition uses the remaining space. A 1 TB-class drive is recommended. |
| Host memory | 32 GiB is recommended with the template's default 16 GiB guest allocation; on smaller systems, reduce guest memory or limit concurrent host workloads. This is a recommendation, not a hard minimum. |
| Guest memory | The Windows template assigns 16 GiB (16,777,216 KiB) to the VM; reserve additional memory for NixOS, Hyprland, and host applications. |
| Guest CPU | The template assigns 6 vCPUs as six guest cores. Keep sufficient CPU capacity for the NixOS host; these vCPUs are not exclusive or pinned physical cores. |
| VM devices | The ICH9 emulated sound device uses the host PipeWire system socket and routes to the reference host's Realtek ALC897 Analog Stereo sink (`alsa_output.pci-0000_0d_00.4.analog-stereo`), currently the host's headphone output. The passed-through RX 6700 XT HDMI/DP audio function remains a separate Windows output for the monitor. Windows can select either endpoint; the XML does not automatically mirror one stream to both. This requires both `localhost` and the unprivileged `qemu-libvirtd` account to be members of the `pipewire` group. The template also includes an e1000e emulated network adapter (Windows 10 has an inbox driver; no VirtIO network driver is needed) and an iTCO watchdog with reset action. Review these defaults before defining a new VM; preserve an existing VM definition rather than replacing it with the template. |
| Filesystems | LUKS2 + Btrfs subvolumes + EFI. Disk swap sits outside the LUKS volume; the reference config encrypts it with a per-activation random key using `randomEncryption.enable = true`. Preserve that option in the generated hardware file for fresh installs. |
| Kernel | The primary/default kernel remains the persistent boot-tested CachyOS 7.3.7 `linux-cachyos-rt-bore-lto-scx-test` profile (`MAXSMP` disabled, `NR_CPUS=128`). It is selected through the upstream `release` flake input. The separate `eac-cachyos-signed` specialisation uses the official prebuilt CachyOS EAC kernel `7.3.7-2`, signed systemd-boot `262.2_1-1`, and public EAC CA `1-2`. The post-install hook keeps the daily SCX system as a local-DB-signed UKI, but creates the EAC path as a direct Type #1 systemd-boot entry: it copies the original CachyOS-signed kernel and matching NixOS initrd to `EFI/Linux/`, verifies the kernel against the CachyOS EAC CA, and writes `loader/entries/nixos-cachyos-eac.conf`. The EAC kernel is never wrapped in or re-signed as a local-DB UKI; the daily SCX UKI remains the persistent default. The hook preserves the CachyOS-signed systemd-boot at its existing standard/fallback paths and signs bootctl's optional retained previous-loader copy with the local DB key when needed. Secure Boot key enrollment remains manual; Secure Boot activation remains a separate host-side step. The earlier EAC UKI host test is superseded because its outer image carried the local Database Key signature. Fortnite launched successfully on the reference host on 2026-12-05 after selecting a generation-specific Type #1 EAC entry with both `iommu.passthrough=0` and `intel_iommu=on`. The stable `nixos-cachyos-eac.conf` entry from the current post-install hook still needs deployment and verification by a local NixOS rebuild. EAC selection is one-shot; after that boot, the daily SCX UKI remains the persistent default, so select EAC again before each restart that should launch Fortnite. Epic's public well-known-key list still does not identify the exact CachyOS EAC CA by name or fingerprint; see the EAC guide for the distinction between this host result and public key documentation. The daily RT-Bore-LTO variant is not published in the upstream CachyOS binary cache; the project uses a separate manual `cache-main-kernel.yml` publisher for its kernel outputs. The official prebuilt EAC artifacts are published independently by the EAC workflow. The two legacy kernel alternatives remain comments. See [CachyOS EAC signed kernel](docs/EAC-RT-BORE-LTO.md) and [Cachix binary cache](docs/CACHIX-BINARY-CACHE.md). |

The EAC route is exposed as the opt-in NixOS `specialisation."eac-cachyos-signed"`. Its direct Type #1 systemd-boot entry loads the original CachyOS-signed EAC kernel and the matching NixOS initrd; it is not an EAC UKI. The daily SCX UKI remains the persistent default. Legacy NixOS Type #1 generation entries remain available as recovery choices. The primary SCX entry and its EAC specialisation intentionally share the `nixos` systemd-boot sort key and generation version, so the newest SCX generation is followed directly by its matching EAC entry. Do not assign EAC a separate sort key: that would detach it from its parent generation and group EAC entries separately. The root-managed Nix daemon's `trusted-public-keys` authenticates Nix store paths only and is separate from the local Secure Boot DB key and the CachyOS EAC CA used to verify upstream binaries.

The active `boot.kernelParams` list does not set `amd_iommu=on` or `iommu=pt`. Enable IOMMU / AMD-Vi in firmware, then verify runtime support instead of assuming that the VFIO configuration alone enables it. The installer requires resolvable IOMMU groups for both the GPU and its audio function and aborts before deploying configuration files if either group is missing. If unrelated devices share a group, the installer requires explicit typed confirmation after showing group members; this confirmation does not make unsafe isolation safe. ACS override is not enabled by default.

**Reference-host multi-function GPU note (11 November 2026):** the smoke-test inventory recorded GPU function `0000:0b:00.0` in IOMMU group 18 and audio function `0000:0b:00.1` in group 19. VFIO uses an IOMMU group as its minimum isolation/ownership unit. The distinct group numbers alone do not prove an isolation defect, and they do not prove that intra-device function-to-function paths are impossible. Multi-function device behavior and PCIe/ACS topology can affect effective isolation; complete group membership and topology must be reviewed before drawing a security conclusion. Do not enable ACS override or force a grouping change merely to make the function numbers match. See the [Linux VFIO documentation](https://docs.kernel.org/driver-api/vfio.html).

## Installation

> **Recommended for everyone: use the manual installation steps first.** Review each file and command before applying it. `install.sh` is an optional, higher-risk migration helper for an already-installed NixOS system; it is not the default recommendation and is not for partitioning or fresh OS installation. It writes system configuration and VM XML, can make the host or VM unusable if the hardware/settings are wrong, and cannot guarantee that rollback will recover every state. See the explicit risk notice in the script and [`DISCLAIMER.md`](DISCLAIMER.md).

### Path A — Manual fresh installation (recommended for a new system)

Follow the 15-step [`INSTALLATION.md`](INSTALLATION.md) guide from the NixOS
Live ISO. It covers partitioning, LUKS2, Btrfs subvolumes, machine-generated
hardware configuration, UUID verification, password/SSH setup, and first boot.
Its optional SSH section also documents Android Termux, wake-lock, and
battery-optimization settings. The disk steps are **destructive**; do not copy them
without substituting and re-checking your own target disk.

The high-level flow is shown below. Perform the steps in [`INSTALLATION.md`](INSTALLATION.md) in order; do not skip the disk identity checks or typed confirmations.

**Optional Secure Boot on a fresh install:** the first `nixos-install` intentionally runs before local sbctl keys exist, so the first boot uses the normal NixOS generation entry with firmware Secure Boot disabled. After that first successful boot, follow the **Optional Secure Boot and EAC direct-kernel boot** section in `INSTALLATION.md`: back up the ESP and firmware variables, enter Setup Mode, enroll the local/Microsoft/CachyOS keys, rebuild once to install and sign the daily SCX UKI and create the EAC direct-kernel entry with its original CachyOS-signed kernel and matching initrd, test both boot paths, and only then enable Secure Boot. Firmware enrollment is manual; the NixOS hook handles file installation, EAC signature verification, daily UKI signing, and the daily default.

```bash
set -Eeuo pipefail
sudo nixos-generate-config --root /mnt

git clone https://github.com/kUmutUK/nixos-hyprland-vfio.git /tmp/repo
SOURCE_REVISION="$(git -C /tmp/repo rev-parse --verify HEAD)"
cp /mnt/etc/nixos/hardware-configuration.nix /tmp/repo/nixos/hosts/nixos/hardware-configuration.nix
TARGET_BACKUP="/mnt/etc/nixos-generated-backup-$(date +%Y%m%d-%H%M%S)"
if [ -e "$TARGET_BACKUP" ] || [ -L "$TARGET_BACKUP" ]; then
  echo "ERROR: Backup path already exists: $TARGET_BACKUP" >&2
  exit 1
fi
sudo mv /mnt/etc/nixos "$TARGET_BACKUP"
sudo mkdir -p /mnt/etc/nixos
# Copy the repository contents but leave Git metadata out of the system config tree.
tar --exclude='./.git' -C /tmp/repo -cf - . | sudo tar --no-same-owner -C /mnt/etc/nixos -xf -
# Pin post-reboot VM tooling to the checkout used for this installation.
printf '%s\n' "$SOURCE_REVISION" | sudo tee /mnt/etc/nixos/.source-revision >/dev/null
sudo chmod 0644 /mnt/etc/nixos/.source-revision

# Preserve the generated swap device path and add randomEncryption.enable = true
# inside its swapDevices entry, then save and exit the editor.
sudoedit /mnt/etc/nixos/nixos/hosts/nixos/hardware-configuration.nix
HASH=$(nix-shell -p whois --run 'mkpasswd --method yescrypt')
printf '%s\n' "$HASH" | sudo tee /mnt/etc/nixos/hashedPassword >/dev/null
sudo chown root:root /mnt/etc/nixos/hashedPassword
sudo chmod 600 /mnt/etc/nixos/hashedPassword
sudo test -s /mnt/etc/nixos/hashedPassword || { echo "hashedPassword is missing or empty" >&2; exit 1; }
[ "$(sudo stat -c '%U:%G:%a' /mnt/etc/nixos/hashedPassword)" = "root:root:600" ] || { echo "hashedPassword must be root:root mode 600" >&2; exit 1; }
cd /mnt/etc/nixos/nixos
sudo nixos-install --flake /mnt/etc/nixos/nixos#nixos \
  --option extra-experimental-features 'nix-command flakes' \
  2>&1 | tee /tmp/install.log
```

**Before installing:**

- Replace `nixos/hosts/nixos/hardware-configuration.nix` with the file generated for the target machine. The repository's original UUIDs and device paths are machine-specific; never use them blindly.
- Confirm `/mnt/etc/nixos/hashedPassword` exists and has permissions `0600`. Do not commit this file.
- The clean-install commands record the original Git commit in `/mnt/etc/nixos/.source-revision`. After reboot, VM preparation checks out and verifies that exact revision and stops if the checkout is dirty or different, preventing VM scripts/XML from drifting away from the installed configuration.
- Review the binary-cache trust prompt before accepting it. The flake configures this project's own `https://kumutuk-nixos-hyprland-vfio.cachix.org` alongside `https://nix-community.cachix.org`; it does not configure the upstream CachyOS Attic cache. The flake follows the upstream `release` branch for CachyOS and uses `overlays.pinned`; `nixos/flake.lock` records the resolved source revision. The manual `CachyOS EAC kernel binary cache (manual)` workflow verifies and publishes only the official, prebuilt CachyOS EAC artifacts from the pinned `cachyos-kernel` Flake input: `linux-cachyos-eac` (all declared outputs), `systemd-boot-cachyos-signed`, and the public `cachyos-eac-signing-key` certificate. It verifies both PE/COFF signatures against the packaged CachyOS EAC CA before publishing. It does not compile a custom kernel, re-sign the upstream binaries, or build the primary 7.3.7 kernel. The active EAC profile pins the official `7.3.7-2` kernel and headers independently of the unchanged CachyOS source lock; confirm the publisher and remote store paths before relying on Cachix substitution. The post-install hook installs the official signed loader at NixOS's standard systemd-boot path and the removable-media fallback path, reusing the existing firmware entry. If bootctl retained a prior loader at `EFI/systemd/systemd-boot-fallbackx64.efi`, the hook signs that recovery copy with the local sbctl DB key when available. It also signs normal NixOS kernel images with the local DB key and leaves the official EAC kernel signed by CachyOS unchanged. CA/local-key enrollment and Secure Boot activation remain manual; TPM validation is not completed. See [Cachix binary cache](docs/CACHIX-BINARY-CACHE.md).

  To update the running system after its first boot, first save the deployed lock, then update only this input and inspect the diff before rebuilding:

  ```bash
  sudo cp /etc/nixos/nixos/flake.lock /tmp/flake.lock.before-cachyos-update
  sudo nix flake update --flake /etc/nixos/nixos cachyos-kernel
  sudo diff -u /tmp/flake.lock.before-cachyos-update /etc/nixos/nixos/flake.lock || test "$?" -eq 1
  ```

  A `diff` exit status of 1 means changes were found; status 2 indicates an error. Review any cache-trust prompt before accepting settings. Do not run commands targeting `/etc/nixos/nixos` from a Live ISO; for an intentional candidate update before first installation, target `/mnt/etc/nixos/nixos` instead.
- For the first boot, review the `system.stateVersion` and `home.stateVersion` values rather than changing them just to match the installed release.
- Verify the target disk before running any partitioning command. [`INSTALLATION.md`](INSTALLATION.md) contains commands that erase a partition table and format filesystems.

### Path B — Manual migration of an existing NixOS installation (recommended)

This is the recommended path for an existing host. It intentionally makes you inspect changes instead of letting a script replace files in one pass.

1. **Do not continue while the Windows VM is running.** Save your work, shut down `win10` cleanly if it exists, and keep physical/recovery-console access available. Back up important personal data separately; the configuration backup below is not a full system backup.
2. Use a repository checkout outside `/etc/nixos`, for example `~/nixos-hyprland-vfio`, and keep the existing machine-specific `hardware-configuration.nix` and password hash.
3. Back up current NixOS settings, the deployed VM XML if present, and the Home Manager directories that this configuration may manage:

```bash
set -Eeuo pipefail
REPO="$HOME/nixos-hyprland-vfio"   # change this if your checkout is elsewhere
test -f "$REPO/nixos/hosts/nixos/configuration.nix"
BACKUP="$HOME/.nixos-manual-backup-$(date +%Y%m%d-%H%M%S)"
mkdir -m 700 -- "$BACKUP"
sudo cp -a -- /etc/nixos "$BACKUP/etc-nixos"
if sudo test -f /var/lib/libvirt/win10.xml; then
  sudo cp -a -- /var/lib/libvirt/win10.xml "$BACKUP/win10.xml"
fi
for path in /home/localhost/.config/hypr /home/localhost/.config/waybar \
            /home/localhost/.config/gtk-3.0 /home/localhost/.config/gtk-4.0; do
  if sudo test -e "$path"; then
    sudo cp -a -- "$path" "$BACKUP/$(basename "$path")"
  fi
done
printf 'Backup saved to %s\n' "$BACKUP"
```

4. **Review the diff before copying anything.** This command only displays differences; exit code 1 from `diff` means differences were found, not a command failure:

```bash
REPO="$HOME/nixos-hyprland-vfio"   # same checkout path as above
for file in hosts/nixos/configuration.nix hosts/nixos/home.nix hosts/nixos/host-settings.nix flake.nix flake.lock lsfg-vk-v2.nix mesa-radv-pfp.nix mako-renderer.nix helium.nix kernel-manager.nix kernel-manager.cpp fastfetch/config.jsonc fastfetch/fastfetch-red-v8.png easyanticheat-eos-module.nix easyanticheat-eos-package.nix; do
  target="/etc/nixos/nixos/$file"
  if [ -f "$target" ]; then
    diff -u "$target" "$REPO/nixos/$file" || test "$?" -eq 1
  else
    printf 'No existing target: %s\n' "$target"
  fi
done
# Record current compatibility baselines BEFORE replacing configuration files.
grep -nE 'system\.stateVersion|home\.stateVersion' \
  /etc/nixos/hosts/nixos/configuration.nix /etc/nixos/hosts/nixos/home.nix \
  /etc/nixos/nixos/hosts/nixos/configuration.nix /etc/nixos/nixos/hosts/nixos/home.nix \
  /home/localhost/.config/home-manager/home.nix 2>/dev/null || true
```

5. After reviewing that diff and the values above, copy all fifteen required Nix/flake, Fastfetch, and native application source files. This overwrites their corresponding target files, so do not run it before making and checking the backup:

```bash
set -Eeuo pipefail
REPO="$HOME/nixos-hyprland-vfio"   # same checkout path as above
SOURCE_REVISION="$(git -C "$REPO" rev-parse --verify 'HEAD^{commit}')"
if [[ ! "$SOURCE_REVISION" =~ ^[0-9a-f]{40}$ ]]; then
  echo "ERROR: Could not resolve a valid source commit from $REPO." >&2
  exit 1
fi
if [ -n "$(git -C "$REPO" status --porcelain --untracked-files=all)" ]; then
  echo "ERROR: $REPO has local or untracked changes. Use a clean checkout before migrating." >&2
  exit 1
fi
sudo install -d -m 0755 /etc/nixos/nixos/hosts/nixos
for file in hosts/nixos/configuration.nix hosts/nixos/home.nix hosts/nixos/host-settings.nix flake.nix flake.lock lsfg-vk-v2.nix mesa-radv-pfp.nix mako-renderer.nix helium.nix kernel-manager.nix kernel-manager.cpp fastfetch/config.jsonc fastfetch/fastfetch-red-v8.png easyanticheat-eos-module.nix easyanticheat-eos-package.nix; do
  sudo install -D -m 0644 "$REPO/nixos/$file" "/etc/nixos/nixos/$file"
done
sudo install -d -m 0755 /etc/nixos/nixos/hosts/nixos/hooks
sudo install -m 0755 "$REPO/nixos/hosts/nixos/hooks/qemu" /etc/nixos/nixos/hosts/nixos/hooks/qemu

# The installed flake is standalone (no .git parent tree), so stage the
# repository-root scripts inside the flake source for pure evaluation.
sudo install -d -m 0755 /etc/nixos/nixos/scripts
sudo cp -a "$REPO/scripts/." /etc/nixos/nixos/scripts/

printf '%s\n' "$SOURCE_REVISION" | sudo tee /etc/nixos/.source-revision >/dev/null
sudo chmod 0644 /etc/nixos/.source-revision
```

**Deployed directory map:** keep the Git checkout outside `/etc/nixos` (for
example, `~/nixos-hyprland-vfio`). The active flake is `/etc/nixos/nixos`;
its `scripts/` directory is a copy of the checkout's root-level `scripts/`
used by NixOS module evaluation. The VM templates are separate: use
`$REPO/vm-xml/` from the persistent checkout. An optional administrative copy
belongs at `/etc/nixos/vm-xml/`, beside the flake directory—not at
`/etc/nixos/nixos/vm-xml/`. The flake does not import VM XML templates.

6. **Preserve machine-specific settings.** If `/etc/nixos/nixos/hosts/nixos/hardware-configuration.nix` does not exist, first verify that `/etc/nixos/hardware-configuration.nix` was generated on this machine, then copy it (never use the repository template as a substitute):

```bash
if [ ! -f /etc/nixos/nixos/hosts/nixos/hardware-configuration.nix ]; then
  test -f /etc/nixos/hardware-configuration.nix || { echo "No machine-generated hardware-configuration.nix; stop and generate/review one first." >&2; exit 1; }
  sudo install -m 0644 /etc/nixos/hardware-configuration.nix /etc/nixos/nixos/hosts/nixos/hardware-configuration.nix
fi
```

**Preserve machine-specific settings.** Never copy `REPO/nixos/hosts/nixos/hardware-configuration.nix` just because the file exists in the repository. Use the file generated on this machine. If `/etc/nixos/nixos/hosts/nixos/hardware-configuration.nix` already exists, compare its UUIDs, mount points, and swap device with the generated `/etc/nixos/hardware-configuration.nix` and merge deliberately; do not blindly replace either. Edit `/etc/nixos/nixos/hosts/nixos/configuration.nix` and `/etc/nixos/nixos/hosts/nixos/home.nix` to preserve the previous `system.stateVersion` and `home.stateVersion` values, then review the `host-settings.nix` values listed in [`INSTALLATION.md`](INSTALLATION.md) (`gitName`, `gitEmail`, monitor output, monitor rule, and wallpaper path).

**Check the optional media mount separately.** The UUID for `/mnt/media` lives in `nixos/hosts/nixos/configuration.nix`, not in `hardware-configuration.nix`. Do not copy the reference machine's value when migrating to another disk layout:
- If the target has an ext4 media volume, identify that exact partition with `lsblk -f` and read its UUID with `sudo blkid -s UUID -o value /dev/<your-ext4-media-partition>`. Change only `fileSystems."/mnt/media".device` to `/dev/disk/by-uuid/<that-UUID>`.
- If the target has no media volume, remove or comment out the complete `fileSystems."/mnt/media"` block from `nixos/hosts/nixos/configuration.nix`.
Verify the resulting mount with `findmnt /mnt/media` before building or activating.

**Mandatory Home Snapper preflight — stop before build/switch if any check fails.**

The shipped configuration requires both a real Btrfs `@home` subvolume and an existing child `@home/.snapshots` subvolume. Their target hardware-configuration entries must use the same Btrfs UUID, the expected `subvol=` values, and `neededForBoot = true` for the snapshot mount. A separately mounted `/home/.snapshots` is optional, but the subvolume itself is not. Do not copy sample UUIDs.

For the supported Btrfs Assistant 2.3.x launch path and Flake-based CachyOS kernel management, see [Btrfs and kernel management](docs/BTRFS-AND-KERNEL-MANAGEMENT.md). The official EAC specialisation, signed daily UKI and direct CachyOS kernel boot flow, ASUS firmware enrollment, and remaining Epic-key acceptance caveat are documented in [EAC RT-Bore-LTO](docs/EAC-RT-BORE-LTO.md).

Use the repository checker below in its strict default mode. It validates the configured UUIDs, active `/home` mount, actual Btrfs subvolume names, and the optional exact `/home/.snapshots` mount. The installer calls the same checker with `--allow-missing-snapshots`: a truly absent child is allowed at the early preflight because the installer creates it later inside its rollback-protected transaction; an existing path that is not a Btrfs subvolume is still rejected. The checker uses `sudo` only for privileged `blkid`/Btrfs inspection.

```bash
set -Eeuo pipefail
REPO="$HOME/nixos-hyprland-vfio"   # change this if your checkout is elsewhere
TARGET_HW=/etc/nixos/nixos/hosts/nixos/hardware-configuration.nix
test -s "$TARGET_HW"
python3 "$REPO/scripts/check-home-snapper-layout.py" "$TARGET_HW"
```

If any test fails, stop. Do not run `nixos-rebuild build`, `dry-activate`, or `switch` until the Btrfs layout and target mount declaration have been corrected and this check passes. If the hardware file uses a different subvolume layout, adapt the mount declarations to the actual machine rather than copying the example literally.

7. Find the GPU display and HDMI/DP audio functions with `lspci -Dnn`. Edit `/etc/nixos/nixos/hosts/nixos/hooks/qemu` so `GPU_PCI` and `GPU_AUDIO` match the actual PCI addresses. Validate IOMMU groups and make sure no unrelated device shares an unsafe group before using passthrough.

8. For an existing VM, **do not replace its XML with the repository template**. Preserve its UUID, MAC, firmware/NVRAM and primary Windows disk path. When `win10` is already registered with libvirt, the `scripts/sync-vm-xml.py --domain win10` helper uses the persistent definition from `virsh dumpxml --inactive win10`; it fails closed if libvirt cannot be queried and backs up both the registered definition and any existing on-disk XML before synchronizing only the two GPU/audio PCI addresses. For a new VM, use the helper in [Preparing and starting the VM](#preparing-and-starting-the-vm) instead of copying the template directly; it generates a fresh UUID and MAC and leaves the source template unchanged. Review the disk/ISO paths and USB IDs before defining the XML. Before any manual production-XML definition, run `sudo python3 "$REPO/scripts/check-vm-iso-paths.py" /var/lib/libvirt/win10.xml`; define the XML with `sudo virsh define /var/lib/libvirt/win10.xml` only after the preflight passes and the guest is shut down. This checker validates file-backed CD-ROM sources only; separately verify the primary qcow2 disk, NVRAM/firmware paths, permissions, and available storage.

9. Check the password file, run these **minimum pre-switch regression checks**, and build before switching. This is not the complete CI-equivalent validation suite; see [Validation](#validation) for the full repository checks.

```bash
bash -n "$REPO/install.sh"
bash "$REPO/scripts/test-installer-invariants.sh"
bash "$REPO/scripts/test-installer-rollback.sh"
bash "$REPO/scripts/test-vfio-hook-driver-state.sh"
python3 "$REPO/scripts/test-lsfg-vk-v2.py"
python3 "$REPO/scripts/test-extract-embedded-scripts.py"
python3 "$REPO/scripts/test-vm-iso-paths.py"
python3 "$REPO/scripts/test-vm-xml.py"
python3 "$REPO/scripts/test-vm-xml-structure.py"
python3 "$REPO/scripts/test-vm-xml-paths.py"
python3 "$REPO/scripts/test-vm-xml-sync.py"
python3 "$REPO/scripts/test-vm-diagnostic.py"
sudo nixos-rebuild build --flake /etc/nixos/nixos#nixos
sudo nixos-rebuild dry-activate --flake /etc/nixos/nixos#nixos
```

Only after reviewing the build and dry-activation output should you run `sudo nixos-rebuild switch --flake /etc/nixos/nixos#nixos`. Keep the backup and a working recovery generation until you have verified boot, graphics login, SSH access, and the complete VM start/shutdown/display-recovery cycle.

### Path C — Experimental `install.sh` migration helper (advanced users only; not the default recommendation)

**EXPERIMENTAL — LIVE EVIDENCE REMAINS INCOMPLETE.** No end-to-end run of `install.sh` has been recorded for the current `main` source. The only target-host validation on record is maintainer attestations for the re-published v1.6.0 source (`d845ccfb5dec3daf705b59bc29f2e5f14e4ee767`, Releases #52/#54), whose supporting transcripts are not committed; they do not independently prove a live migration or rollback. CI's Bash syntax, ShellCheck, and mocked regression checks likewise do not prove that a live migration or rollback succeeds. Use the manual migration procedure unless you explicitly accept this unverified status and have an independent recovery path.

Use this only if you have reviewed the script and intentionally prefer its automated migration flow over the manual steps above. It is **not** a fresh-installer or disk-partitioning tool. It replaces source files under `/etc/nixos/nixos` (including `/etc/nixos/nixos/hosts/nixos/hooks/qemu`) and copies the repository-root `scripts/` directory to `/etc/nixos/nixos/scripts/`, where the standalone flake resolves its embedded scripts. The scripts directory is backed up and included in rollback. The helper synchronizes `/var/lib/libvirt/win10.xml` only when `win10` is registered with libvirt or a deployed VM XML already exists; if neither condition is met, it writes no VM XML. Fresh XML generation is deferred to the documented post-install VM-preparation flow, which uses the reviewed repository template and assigns a fresh UUID/MAC. The helper does **not** directly replace the currently active libvirt hook or automatically define the updated VM XML. The active hook is generated from `nixos/hosts/nixos/configuration.nix` and is refreshed only after a successful NixOS rebuild/activation. When `win10` is registered with libvirt, the helper prefers the persistent `virsh dumpxml --inactive win10` definition over a missing or stale `/var/lib/libvirt/win10.xml`; libvirt query/export failures stop the migration before writes. The registered XML and any existing on-disk XML are backed up before changing only the two PCI hostdev source addresses. If the existing XML is malformed, belongs to another domain, has an unsupported primary-disk layout, or does not contain exactly two synchronizable PCI hostdevs, the helper aborts so you can use the manual path. Incorrect PCI addresses, state versions, or mount settings can still make the host or VM unusable. Backup/rollback remains best-effort and does not replace a full backup or a tested recovery method. The script does not automatically rebuild/activate the host, define the VM XML, or reboot, and it retains prior installer backups without automatically deleting them. Do not run it as root; keep its repository checkout outside `/etc/nixos`. Before creating backups or changing files, the helper now stops unless `/etc/nixos/hashedPassword` is non-empty and owned by `root:root` with mode `0600`, and unless a machine-generated hardware configuration exists at `/etc/nixos/hardware-configuration.nix` or `/etc/nixos/nixos/hosts/nixos/hardware-configuration.nix`. It never uses the repository's reference-host hardware template for Home Snapper UUID validation. Generate the host file with `sudo nixos-generate-config --show-hardware-config` and save it at one of those paths when it is missing; create or repair the local-account password hash using the manual instructions before rerunning it.

```bash
# Review the whole script and the manual migration section first.
less install.sh
bash -n install.sh
./install.sh
```

The installer displays a risk notice and requires the exact acknowledgement phrase shown by the script. It takes a non-blocking per-user process lock before prompting, backing up, or deploying; another `install.sh` process for the same user exits rather than overlapping the transaction. This lock does not coordinate separately configured lock paths or different user accounts, so run the migration from one account at a time. The NixOS and live-ISO guards run before the acknowledgement prompt. After acknowledgement, the installer requires working `virsh`/libvirt access and verifies that a registered `win10` domain reports exactly `shut off`; inability to query the state or any other state aborts the migration. It repeats this check immediately before creating the first backup, narrowing the race window if another process starts the VM during interactive setup. It also requires `/home` to be backed by Btrfs because the shipped configuration enables Home Snapper; this is checked before backups or managed system changes. For a non-Btrfs `/home`, use the manual migration path and explicitly adapt the Home Snapper configuration and any `/home/.snapshots` mount before deploying. The installer also preflights IOMMU-group availability for the selected GPU functions; enable AMD-Vi/IOMMU in firmware and verify the groups before continuing. It does not add `amd_iommu=on` or `iommu=pt` kernel parameters. If you do not fully understand or accept the changes, cancel and use Path B.

Maintainers creating a source ZIP should use the repository packaging helper. It packages the committed `HEAD` (not uncommitted working-tree edits), verifies that every tracked file is present, rejects `.git` metadata, and checks the Unix executable bits of all tracked executable files before publishing the ZIP. Do not create a delivery ZIP by compressing the checkout folder in a file manager; that can include private/local Git metadata and lose the `install.sh` executable bit. CI runs the same helper and uploads its validated output as the `nixos-hyprland-vfio-source` workflow artifact.

```bash
scripts/package-source-zip.sh "$PWD/nixos-hyprland-vfio.zip"
```

### Activate and reboot

Before rebuilding, make sure `/etc/nixos/hashedPassword` exists and contains a
valid password hash. `localhost` uses this file via `hashedPasswordFile`; if it is
missing, the account can remain locked and Hyprland login will fail. This is the
local account's password hash and **does not enable SSH password authentication**:
SSH password and keyboard-interactive login remain disabled. Add a trusted public
key under `users.users.localhost.openssh.authorizedKeys.keys` before relying on
remote SSH access. Preserve an existing valid hash. Only create a new one if the
file is missing or empty:

```bash
if [ ! -s /etc/nixos/hashedPassword ]; then
  HASH=$(nix-shell -p whois --run 'mkpasswd --method yescrypt')
  printf '%s\n' "$HASH" | sudo tee /etc/nixos/hashedPassword >/dev/null
fi
sudo chown root:root /etc/nixos/hashedPassword
sudo chmod 600 /etc/nixos/hashedPassword
sudo test -s /etc/nixos/hashedPassword || { echo "hashedPassword is missing or empty" >&2; exit 1; }
password_meta=$(sudo stat -c '%U:%G:%a' /etc/nixos/hashedPassword) || { echo "Cannot inspect hashedPassword metadata" >&2; exit 1; }
[ "$password_meta" = "root:root:600" ] || { echo "hashedPassword must be owned by root:root with mode 600 (found: $password_meta)" >&2; exit 1; }
```

Then activate and reboot:

```bash
sudo nixos-rebuild dry-activate --flake /etc/nixos/nixos#nixos
sudo nixos-rebuild switch --flake /etc/nixos/nixos#nixos
sudo reboot
```

Reboot after changing kernel parameters, initrd modules, or VFIO binding configuration. A reboot alone does not prove that IOMMU is enabled; verify it with:

```bash
dmesg | grep -Ei 'AMD-Vi|IOMMU'
find /sys/kernel/iommu_groups/ -maxdepth 2 -type l
```

OpenSSH is enabled on TCP port 22 and the host firewall allows that port, but password and keyboard-interactive authentication are disabled by default. No public key is shipped: add your own key to `users.users.localhost.openssh.authorizedKeys.keys` before relying on SSH, then test login from a second device and a fresh session. `AllowUsers = [ "localhost" ]` restricts the login name, not the source IP or listening interface; restrict port 22 at the network edge or add a host-firewall allow-list before exposing it to untrusted networks. Root login is disabled, public-key authentication is enabled, and Fail2ban remains active as defence in depth. The QEMU hook terminates only local `seat0` sessions, not all sessions for the user, so a headless SSH session should remain connected during GPU handoff. Keep a physical recovery TTY available and test this on your host before relying on it. Connect from another trusted device with `ssh localhost@<host-ip>` (find the address with `ip -br address`).

## Preparing and starting the VM

The VM domain is named `win10`. In the checked-in `vm-xml/win10.xml`, the Windows system disk is `/var/lib/libvirt/images/win10new.qcow2`, exposed as VirtIO `vda` with boot priority 1. The optional NixOS test disk is `/var/lib/libvirt/images/nixos-test.qcow2`, exposed as VirtIO `vdb` with `startupPolicy="optional"` and boot priority 2; if it is absent, libvirt drops that optional disk rather than failing the Windows VM startup. The Windows installer and VirtIO driver CD-ROMs also use host-local paths under `/mnt/media`; verify or adapt all disk and ISO paths before defining the XML on another host. A third SATA CD-ROM target `sdd` (boot priority 5) starts as an empty tray for an optional NixOS installer ISO. The XML tests verify these roles and the empty tray; `scripts/check-vm-iso-paths.py` checks file-backed media paths and intentionally accepts the unused empty tray.

The documented fresh-VM bootstrap auto-creates the canonical Windows disk path `/var/lib/libvirt/images/win10new.qcow2` when creating a genuinely new VM. This matches the checked-in `vda` source path. The bootstrap deliberately refuses to create a disk at a different custom path such as `/mnt/media/win10new.qcow2`; review any locally edited XML and create/manage a non-default disk explicitly rather than assuming the helper will guess its size or ownership.

> **Automated VM test result — 16 November 2026:** The full Normal CI [#1599](https://github.com/kUmutUK/nixos-hyprland-vfio/actions/runs/43934512654) completed successfully on exact source commit `95930e6a41935f7c7fd64cf5bce2d3543f66891b`. Its VM XML/invariant and manual VM bootstrap retry steps passed, covering XML structure, USB IDs, GPU/audio PCI mapping and synchronization, custom XML paths, diagnostic/ISO checks, and bootstrap retry/cleanup behavior. This automated regression result is separate from the owner-reported live VM start/shutdown check above; it does not validate the NixOS `vdb` guest boot, guest networking, or saved-state restore.

> **Windows 10 lifecycle:** Standard support for Windows 10 Home and Pro ended on October 14, 2025 ([Microsoft lifecycle policy](https://learn.microsoft.com/en-us/lifecycle/products/windows-10-home-and-pro)). Eligible, enrolled consumer devices may receive ESU protection through October 12, 2027; commercial ESU has separate licensing and coverage dates ([Microsoft ESU FAQ](https://learn.microsoft.com/en-us/lifecycle/faq/extended-security-updates)). This template does not enroll the guest, verify the license/edition, or install updates. Confirm the actual guest's ESU or other supported-lifecycle status before using it online; the ISO filename alone proves none of these conditions.

> **USB passthrough preflight:** the checked-in Win10 XML currently contains two required USB hostdevs identified by host bus/device addresses, not by `<vendor>/<product>` elements. On the reference host, `bus=1 device=2` maps to the Razer mouse (`1532:0098`) and `bus=1 device=3` maps to the Apple keyboard (`05ac:024f`). These numbers are per-host locators and can change after unplugging/replugging or reboot-time USB enumeration. Verify the mapping on the target host before defining or starting the VM:
>
> ```bash
> lsusb -d 1532:0098
> lsusb -d 05ac:024f
> lsusb -nn
> ```
>
> Read the `Bus` and `Device` columns on the matching `lsusb` lines and compare them with the `bus` and `device` attributes under each `<source><address .../></source>` in `vm-xml/win10.xml`. If they differ, update the source template before generating a new deployed XML, or update the deployed XML if the domain already exists. Do not copy the reference-host values to another computer without checking them. The guest-side `<address type='usb' .../>` assigns a guest port; it is not the host locator.
>
> The current Win10 template has exactly two required USB hostdev entries and no optional USB hostdevs. Additional removable devices are allowed only when their `<source>` sets `startupPolicy='optional'`; libvirt may then skip them when absent. Vendor/product-based optional entries must use numeric, unique IDs; host-address-based entries must use unique numeric bus/device pairs. Windows 11's experimental template instead keeps the two required VID/PID entries and two optional VID/PID entries (`12d1:107d` and `18d1:d00d`); it remains unbooted.
>
> **Emulated input devices:** The XML also declares an emulated PS/2 keyboard and mouse. These are separate from the USB `<hostdev>` entries. Removing USB passthrough entries leaves the PS/2 device definitions in the XML; that alone does not prove that host keyboard/mouse events are routed to the guest at runtime.
>
> **NixOS QEMU runtime path:** The template pins QEMU to `/run/libvirt/nix-emulators/qemu-system-x86_64` and its OVMF firmware files under `/run/libvirt/nix-ovmf/`. NixOS's [libvirtd module](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/virtualisation/libvirtd.nix) creates stable runtime symlinks for QEMU executables in `nix-emulators`. Before defining or starting the VM, verify `test -x /run/libvirt/nix-emulators/qemu-system-x86_64` on the installed host. Adapt the XML paths if the expected runtime files are absent or the host uses a different QEMU/libvirt setup.

After the first system activation and reboot, prepare the VM disk and define the domain. The `/tmp/repo` checkout used in Path A exists only in the Live ISO and is not available after reboot. The block below creates a persistent checkout at `~/nixos-hyprland-vfio` if one does not already exist; change `REPO` if your checkout lives elsewhere. Run it after reviewing the XML disk/ISO paths and USB passthrough IDs. Enter the exact `GPU_PCI` and `GPU_AUDIO` values from the deployed hook at `/etc/nixos/nixos/hosts/nixos/hooks/qemu`:

```bash
set -euo pipefail
REPO="$HOME/nixos-hyprland-vfio"  # change this if your persistent checkout is elsewhere
SOURCE_REVISION_FILE=/etc/nixos/.source-revision
if [[ ! -f "$SOURCE_REVISION_FILE" || ! -s "$SOURCE_REVISION_FILE" ]]; then
  echo "ERROR: Required source revision record is missing or empty: $SOURCE_REVISION_FILE." >&2
  echo "Use the documented migration path to record the actual source commit; do not infer it from current main." >&2
  exit 1
fi
SOURCE_REVISION="$(tr -d '[:space:]' < "$SOURCE_REVISION_FILE")"
if [[ ! "$SOURCE_REVISION" =~ ^[0-9a-f]{40}$ ]]; then
  echo "ERROR: Invalid source revision in $SOURCE_REVISION_FILE; inspect it before continuing." >&2
  exit 1
fi
if ! git -C "$REPO" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  if [ -e "$REPO" ] || [ -L "$REPO" ]; then
    echo "ERROR: $REPO exists but is not a Git checkout; inspect it before continuing." >&2
    exit 1
  fi
  git clone https://github.com/kUmutUK/nixos-hyprland-vfio.git "$REPO"
  git -C "$REPO" checkout --detach "$SOURCE_REVISION"
fi
bash "$REPO/scripts/verify-source-revision.sh" "$SOURCE_REVISION_FILE" "$REPO"
cd "$REPO"
VM_XML=/var/lib/libvirt/win10.xml
test -f "$REPO/scripts/sync-vm-xml.py"
sudo mkdir -p /var/lib/libvirt/images /var/lib/libvirt/qemu

# Query libvirt itself before treating this as a new VM. With set -e, a failed
# query aborts instead of mistaking an unavailable daemon for an absent domain.
REGISTERED_DOMAINS="$(sudo virsh list --all --name)"
if printf '%s\n' "$REGISTERED_DOMAINS" | grep -Fxq win10; then
  EXISTING_VM_XML=1
elif sudo test -e "$VM_XML" || sudo test -L "$VM_XML"; then
  EXISTING_VM_XML=1
else
  EXISTING_VM_XML=0
fi

STAGING_XML_DIR=
STAGING_DISK_DIR=
STAGED_DISK_PATH=
PUBLISHED_DISK_PATH=
PUBLISHED_DISK_ID=
PUBLISHED_XML_ID=
PUBLISHED_PAIR=0
cleanup_vm_bootstrap() {
  # Two final paths cannot be published as one atomic filesystem operation. If XML
  # publication loses a race, remove only this run's disk inode and preserve the
  # other process's XML/disk. Compare inode identities before rollback.
  if [ "$PUBLISHED_PAIR" -eq 0 ] && [ -n "$PUBLISHED_DISK_PATH" ] && [ -n "$PUBLISHED_DISK_ID" ] && [ -n "$PUBLISHED_XML_ID" ]; then
    CURRENT_XML_ID="$(sudo stat -c '%d:%i' -- "$VM_XML" 2>/dev/null || true)"
    if [ "$CURRENT_XML_ID" != "$PUBLISHED_XML_ID" ]; then
      CURRENT_DISK_ID="$(sudo stat -c '%d:%i' -- "$PUBLISHED_DISK_PATH" 2>/dev/null || true)"
      if [ "$CURRENT_DISK_ID" = "$PUBLISHED_DISK_ID" ]; then
        sudo rm -- "$PUBLISHED_DISK_PATH" || true
      fi
    fi
  fi
  if [ -n "$STAGING_XML_DIR" ]; then sudo rm -rf -- "$STAGING_XML_DIR" || true; fi
  if [ -n "$STAGING_DISK_DIR" ]; then sudo rm -rf -- "$STAGING_DISK_DIR" || true; fi
}
trap cleanup_vm_bootstrap EXIT

# Existing VMs use their deployed XML directly. New VMs use disposable staging
# locations so a failed ISO/disk preflight cannot leave a false "existing VM".
BOOTSTRAP_XML="$VM_XML"
if [ "$EXISTING_VM_XML" -eq 0 ]; then
  STAGING_XML_DIR="$(sudo mktemp -d /var/lib/libvirt/.win10-bootstrap.XXXXXX)"
  STAGING_DISK_DIR="$(sudo mktemp -d /var/lib/libvirt/images/.win10-bootstrap.XXXXXX)"
  BOOTSTRAP_XML="$STAGING_XML_DIR/win10.xml"
  STAGED_DISK_PATH="$STAGING_DISK_DIR/win10new.qcow2"
fi

read -rp "GPU display PCI address from /etc/nixos/nixos/hosts/nixos/hooks/qemu: " GPU_PCI
read -rp "GPU audio PCI address from /etc/nixos/nixos/hosts/nixos/hooks/qemu: " GPU_AUDIO
sudo python3 "$REPO/scripts/sync-vm-xml.py" \
  "$GPU_PCI" "$GPU_AUDIO" \
  "$REPO/vm-xml/win10.xml" "$BOOTSTRAP_XML" --domain win10

# Fail before creating a VM disk if any file-backed CD-ROM source is missing.
sudo python3 "$REPO/scripts/check-vm-iso-paths.py" "$BOOTSTRAP_XML"

# Read the primary disk path from the synchronized XML; do not assume a filename.
DISK_PATH="$(sudo python3 - "$BOOTSTRAP_XML" <<'PY'
import sys
import xml.etree.ElementTree as ET

root = ET.parse(sys.argv[1]).getroot()
windows_disks = [
    disk for disk in root.findall("./devices/disk[@device='disk']")
    if disk.find("target") is not None and disk.find("target").get("dev") == "vda"
]
if len(windows_disks) != 1:
    raise SystemExit("Expected exactly one Windows primary disk at VirtIO target vda; inspect the VM XML manually.")
target = windows_disks[0].find("target")
if target is None or target.get("bus") != "virtio":
    raise SystemExit("The Windows primary disk must use VirtIO target vda; inspect the VM XML manually.")
source = windows_disks[0].find("source")
path = source.get("file") if source is not None else None
if not path or not path.startswith("/"):
    raise SystemExit("The Windows primary disk has no absolute file path; inspect the VM XML manually.")
print(path)
PY
)"
echo "Primary disk path in $BOOTSTRAP_XML: $DISK_PATH"

if [ "$EXISTING_VM_XML" -eq 1 ]; then
  # Never replace or change permissions on a disk belonging to an existing VM.
  if ! sudo test -f "$DISK_PATH"; then
    echo "ERROR: Existing VM disk is missing: $DISK_PATH" >&2
    echo "Restore/find the original disk or repair the XML manually; no replacement was created." >&2
    exit 1
  fi
  echo "Preserving existing VM disk and its permissions: $DISK_PATH"
  echo "Verify that the configured libvirt/QEMU service can read and write this file before starting the VM."
else
  # Only auto-create the reviewed default disk for a genuinely new deployment.
  # The checked-in template's vda path is the canonical default:
  # /var/lib/libvirt/images/win10new.qcow2. For a genuinely new VM the
  # bootstrap creates this path after validating the reviewed XML. For an
  # existing VM it requires the original disk file and never replaces it.
  # If you deliberately change vda to a non-default path, create and own that
  # disk yourself, then verify DISK_PATH before running the bootstrap. The
  # helper refuses to guess the size or ownership of custom disk paths.
  if [ "$DISK_PATH" != "/var/lib/libvirt/images/win10new.qcow2" ]; then
    echo "ERROR: New XML references a non-default disk path: $DISK_PATH" >&2
    echo "Create/configure that disk manually first (see the note above this gate), or edit the template's disk path; refusing to guess." >&2
    exit 1
  fi
  if sudo test -e "$DISK_PATH" || sudo test -L "$DISK_PATH"; then
    echo "ERROR: A disk file already exists but no deployed VM XML was present: $DISK_PATH" >&2
    echo "Verify the file's identity and configure it manually; refusing to adopt it implicitly." >&2
    exit 1
  fi
  # Keep partial image creation and metadata failures inside the disposable staging directory.
  sudo qemu-img create -f qcow2 "$STAGED_DISK_PATH" 120G
  sudo chown qemu-libvirtd:qemu-libvirtd "$STAGED_DISK_PATH"
  sudo chmod 0660 "$STAGED_DISK_PATH"

  # Publish without replacing paths created concurrently by another process.
  if sudo test -e "$VM_XML" || sudo test -L "$VM_XML"; then
    echo "ERROR: $VM_XML appeared during new-VM preparation; refusing to overwrite it." >&2
    exit 1
  fi
  PUBLISHED_XML_ID="$(sudo stat -c '%d:%i' -- "$BOOTSTRAP_XML")"
  PUBLISHED_DISK_ID="$(sudo stat -c '%d:%i' -- "$STAGED_DISK_PATH")"
  PUBLISHED_DISK_PATH="$DISK_PATH"
  sudo mv --no-clobber --no-target-directory -- "$STAGED_DISK_PATH" "$DISK_PATH"
  if sudo test -e "$STAGED_DISK_PATH"; then
    echo "ERROR: The VM disk destination changed during preparation; refusing to continue." >&2
    exit 1
  fi
  sudo mv --no-clobber --no-target-directory -- "$BOOTSTRAP_XML" "$VM_XML"
  if sudo test -e "$BOOTSTRAP_XML"; then
    echo "ERROR: The VM XML destination changed during preparation; refusing to overwrite it." >&2
    exit 1
  fi
  PUBLISHED_PAIR=1
fi

# Define only the validated XML at its final path.
sudo virsh define "$VM_XML"
```

When called with --domain win10, the helper checks libvirt itself and prefers the persistent `virsh dumpxml --inactive win10` definition over a missing or stale on-disk XML; if libvirt cannot be queried or the registered domain cannot be exported, it stops without writing. The registered persistent definition and any existing on-disk XML are backed up before the destination changes. If win10 is not registered, an existing deployed XML remains the source of truth; only a genuinely new, unregistered VM starts from the template and receives a fresh UUID/MAC. The helper preserves existing VM settings and changes only the two GPU/audio PCI addresses. It refuses to replace a symlink, malformed XML, a different VM domain, or an unsupported disk/PCI layout. It never edits `vm-xml/win10.xml`. The disk setup above reads the actual primary disk path from the synchronized XML: existing VM disks are preserved and are never auto-created, re-owned, or re-permissioned; a missing disk for an existing VM stops for manual recovery. Automatic creation is limited to the reviewed 120G default path for a new VM. Verify the Windows and VirtIO ISO paths in the deployed XML exist before starting the guest. The XML's PCI addresses must match `GPU_PCI` and `GPU_AUDIO` in `/etc/nixos/nixos/hosts/nixos/hooks/qemu`; when a registered `win10` domain or an already-deployed VM XML exists, `install.sh` performs this synchronization on a successful run. For a new, unregistered VM, `install.sh` defers fresh XML generation to the documented VM-preparation flow. The manual flow keeps the XML and disk in temporary staging directories until ISO checks and disk creation/ownership/permissions succeed. A missing ISO or staged disk-creation failure therefore leaves no deployed XML or final-path partial disk, and the user can retry safely; concurrent destination conflicts fail closed rather than overwriting files.

### Install NixOS on a separate guest disk

The same libvirt domain can boot either the existing Windows installation or a NixOS guest installation; the two systems do not run simultaneously. Both use the VM's existing RX 6700 XT passthrough and UEFI NVRAM. The Windows disk (`vda`), domain UUID, MAC address, firmware paths, NVRAM file, USB passthrough, and GPU/audio PCI mappings remain unchanged. The new NixOS disk (`vdb`) is independent.

Create the NixOS qcow2 image only if it does not already exist. Run this while the VM is shut off; an existing image is inspected, never overwritten:

```bash
set -euo pipefail
VM_STATE="$(sudo virsh domstate win10)"
if [[ "$VM_STATE" != "shut off" ]]; then
  echo "ERROR: win10 must be shut off before changing its disk/media." >&2
  exit 1
fi

NIXOS_DISK=/var/lib/libvirt/images/nixos-test.qcow2
if sudo test -e "$NIXOS_DISK"; then
  echo "Preserving existing NixOS disk:"
  sudo qemu-img info "$NIXOS_DISK"
else
  sudo qemu-img create -f qcow2 "$NIXOS_DISK" 120G
  sudo chown qemu-libvirtd:qemu-libvirtd "$NIXOS_DISK"
  sudo chmod 0660 "$NIXOS_DISK"
fi
```

Download the official NixOS x86_64 graphical installer ISO from [nixos.org/download](https://nixos.org/download/) and place it under `/var/lib/libvirt/images/`. Attach it to the empty `sdd` tray (replace the example path with the exact downloaded filename):

```bash
NIXOS_ISO=/var/lib/libvirt/images/nixos-installer-x86_64-linux.iso
sudo test -f "$NIXOS_ISO"
sudo virsh change-media win10 sdd "$NIXOS_ISO" --insert --config

# Validate libvirt's updated persistent definition, not the older source XML copy.
CHECK_XML="$(mktemp)"
trap 'rm -f "$CHECK_XML"' EXIT
sudo virsh dumpxml --inactive win10 > "$CHECK_XML"
sudo python3 "$REPO/scripts/check-vm-iso-paths.py" "$CHECK_XML"
```

Start the VM from outside the graphical login session, as described above. At the OVMF screen press **Esc**, open **Boot Manager**, and select the NixOS DVD entry. During installation, inspect the disk list with `lsblk -o NAME,SIZE,TYPE,MODEL`: install NixOS only onto `/dev/vdb`. **Do not partition, format, or install onto `/dev/vda`; that is the existing Windows disk.** The VirtIO block driver is included in the NixOS Linux kernel, so the installer should expose the second disk as `/dev/vdb`.

After installation, shut down the guest and eject the installer from the host:

```bash
sudo virsh change-media win10 sdd --eject --config
```

On the next start, use OVMF **Boot Manager** to choose the NixOS boot entry or Windows Boot Manager. The two OS installations share the domain's existing UEFI NVRAM file, so firmware boot-order entries may change during installation; do not delete or recreate `/var/lib/libvirt/qemu/nvram/win10_VARS.fd`. Windows remains on its original disk even if you change which UEFI entry boots by default.

The guest must use its own installer-generated `hardware-configuration.nix` and guest-specific NixOS configuration. **Do not copy this repository's physical-host `nixos/hosts/nixos/hardware-configuration.nix`, storage UUIDs, or VFIO host hook into the guest**: those describe the real machine, not the virtual disks. The VM's passed-through GPU is available to whichever guest OS is currently running.

The current default XML contains two required USB passthrough entries, using host source addresses `bus=1 device=2` and `bus=1 device=3` on the reference host. The two entries map to the Razer mouse (`1532:0098`) and Apple keyboard (`05ac:024f`) on that host, but the installer does not discover or replace host bus/device addresses. Confirm with `lsusb -d 1532:0098`, `lsusb -d 05ac:024f`, and `lsusb -nn` before starting; if enumeration differs, update the source `<address bus='...' device='...'/>` in the deployed `/var/lib/libvirt/win10.xml` to match the intended devices. The checked-in Win10 template currently contains no optional USB slots. The separate Win11 template uses VID/PID addressing for its two required devices and contains optional `12d1:107d` and `18d1:d00d` slots. Any additional device must set `startupPolicy='optional'`. While the Razer mouse is attached to the host, its event nodes are also intercepted by the host `mouse-hardware-fix` udev filter (see `nixos/hosts/nixos/configuration.nix`); USB passthrough detaches it from host drivers for the VM session, and the filter re-arms automatically from the udev add event when the device returns. The XML intentionally has no emulated graphics console, so verify that the guest has a usable display and input path before handing it the only GPU.

Start the VM outside the graphical login session because the hook may terminate that session:

```bash
sudo systemd-run --unit=vmstart --collect /run/current-system/sw/bin/virsh start win10
```

Check the unit and hook logs from a physical recovery TTY or SSH. The hook ends only local `seat0` sessions, so SSH sessions should remain available; however, any process still holding the GPU causes the handoff to abort rather than being forcibly terminated:

```bash
sudo journalctl -u vmstart.service -b --no-pager
sudo cat /var/log/libvirt/vfio.log
sudo journalctl -u libvirtd -f
```

### NixOS-only first-start smoke test when the Windows disk is unavailable

This is a **temporary, reference-host-only smoke-test path**, not a replacement for the normal dual-guest procedure above. It is useful only when the original Windows guest disk is unavailable and no win10 domain is registered. On the 11 November 2026 test host, virsh list --all showed no win10 domain, /var/lib/libvirt/images did not exist, and searches of the host's common storage paths and sampled root Snapper snapshots did not find a Windows qcow2 image or existing NVRAM file. Windows and VirtIO installer ISOs were found on the Ventoy USB, but not at the XML's normal libvirt image paths. The NixOS Minimal 26.05 ISO was copied from Ventoy to the P4 media filesystem.

**Keep the libvirt domain name win10.** The deployed QEMU hook filters on TARGET_VM="win10"; a differently named nixos-test domain would bypass the existing GPU handoff. Do not change the hook merely to give this temporary domain a different name unless that is an intentional, separately tested host change.

**Do not use this path over an existing Windows VM.** virsh define of the temporary XML replaces the persistent definition with the same domain name. First confirm that sudo virsh list --all --name contains no win10 entry and that no recoverable Windows disk/definition exists. If a Windows VM or disk exists, use the standard dual-guest path and preserve its UUID, MAC, NVRAM, Windows vda disk, and other settings. Never overwrite vm-xml/win10.xml or /etc/nixos/vm-xml/win10.xml with the temporary XML.

The recorded test used the existing ext4 host partition /dev/nvme0n1p4, mounted at /mnt/media, as **file storage**. It was not passed through to the guest and was not reformatted. The files were:

- /mnt/media/nixos-test.qcow2: sparse qcow2 with 90 GiB virtual capacity (initially about 196 KiB allocated).
- /mnt/media/nixos-minimal-26.05.iso: copied NixOS Minimal 26.05 installer image (1,746,124,800 bytes; SHA-256 12a6094161082c6e203489ec61a421534c891922c9201769c7ee80b8bc283501).

The guest sees the qcow2 file as **/dev/vdb**. The physical host partition /dev/nvme0n1p4 is only the filesystem containing that file; do not partition or format the host P4 device from inside the VM. Ensure both files are owned/readable by qemu-libvirtd, and that the QEMU account can write the qcow2 image.

The test definition was generated as a separate derived XML under /mnt/media. The VM XML sync helper was used to create a fresh UUID/MAC and refresh the GPU/audio PCI source addresses; the derived NixOS-only XML then removed the missing Windows vda disk and the Windows/VirtIO sdb/sdc CD-ROMs, pointed vdb to /mnt/media/nixos-test.qcow2, inserted the NixOS ISO into SATA tray sdd as boot order 1, and used a separate NVRAM path at /var/lib/libvirt/qemu/nvram/nixos-test_VARS.fd. The original Windows source template remained unchanged. The final host-local test file was /mnt/media/win10-nixos-install-usb.xml; the intermediate win10-nixos-base.xml and final derived XML are not repository templates and must not be committed or used as a replacement for the normal production XML.

**USB host-device addresses are per-host and can change.** On the reference host, the checked-in Win10 template's source addresses `bus=1 device=2` and `bus=1 device=3` map to the Razer mouse (`1532:0098`) and Apple keyboard (`05ac:024f`). The temporary NixOS-only definition used those same current host addresses after the devices were inspected with `lsusb` and `virsh nodedev-dumpxml`; QEMU conversion then succeeded. Re-check the device IDs and host bus/device addresses on every host and after USB re-enumeration; do not copy these numeric addresses as universal values. The Ventoy USB was used as the ISO source and was not passed through to the guest.

The libvirt default NAT network was started for the test. Its bridge showed NO-CARRIER before a guest interface attached; guest internet connectivity was not yet verified. The XML was checked with the repository ISO-path checker, converted using the commands below, and registered with virsh define --validate. Both operations succeeded.

~~~fish
sudo virsh domxml-to-native qemu-argv /mnt/media/win10-nixos-install-usb.xml
sudo virsh define --validate /mnt/media/win10-nixos-install-usb.xml
~~~

The VM was then started from an SSH session with:

~~~fish
sudo systemd-run --unit=nixos-vmstart --collect \
  /run/current-system/sw/bin/virsh start win10
~~~

The owner reported that this first VM start ran successfully without issue. Before a single-GPU start, establish a working public-key SSH session from a second trusted device and keep it open; the hook terminates local seat0 graphical sessions. Keep physical recovery access available as well.

**What this test proves:** the derived NixOS-only XML passed the libvirt/QEMU conversion and define --validate checks, and its first target-host VM start was owner-reported successful with the configured win10 VFIO hook path.

**What remains unverified:** installing NixOS onto the guest's /dev/vdb, booting the installed guest from vdb after ejecting the installer, guest network access, full VM shutdown and GPU/display handback to Hyprland, and booting the normal Windows guest from its real vda disk. The standard dual-guest vm-xml/win10.xml remains outside the release allowlist. Complete validation still requires the actual Windows and installed-NixOS guest paths to be tested. A first start of this derived NixOS-only XML does not close that release gate.

### Temporary VNC diagnostics for the first boot

The helper generates a separate diagnostic XML with loopback-only VNC and a VirtIO video device. It does not overwrite the production XML, qcow2 disk, or NixOS configuration:

```bash
sudo python3 scripts/prepare-vm-diagnostic.py \
  --input /var/lib/libvirt/win10.xml \
  --output /var/lib/libvirt/win10-diagnostic.xml
sudo virsh define /var/lib/libvirt/win10-diagnostic.xml
sudo systemd-run --unit=vmstart --collect /run/current-system/sw/bin/virsh start win10
```

**Important:** the diagnostic XML retains the domain name `win10`, so `virsh define` temporarily replaces the existing domain definition rather than creating a second VM. Once testing is complete, shut down the VM and restore the production definition:

```bash
sudo virsh define /var/lib/libvirt/win10.xml
```

VNC listens only on `127.0.0.1`. Use an SSH tunnel for remote viewing; do not expose VNC on all interfaces.

### Windows 11 template and Windows VirtIOFS shares

`vm-xml/win11.xml` is an experimental, unbooted Windows 11 template for
post-ESU migration. It describes the planned GPU/USB topology, TPM 2.0
`tpm-crb` emulator, ICH9→PipeWire audio and MS-keys Secure Boot firmware
(`edk2-x86_64-secure-code.fd`), with Secure Boot/enrolled keys, SMM, a separate
UUID/MAC and NVRAM image, plus its own disk and installer ISO. The XML validator
checks these static properties; it does not validate a booted guest or VFIO
handoff. The current QEMU hook supports only `win10` and refuses `win11`
prepare/restore. Do not define or start this as a GPU-passthrough VM until
per-guest VFIO state, host desktop/GPU handoff, rollback and a real Windows 11
boot are implemented and tested. It remains outside the release allowlist and
under the changed-XML attestation gate.

The active Windows 10 template has five VirtIOFS shares. Windows 11 retains
only the read-only `host-share` entry:

| Guest tag | Host source | Access from Windows 10 |
|---|---|---|
| `host-share` | `/mnt/media/win-share` | Read-write |
| `home-localhost` | `/home/localhost` | Read-write |
| `etc-root` | `/etc` | Read-only |
| `etc-nixos` | `/etc/nixos` | Read-write |
| `nix-store` | `/nix/store` | Read-only |

The host-share directory is created at boot by a tmpfiles rule when missing.
On Windows, install the virtio-fs driver from the VirtIO driver ISO and mount
each tag from the guest. Drive-letter assignment is guest-side configuration;
the host XML defines the tags and access modes.

**Trust boundary:** `home-localhost` grants read-write access to the host user's
home directory, and `etc-nixos` grants read-write access to the host NixOS checkout.
Use these writable shares only with a trusted Windows guest; a compromised
guest can change files in those host directories. The `/etc` and `/nix/store`
shares are explicitly read-only.

NixOS supplies the Rust `virtiofsd` through
`virtualisation.libvirtd.qemu.vhostUserPackages = [ pkgs.virtiofsd ];`.
The validator enforces the exact per-guest tag/source/read-only map rather than
assuming every share is read-only. The current VM XML change remains subject
to the repository's changed-XML attestation and real guest validation.

## Keyboard shortcuts

`SUPER` is the physical Super key (the `$mainMod` modifier).

| Shortcut | Action |
|---|---|
| `SUPER` + `Return` / `C` | Kitty terminal |
| `SUPER` + `A` | Serpantinum application launcher (was Rofi) |
| `SUPER` + `S` / `SHIFT+S` / `CTRL+S` | Pypr scratchpads: terminal / music / file manager |
| `SUPER` + `Q` | Close active window |
| `SUPER` + `F` | Toggle fullscreen |
| `SUPER` + `V` | Toggle floating window |
| `SUPER` + `B` | Serpantinum clipboard history overlay (was Rofi cliphist picker) |
| `SUPER` + `M` / `N` / `W` | Serpantinum overlays: music / network / wallpaper picker |
| `SUPER` + `O` / `I` / `U` / `T` | Serpantinum overlays: calendar / system panel / volume slider / settings overlay |
| `SUPER` + `SHIFT+B` | Toggle Serpantinum bar autohide |
| `SUPER` + `Escape` | Lock screen with Hyprlock |
| `SUPER` + `SHIFT+E` | Exit session |
| `SUPER` + `SHIFT+C` | Hyprpicker color picker |
| `SUPER` + `G` | Toggle window group |
| `ALT` + `Tab` | Cycle focus to the next open window on the focused workspace (application switch) |
| `ALT` + `SHIFT+Tab` | Cycle focus to the previous open window on the focused workspace |
| `SUPER` + `` ` `` | Previous workspace |
| `SUPER` + arrow keys / `H J K L` | Move focus between windows |
| `SUPER` + `SHIFT` + arrows / `H J K L` | Move a window |
| `SUPER` + `CTRL` + arrows / `H J K L` | Resize a window |
| `SUPER` + mouse wheel | Cycle workspaces |
| `SUPER` + left-drag | Move a window |
| `SUPER` + right-drag | Resize a window |
| `SUPER` + `1`…`9`, `0` | Switch to workspaces 1–10 (routed through `serpantinum msg workspace`) |
| `SUPER` + `SHIFT` + `1`…`0` | Move the active window to a workspace (silent, focus stays) |
| `SUPER` + `P` | Select a region and copy it |
| `SUPER` + `SHIFT+P` | Select a region, annotate with Satty, then copy |
| `Print` | Select a region and open it in the Serpantinum screenshot editor |
| `SUPER` + `Y` | Toggle WuWa AI automatic translation |
| `SUPER` + `SHIFT+T` | One-shot OCR and Turkish translation |
| `SUPER` + `ALT+T` | Toggle mouse-selection translation |

The mouse-selection and one-shot translation scripts use `translate-shell` (`trans`) with a Google Translate backend by default. Selected text is sent over the network; do not use these shortcuts for sensitive text unless you replace the backend with a local workflow.

The WuWa OCR fallback uses the custom Ollama alias `wuwa-gemma`, based on `aya-expanse:8b` (not the Gemma model family). The model is pulled when you start its setup service manually; wait for setup to finish:

```bash
sudo systemctl start wuwa-gemma-init
sudo systemctl status wuwa-gemma-init --no-pager
```

The OCR script now checks that the model is available before beginning; it reports an error instead of treating a `null` response as translated text.

## Serpantinum desktop shell

The desktop shell is [Serpantinum](https://github.com/ilyamiro/serpantinum), a Quickshell-based bar, notification daemon, launcher, clipboard overlay, system panel, and optional dock for Wayland compositors. It is imported as a Flake input (`serpantinum`), enabled through its NixOS module (`programs.serpantinum.enable`) and configured through its Home Manager module in `home.nix` (`programs.serpantinum`). The daemon runs as a `systemd --user` service bound to `graphical-session.target`; it is not exec'd from `hyprland.lua`.

It replaces Waybar, Dunst, Rofi, and `nm-applet` as the running shell; those packages stay installed in the system profile as an explicit manual fallback (`waybar`, `dunst`, `rofi -show drun` in a terminal). Hyprlock and hypridle remain the lock/idle authority, mpvpaper keeps owning the live wallpaper, and Pypr scratchpads are unchanged. The bar mirrors the reference desktop layout recorded on 2026-11-28: the launcher menu button and MPRIS media widget sit on the left, the tappable workspace pills (click to switch, animated active-pill fill) are centered, and the clock with weather, tray, keyboard/Wi-Fi/volume cluster, and the sysmon readout stack on the right. Workspace transitions use a smooth vertical `slidevert` glide; windows open with a restrained spring-backed pop-in, while panels and special workspaces use coordinated scale/fade and vertical-sheet transitions. Focus fades and border changes are tuned separately. Pointer-driven dragging and manual-resize interpolation remain disabled to keep direct manipulation responsive; the animation profile does not add continuously running GPU effects. Window cycling (`ALT+Tab`) keeps the classic alt-tab flow. The integration details, keybind map, settings model, and update/fallback procedures are documented in [the Serpantinum integration guide](docs/SERPANTINUM.md).

## Gaming stack

| Component | Role |
|---|---|
| RADV | AMD Vulkan driver; `AMD_VULKAN_ICD=RADV`, `RADV_PERFTEST=gpl` |
| `lsfg-vk` | Pinned LSFG-VK v2 Vulkan layer, Qt6 UI, and CLI; per-game v2 profiles are declared in Home Manager `conf.toml`. CS2 is intentionally excluded from LSFG-VK frame generation. |
| `MAKO Renderer` | Pinned x86_64 Vulkan renderer installed by default through Home Manager; use inside games remains optional and is enabled per game. See the [NixOS integration guide](docs/MAKO.md). It does not replace LSFG-VK or edit existing game profiles. |
| `OptiScaler` | Optional per-game DLL proxy for supported Proton games. The manually invoked manager checks and verifies stable releases, then installs only into a selected game directory; see the [setup guide](docs/OPTISCALER.md) and [manager guide](docs/OPTISCALER-MANAGER.md). No system-wide install or global DLL override. |
| `low_latency_layer` | Vulkan latency layer enabled globally using `LOW_LATENCY_LAYER=1`; keeps the default AMD Anti-Lag interface for native Linux games such as CS2. Compatible Proton games can opt into Reflex with `LOW_LATENCY_LAYER_REFLEX=1 %command%`; incompatible games can use `DISABLE_LOW_LATENCY_LAYER=1 %command%`. |
| Darling-LoL (experimental, opt-in) | Pinned upstream macOS compatibility launcher; disabled by default. The upstream project currently warns of Riot suspensions and permanent account restrictions. See [the gaming guide](docs/GAMING.md#experimental-darling-lol-opt-in) before enabling. |
| GameMode | Applies the configured game-time priority and performance settings |
| Gamescope | Fullscreen and window rules for games |
| MangoHud | FPS, frametime, GPU/CPU, and temperature overlay |
| Waybar AMD GPU telemetry (manual fallback) | The read-only AMDGPU sysfs reader and tests remain available when manually starting Waybar; Serpantinum's active bar does not currently include this module. |
| sched_ext / `scx_bpfland` | BPF-Land is loaded by `scx-loader`; `scxctl stop` returns scheduling to the kernel's RT-Bore/BORE fallback |
| power-profiles-daemon | Power profile / CPU governor management |
| Steam / Proton / Wine | Windows game compatibility tools |

### LSFG-VK schema

**LSFG-VK schema:** Home Manager generates the v2 `conf.toml` configuration using the `version = 2` declaration, the `[global]` table, and the v2 `[[profile]]` profile format. Keep per-game profiles in that v2 structure; do not copy legacy v1 profile syntax into the generated file. The `scripts/test-lsfg-vk-v2.py` regression checks the package declaration, pinned source, Vulkan manifest, and generated TOML. Normal CI evaluates the LSFG-VK v2 and MAKO derivation paths but does not compile those package outputs; package compilation belongs to the separate Full NixOS System Build workflow. This schema validation does not change or rewrite the existing per-game profile choices.

### MAKO Renderer for Proton games

MAKO Renderer is a pinned Vulkan layer package for frame generation, spatial scaling, and bundled shader effects. The Home Manager configuration installs it by default; using it inside a game is optional and requires a per-game launch option. The pinned v4.6.0 Linux archive is packaged through Nix, and the upstream mutable user-local installer is intentionally not used. Open its configuration UI with `mako-ui`, create a profile for the detected game process, and use the launch option shown by the UI (the basic prefix is `mako-launch %command%`). Package installation alone does not inject MAKO into any game. See the [MAKO NixOS guide](docs/MAKO.md) for its Lossless Scaling prerequisite, Vulkan-layer isolation behavior, Flatpak boundary, build notes, and the [recommended per-game baseline for the RX 6700 XT](docs/MAKO.md#recommended-per-game-baseline-for-this-rx-6700-xt). Do not stack MAKO Frame Generation with LSFG-VK or OptiScaler Frame Generation. The global AMD low-latency default and existing LSFG-VK profiles remain unchanged.

### OptiScaler for Proton games

**OptiScaler for Proton games:** OptiScaler is an optional per-game DLL proxy, not a NixOS system package or a Vulkan layer. Keep it confined to compatible offline/single-player games, and follow the [RX 6700 XT / RADV setup notes](docs/OPTISCALER.md). The optional [OptiScaler Manager](docs/OPTISCALER-MANAGER.md) can check/download/verify stable releases and perform a user-confirmed install in one selected game folder; it does not run in the background, change Steam settings, or modify NixOS/Home Manager. Do not enable its frame generation at the same time as MAKO or LSFG-VK Frame Generation for one game.

**Lossless Scaling prerequisite:** Install Lossless Scaling through Steam on the host. The `lsfg-vk` Nix package provides the Vulkan frame-generation layer; it does not bundle the Lossless Scaling application. If Lossless Scaling is installed in a non-default Steam library, configure the corresponding path in the LSFG-VK configuration.

The upstream Vulkan manifest enables the latency layer through `LOW_LATENCY_LAYER=1` and supports per-game opt-out through `DISABLE_LOW_LATENCY_LAYER=1`. The system keeps the default AMD Anti-Lag interface globally; compatible Proton games can opt into Reflex with `LOW_LATENCY_LAYER_REFLEX=1 %command%`. To disable the layer for one incompatible game, launch it with `DISABLE_LOW_LATENCY_LAYER=1 %command%`. Inspect active layers with:

```bash
VK_LOADER_DEBUG=layer vulkaninfo 2>&1 | grep -iE 'korthos|lsl'
```

**CS2 / Source 2 note:** the upstream [`low_latency_layer` v0.2.0 release notes](https://github.com/Korthos-Software/low_latency_layer/releases/tag/v0.2.0) document frame-pacing issues when an in-engine FPS cap is enabled. While the layer is active, use `fps_max 0` in CS2 until upstream resolves the issue; an external cap such as MangoHud's has been reported not to trigger it. If you still see stutter or frame-pacing problems, opt CS2 out with `DISABLE_LOW_LATENCY_LAYER=1 %command%` and compare frametimes.

### CS2 Gamescope launch options

Use this complete line in CS2's Steam launch options on the reference host:

```bash
MANGOHUD_CONFIG=read_cfg,fps_limit=170 XKB_DEFAULT_LAYOUT=tr gamescope -f -w 1440 -h 1440 -W 2560 -H 1440 -S stretch --force-grab-cursor -- gamemoderun mangohud %command% +fps_max 0
```

This launches a 1440×1440 game surface in fullscreen and stretches it to a 2560×1440 output, sets Gamescope's keyboard layout to Turkish, grabs the cursor, and runs CS2 through GameMode and MangoHud. MangoHud applies the external 170 FPS cap; `+fps_max 0` intentionally leaves Source 2's in-game cap disabled to avoid the low-latency-layer frame-pacing issue described above. The command does not set monitor refresh rate; configure the display refresh separately.


## Important configuration decisions

- `systemd-boot` is used; UEFI is required.
- The QEMU hook is installed via `virtualisation.libvirtd.hooks.qemu.vfio`. The path is supplied by NixOS to libvirt's hook mechanism.
- The hook uses an explicit store-path Bash interpreter and controlled `PATH`, since libvirt service environments are minimal.
- `zramSwap` explicitly sets `memoryPercent = 100`, giving the 32 GB reference host a logical ZRAM swap capacity of up to all detected RAM (about 32 GB). This sets the device's maximum storable swap size; it does **not** reserve 32 GB of physical RAM at boot. Physical RAM is used as compressed pages are written. LZ4 is selected explicitly (the NixOS module default is ZSTD), with priority `100` (module default `5`); encrypted disk swap remains at priority `10`. ZRAM is tried first; ZSwap remains disabled to avoid double compression. See the [NixOS ZRAM module options](https://github.com/NixOS/nixpkgs/blob/04906337b6d53e8bb0eaf0470ae9f070a4d4eb55/nixos/modules/config/zram.nix).
- `vm.swappiness` is not overridden; the kernel/NixOS default is retained instead of forcing the previous value of `180`.
- The NixOS userland stays on the generic `x86_64-linux` host-platform baseline, preserving compatibility with standard x86-64 substitutes where available. x86-64-v3 is applied **only to the CachyOS RT-Bore-LTO kernel** through `processorOpt = "x86_64-v3"`; the selected kernel therefore requires an x86-64-v3-capable CPU.
- `services.scx-loader` starts `scx_bpfland` through sched_ext. RT-Bore/BORE remains the kernel fallback; while sched_ext is active, BPF-Land replaces normal-task scheduling. Use `scxctl stop` to return to the kernel scheduler for comparison.
- `systemd.oomd` monitors the root and user slices. EarlyOOM is not enabled alongside it.
- Ananicy-cpp is not enabled; avoid stacking another per-process priority policy over sched_ext and GameMode.
- `NetworkManager-wait-online.service` is disabled because the reference host has no network-mounted filesystems. Re-enable it if a future remote mount or service needs network-online ordering.
- `hypridle` requests suspend after 3600 seconds (one hour); the configured `before_sleep_cmd` invokes Hyprlock before suspension.

- **Brave integration:** This repository installs the `brave-origin` Nixpkgs package through `environment.systemPackages`. The `mpvpaper-watchdog` class filter covers both `brave-origin` and Helium's Linux `helium` window class, so either browser pauses the live wallpaper; the watchdog's independent GameMode behavior is unchanged. The Waybar MPRIS player list and title rewrite apply only when the manual Waybar fallback is started; they are not part of the active Serpantinum bar.
- **NixOS Kernel Manager:** the application-menu launcher is a compact native Qt 6 window built from `nixos/kernel-manager.nix` and `nixos/kernel-manager.cpp`. It presents the selected kernel in a single table with concise status and a bottom action row; system information and Flake details open read-only dialogs. Update/build/switch actions have separate confirmations, use one scoped Polkit helper session for privileged actions, and show mutating command output in Kitty. `nixos/kernel-manager.sh` remains only as a legacy terminal/Rofi fallback for repository checkouts; the migration helper does not deploy it to the standalone flake tree.
- **Helium Browser integration:** `nixos/helium.nix` wraps the official x86-64 Helium 0.22.4.1 AppImage with Nixpkgs `appimageTools`, installs its upstream desktop entry/icon, and requests Ozone Wayland auto-detection only when `NIXOS_OZONE_WL` and `WAYLAND_DISPLAY` are set. This is a community-maintained Nix wrapper, not an upstream-supported Nix package; the official upstream download is the AppImage. Helium is installed alongside Brave: no default-browser/MIME association, Brave package, Waybar MPRIS rule, or `mpvpaper-watchdog` rule is changed.
- **VG27AQ1A DisplayPort audio resume:** `services.pipewire.wireplumber.extraConfig` matches only the reference-host sink `alsa_output.pci-0000_0b_00.1.hdmi-stereo-extra4` and sets `session.suspend-timeout-seconds = 0`. The reference-host owner reported that the 2–3 second audio delay after pausing and resuming media disappeared with this rule in a temporary user-level WirePlumber drop-in. The declaration is in `nixos/hosts/nixos/configuration.nix`. Release #32's general `TARGET_HOST_VALIDATED=true` target-host attestation does not log a rule-specific check of this sink; activation of this exact rule and its persistence after reboot remain unverified. This leaves other sinks' idle-suspend behavior unchanged. See the [pinned NixOS WirePlumber module](https://github.com/NixOS/nixpkgs/blob/f4a03c008967841f2a0b3cb7c436fc6fc31671f6/nixos/modules/services/desktops/pipewire/wireplumber.nix) and [WirePlumber ALSA rules documentation](https://pipewire.pages.freedesktop.org/wireplumber/daemon/configuration/modifying_configuration.html).
- `render.cm_auto_hdr = 0` disables Hyprland's automatic switch to HDR when a fullscreen application needs it; it does not force HDR or 10-bit output. This is a deliberate Home Manager runtime setting. The v1.4.7 clean-install/VM validation did not separately measure HDR transitions, 10-bit output, or display-switch flicker; see [Hyprland's render options](https://wiki.hypr.land/configuring/core/config-options/).
- **UWSM session:** `HYPRLAND_CONFIG` is passed through the greetd wrapper; the merged configuration starts Hyprland under UWSM as `wayland-wm@Hyprland.service` and falls back to direct Hyprland execution if UWSM startup fails. This is active `main` behavior (PR #31, merged); a successful owner-reported UWSM login test on 24 November is recorded separately from reproducible CI evidence.
- **Solid white plus cursor:** `Plus-Cursor` uses one single-color `#FFFFFF` plus glyph for every cursor name, including pointer, hand, text, wait, and resize states. The glyph has no outline or second color, uses a transparent background, and is generated as SVG/PNG/XCursor assets; NixOS, Home Manager, GTK/X11, and Hyprland all select the same theme.
- `input-remapper` is installed, but this configuration does not enable its background service. Installing the package alone does not apply mappings; enable `services.input-remapper.enable = true` only when you intentionally configure remapping rules.
- `nowatchdog` and `nmi_watchdog=0` reduce watchdog-based lockup diagnostics in exchange for less diagnostic data.
- `usbcore.autosuspend=-1` and `kvm.ignore_msrs=1` are **not enabled by default** in `nixos/hosts/nixos/configuration.nix`. The former disables USB autosuspend and may increase idle power consumption; the latter suppresses some unknown MSR access failures and can hide guest problems. Add either only when the target hardware/guest needs it and after considering the trade-offs.


### Verify the active performance configuration

The following commands are read-only. Run them after boot to inspect the running kernel and confirm that the live system matches the checked-in performance choices; a configuration file or successful CI evaluation alone does not prove activation:

```bash
uname -r
swapon --show
zramctl
cat /sys/module/zswap/parameters/enabled
systemctl is-active systemd-oomd
cat /sys/kernel/sched_ext/state
cat /sys/kernel/sched_ext/root/ops
systemd-analyze
systemd-analyze blame | head
systemd-analyze critical-chain
```

For this reference configuration, ZRAM should have priority 100 ahead of encrypted disk swap at priority 10, with a logical capacity up to about 32 GB; that capacity does not reserve 32 GB of physical RAM at boot. The ZSwap parameter should report `N`, `systemd-oomd` should be active, and sched_ext should report `enabled` with BPF-Land (`scx_bpfland`) as the active ops. Use `scxctl stop` only when intentionally comparing against the RT-Bore/BORE kernel fallback; stopping sched_ext does not remove the kernel scheduler. In boot analysis, `blame` timings can overlap, so use `critical-chain` to identify dependencies that actually delay the boot target.

## Known limitations

- **2026-11-15 performance-profile build and hardware boundary:** the selected RT-Bore-LTO 7.3.4 kernel alone is overridden to x86-64-v3; NixOS userland remains on generic `x86_64-linux`. Full-system Build #20 [run](https://github.com/kUmutUK/nixos-hyprland-vfio/actions/runs/43653123079) successfully built the complete system and selected kernel on exact commit `46d2b809e4fe9530dde58c85450b3544cf5d1ed0`, using the then-current CachyOS/root/nested Nixpkgs inputs (`c9620070e884d55c5b5566e3fd46611ee24c4d3b` / `d4f25a3e562008648d45bcf2d70bcc7422cad84e` / `82566dfe91ca5e12bc10b36272280628142f651d`, now historical after the 19 November lock refresh). This closes the previous compile/build gate. **Historical Build #18** completed on ancestor source commit `c6f4b955475de2ea16bc2b34c59a95dad3a1ae78`; it does not validate the current locked revision or the derived x86-64-v3 kernel. Physical-host activation, booting that exact kernel, and post-boot verification of graphics, scheduler, ZRAM, and the full VM lifecycle remain unverified; the exact kernel SHA booted for that test was not recorded in the retained record. No performance gain is claimed.
- **Main RT-Bore-LTO kernel, official CachyOS EAC binary selection, and active Flake lock (10 December 2026, after weekly PR #90):** the current `nixos/flake.lock` pins the CachyOS kernel source to `b1a0c978e67b5f91f017e675e1c3a95745c439a0`. Its **nested CachyOS Nixpkgs package set** is `76e5f03029dfcfad3daca73b0818d87b838c54f1` (the `nixos-unstable-small` ref); the root NixOS system/userland Nixpkgs revision is `f13cc2263db2091fb4650f8029eb334455cbde33` (the `nixos-unstable` ref). These are distinct lock nodes resolved through `cachyos-kernel.inputs.nixpkgs` and `root.inputs.nixpkgs`, respectively. The same lock pins Serpantinum source `1becfd21ee50e81f3934cd9779059e1611ef5463`, its own nested Nixpkgs `c555305170f8bdcc9d420912c04cdf3d6d61d08c`, Ski `a8850097476bc3ccd6c93c734788a27809f283d0`, and shell wallpapers `6c9517d02470623fa98c742bfd9d3a305a24ecc1`. Serpantinum's Nixpkgs node is separately owned and differs from the root Nixpkgs revision. The previously reported 3 December RT-Bore-LTO SCX boot smoke test predates weekly PR #90 and does **not** validate the newly locked CachyOS source revision above: that earlier test reported zero failed systemd units, required storage/VFIO/KVM modules loaded, AMD graphics on `amdgpu`, and the USB keyboard/mouse detected. Bpfland 1.1.5's first `ops.init()` attempt returned `-12`; SCX Loader retried and then reported the scheduler attached. This remains a boot/runtime smoke test, not a benchmark or a proven allocator root-cause fix. The daily `linux-cachyos-rt-bore-lto-scx-test` profile (`MAXSMP` disabled, `NR_CPUS=128`) remains the configured primary/default kernel; its package version is 7.3.7. The EAC specialisation selects the official upstream prebuilt `linux-cachyos-eac` kernel `7.3.7-2`, matching signed systemd-boot `262.2_1-1`, and public EAC CA package `1-2`. The local flake pins the tested official kernel and headers with explicit archive hashes. The manual EAC publisher verifies both EFI signatures before publishing only the official EAC outputs; it does not build or publish the primary daily kernel. The post-install hook preserves the CachyOS-signed systemd-boot at its standard and fallback paths, signs normal NixOS kernels with the local DB key, and signs bootctl's optional retained previous-loader recovery copy with the local DB key when needed; it does not re-sign the EAC kernel. The earlier `7.3.5-2` upstream EAC metadata observation was made against the prior CachyOS source pin `478b9f7d63f69c4db8a502626db02bd6c457cfbc`; it must not be attributed to the new source pin without rechecking its metadata. The post-install hook keeps the daily SCX system as a local-DB-signed UKI but creates EAC as a direct Type #1 systemd-boot entry containing the original CachyOS-signed kernel and matching NixOS initrd; it verifies the kernel against the CachyOS EAC CA and does not re-sign the EAC kernel as a local-DB UKI. The daily SCX UKI remains the persistent default. Secure Boot key enrollment and activation remain manual host-side steps. The reference host reported a successful Fortnite launch on 5 December 2026 after selecting a generation-specific Type #1 EAC entry with both `iommu.passthrough=0` and `intel_iommu=on`. EAC selection is one-shot and must be selected again before each restart intended for Fortnite. The fixed-name `nixos-cachyos-eac.conf` entry and automatic legacy-UKI cleanup still require deployment and verification by a local rebuild. Epic's public well-known-key list still does not identify the exact CachyOS EAC CA by name or fingerprint; see the EAC guide. The daily RT-Bore-LTO variant is not published in the upstream CachyOS binary cache; the project uses the separate manual `cache-main-kernel.yml` publisher for its kernel outputs, while official prebuilt EAC artifacts are published independently. Full NixOS System Build #31 ([run](https://github.com/kUmutUK/nixos-hyprland-vfio/actions/runs/47661158008)) succeeded on exact source commit `7366043c7a00c62893834b5e2192ac497a7c4cf4` on 6 December 2026. It is an ancestor of the base `main` snapshot `1fb68b07617f59ecf356ba9af96debcd30e397c7`, 156 commits and 42 changed paths behind; importantly, Build #31 predates weekly PR #90 and does not validate the currently locked CachyOS/Nixpkgs inputs above. Normal CI #2238 ([run](https://github.com/kUmutUK/nixos-hyprland-vfio/actions/runs/48410680204)) passed on the earlier `main` snapshot `867c4e84aa67fc95d66d6d22023f318b04b32a0a`. Normal CI #2243 ([run](https://github.com/kUmutUK/nixos-hyprland-vfio/actions/runs/48422828036)) on base `main` `1fb68b07617f59ecf356ba9af96debcd30e397c7` reached the documentation-integrity suite and failed its six stale lock-provenance assertions; this documentation refresh addresses those mismatches, and a passing run for the resulting commit is not yet recorded. The full-system build remains an ancestor build, not a build of the current lock: `vm-xml/win10.xml` also changed after Build #31 and remains outside the release ancestor-build allowlist. A release therefore still needs a current full-system build or the documented exact-commit target-host attestation, plus separate `vm_xml_validated=true` evidence for the current VM XML. No current-lock full-system build or new physical-host VM test is claimed. Retain the primary kernel as the recovery path.

- **Checked-in VM XML compatibility boundary:** `vm-xml/win10.xml` uses the TPM 2.0 emulator profile `default-v1`, which requires libvirt 10.10.0 or newer on the host ([libvirt domain XML documentation](https://libvirt.org/formatdomain.html)). The current Win10 XML has two required USB `hostdev` entries, each with both a guest-side USB port assignment and a host-side source bus/device address. The reference-host values are not portable and can change after USB re-enumeration; verify the Razer (`1532:0098`) and Apple keyboard (`05ac:024f`) mappings with `lsusb` before use. The experimental Win11 XML uses two required VID/PID entries plus two optional VID/PID entries and has never been booted. The unmodified dual-guest XML remains outside the release allowlist pending libvirt/QEMU semantic validation and real Windows plus installed-NixOS guest boot tests.
- **USBGuard runs audit-safe, not enforcing:** the daemon allows unmatched devices and logs verdicts (`implicitPolicyTarget = "allow"`) and keeps already-connected devices in their current state (`presentDevicePolicy = "keep"`), so activation cannot lock out the keyboard or the VM-passed-through mouse. Enforcement is a deliberate owner step: generate an allowlist with `usbguard generate-policy`, review it, switch `implicitPolicyTarget` to `"block"`, and rebuild.
- **VirtIOFS access is per-share:** Win10 shares `/mnt/media/win-share`, `/home/localhost`, and `/etc/nixos` read/write, while `/etc` and `/nix/store` are read-only. The experimental Win11 template keeps only a read-only `/mnt/media/win-share` share. Use Win10's writable home and NixOS configuration shares only with a trusted guest; the XML validator checks each source path and access mode.

### Rust/BTF build failure — diagnosis and workaround (2026-11-09)

The CachyOS RT-Bore-LTO 7.3.3 module build exposed the same BTF finalization failure in two optional Rust drivers. The first failure was:

```text
RUSTC [M] drivers/block/rnull/rnull.o
LD [M]  drivers/block/rnull/rnull_mod.ko
BTF [M] drivers/block/rnull/rnull_mod.ko
FAILED: load BTF from drivers/block/rnull/rnull_mod.ko.BTF.1: No such file or directory
```

After `BLK_DEV_RUST_NULL` was disabled, full-system build #17 no longer contained `rnull`, but failed on the Rust Generic Device Tree CPUFreq driver:

```text
LD [M]  drivers/cpufreq/rcpufreq_dt.ko
BTF [M] drivers/cpufreq/rcpufreq_dt.ko
FAILED: load BTF from drivers/cpufreq/rcpufreq_dt.ko.BTF.1: No such file or directory
```

The kernel Kconfig defines `CPUFREQ_DT_RUST` as the Rust-based Generic DT CPUFreq driver, and the cpufreq Makefile builds `rcpufreq_dt.o` from that symbol ([Kconfig](https://github.com/torvalds/linux/blob/7475ea8b58616b33c04afb976cf0fbaad9dd63fb/drivers/cpufreq/Kconfig), [Makefile](https://github.com/torvalds/linux/blob/7475ea8b58616b33c04afb976cf0fbaad9dd63fb/drivers/cpufreq/Makefile)). This project targets an x86_64 Ryzen host and does not use either optional Rust driver.

The repeated missing `.ko.BTF.1` failure across two different Rust modules shows the problem is not specific to `rnull_mod`. It points to the Rust + LTO + module-BTF path in this build. The build log resolved `pahole-1.32`; the version alone does not prove the root cause. The earlier `rustfmt` and libclang/Clang messages were not the terminating error.

**Updated workaround:** `nixos/hosts/nixos/configuration.nix` now disables both `BLK_DEV_RUST_NULL` and `CPUFREQ_DT_RUST` through the existing `boot.kernelPatches.structuredExtraConfig`. General Rust support, BTF, ThinLTO, and RT-Bore-LTO remain enabled. This is a targeted workaround for the two unused modules, not a claim that every Rust module is compatible with this LTO/BTF toolchain.

**Verification status:** manual full-system build #18 completed successfully on exact commit `c6f4b955475de2ea16bc2b34c59a95dad3a1ae78`, with both unused Rust-module symbols disabled. That validates the two-symbol workaround on the build baseline, not every later system change. The v1.4.7 release commit is 23 commits ahead of that baseline; release run #23 accepted the later runtime-affecting paths through the explicit owner hardware-validation attestation, not through a new GitHub full-system build.

### Prior target-system hardware validation — 2026-10-16

> **Historical scope as of 2026-10-16:** this result applies to the previous standard BORE-LTO kernel, not the then-untested RT-Bore-LTO kernel.
>
> On 2026-10-16, the project owner reported that GitHub Actions CI was green, the NixOS rebuild and standard BORE-LTO kernel build completed successfully, the Windows VM started, and a normal VM shutdown returned the host display and Hyprland session. At that time, the selected RT-Bore-LTO variant had not yet been built or tested. This is a historical, owner-reported result for the previous kernel and was not independently reproduced during this audit. The later RT-Bore-LTO test is recorded in the 2026-11-03 update below.

### Historical target-system validation update — 2026-10-23 (superseded by 2026-11-03)

> The project owner reported that NixOS rebuilt successfully, the RT-Bore-LTO ThinLTO kernel compiled successfully, the Windows VM started and shut down normally, and control returned to Hyprland. This is historical owner-reported validation; the later 3 November result below is the current target-hardware record.

### Target-system validation update — 2026-11-03 (historical)

> On 3 November 2026, the project owner confirmed that the then-current target configuration rebuilt successfully, the selected RT-Bore-LTO ThinLTO kernel compiled locally, and the Windows 10 VM started and completed a normal shutdown, returning the host display and Hyprland session. The corresponding `nixos/flake.lock` resolved the CachyOS kernel input to `755712deee259ef7efbfe9154038a270c3d75a87`. This is an owner-reported historical physical kernel test, not independent reproduction and not a guarantee for other hardware. It covers the normal VM start/shutdown and host-recovery path; it does not validate libvirt saved-state or managed-save restore, and it must not be attributed to the newer kernel revision currently recorded in `nixos/flake.lock`.

## Repository map (selected entry points; non-exhaustive)

This is a curated map of selected entry points, not a complete inventory of the 101 tracked files. Use the repository file browser for the full source tree.

```text
.
├── .gitignore
├── DISCLAIMER.md
├── README.md
├── CONTRIBUTING.md
├── INSTALLATION.md
├── RELEASING.md
├── nixos/
│   ├── flake.nix
│   ├── flake.lock
│   ├── lsfg-vk-v2.nix
│   ├── mesa-radv-pfp.nix
│   ├── mako-renderer.nix
│   ├── helium.nix
│   ├── kernel-manager.nix
│   ├── kernel-manager.cpp
│   ├── easyanticheat-eos-package.nix
│   ├── easyanticheat-eos-module.nix
│   ├── fastfetch/
│   │   ├── config.jsonc
│   │   └── fastfetch-red-v8.png
│   ├── hosts/
│   │   ├── .template/
│   │   └── nixos/
│   │       ├── configuration.nix
│   │       ├── hardware-configuration.nix
│   │       ├── home.nix
│   │       ├── host-settings.nix
│   │       └── hooks/
│   │           └── qemu
├── vm-xml/
│   ├── win10.xml
│   └── win11.xml
├── scripts/
│   ├── apply-radv-pfp.py
│   ├── test-radv-config.py
│   ├── benchmark-capture.sh
│   ├── benchmark-report.py
│   ├── test-benchmark-report.py
│   ├── backup-vm.sh
│   ├── vfio-health.sh
│   ├── optiscaler_manager.py
│   ├── test-optiscaler-manager.py
│   ├── test-vm-xml-paths.py
│   ├── test-documentation-integrity.py
│   └── test-release-workflow-python.py
└── docs/
    ├── GAMING.md
    ├── BTRFS-AND-KERNEL-MANAGEMENT.md
    ├── EAC-RT-BORE-LTO.md
    ├── MIGRATION-GUIDE.md
    ├── OPTISCALER-MANAGER.md
    └── SERPANTINUM.md
```

The root files provide the project entry point, installation guidance, contribution requirements, release procedure, and safety disclaimers. The NixOS directory owns the system/Home Manager modules and pinned package expressions; `vm-xml/` holds the Windows guest template; `scripts/` contains installer, maintenance, and regression helpers; `docs/` contains supporting technical guides.

- `nixos/hosts/nixos/configuration.nix`, `nixos/hosts/nixos/home.nix`, `nixos/flake.nix`, and `nixos/flake.lock`: NixOS modules, Home Manager configuration, flake outputs, and locked inputs.
- `nixos/easyanticheat-eos-package.nix` and `nixos/easyanticheat-eos-module.nix`: pinned Epic EAC Linux v2 service package and socket-activated NixOS module, enabled only by the signed EAC specialisation.
- `nixos/mesa-radv-pfp.nix`: SHA-256-pinned Mesa 26.3.1 package with the custom RADV PFP_SYNC_ME restoration for both 64-bit and 32-bit system graphics; `nixos/lsfg-vk-v2.nix`: pinned LSFG-VK v2 package; `nixos/mako-renderer.nix`: MAKO Renderer package; `nixos/helium.nix`: hash-pinned Helium AppImage package; `nixos/kernel-manager.nix` and `nixos/kernel-manager.cpp`: native Qt 6 Kernel Manager application.
- `nixos/fastfetch/config.jsonc` and `nixos/fastfetch/fastfetch-red-v8.png`: the red Kitty-direct Fastfetch profile and its logo, linked into `~/.config/fastfetch/` by Home Manager and staged/backed up by the installer.
- `scripts/apply-radv-pfp.py` is the shared Mesa source-transform helper used by the Nix derivation and `scripts/test-radv-config.py`; the regression suite verifies insertion and fail-closed behavior against temporary source fixtures.
- `nixos/hosts/nixos/hooks/qemu` and `vm-xml/win10.xml`: VFIO handoff hook and Windows guest template.
- `scripts/optiscaler_manager.py` and `scripts/test-optiscaler-manager.py`: optional per-game manager and its offline regression suite; see [the manager guide](docs/OPTISCALER-MANAGER.md).
- `nixos/kernel-manager.cpp`: compact Qt 6 desktop UI with a single kernel table and read-only system/Flake detail dialogs. Privileged updates and switches use one scoped Polkit session; mutating command output opens in Kitty. `nixos/kernel-manager.sh` remains a legacy terminal/Rofi fallback source and is no longer the desktop launcher; it lives in repository checkouts only and is not part of the deployed flake tree.
- `scripts/test-vm-xml-paths.py`, `scripts/test-documentation-integrity.py`, `scripts/test-release-workflow-python.py`, and the other `scripts/test-*.py` files: focused regression checks.
- `docs/SERPANTINUM.md`: Serpantinum desktop-shell integration — what it replaces, what it keeps, the keybind map, the settings model, and update/fallback procedures.
- `docs/MIGRATION-GUIDE.md`: the 2026-11-19 hosts/ restructure — what moved, how to migrate a deployed host, and the post-merge validation sequence.
- `docs/BTRFS-AND-KERNEL-MANAGEMENT.md`: Btrfs Assistant's Polkit launcher/agent and declarative CachyOS kernel management on NixOS.
- `docs/EAC-RT-BORE-LTO.md`: official EAC specialisation, signed daily UKI and EAC direct-kernel entry, ASUS Secure Boot enrollment/verification, reference-host measured-boot validation, and the remaining Epic-key acceptance caveat.
- `docs/CACHIX-BINARY-CACHE.md`: project Cachix dashboard, Nix substituter endpoint, and trust configuration.
- `nixos/hosts/.template/`: new-host template with the AMD/VFIO review checklist; copy it to add a second machine.
- `.git-cliff.toml`, `RELEASING.md`, and `.github/workflows/release.yml`: release-note generation, release procedure, and automated release workflow.

## Validation

Run contributor checks from the repository root. Enter the development shell with `nix develop ./nixos` first so the pinned Nix tools are available.

The Bash syntax-check loop is kept in sync with [CONTRIBUTING.md](CONTRIBUTING.md):

```bash
  for f in \
    install.sh \
    scripts/package-source-zip.sh \
    scripts/verify-source-revision.sh \
    scripts/test-source-revision.sh \
    scripts/installer-lock.sh \
    scripts/pci-address.sh \
    scripts/test-installer-lock.sh \
    nixos/hosts/nixos/hooks/qemu \
    scripts/test-vfio-hook-driver-state.sh \
    scripts/test-installer-invariants.sh \
    scripts/test-installer-rollback.sh \
    scripts/test-manual-vm-bootstrap.sh \
    scripts/backup-vm.sh \
    scripts/test-backup-vm.sh \
    scripts/vfio-health.sh \
    scripts/test-vfio-health.sh \
    scripts/waybar-amdgpu.sh \
    scripts/test-waybar-amdgpu.sh \
    scripts/host-profile.sh \
    scripts/test-host-profile.sh \
    scripts/automated-vm-backup.sh \
    scripts/test-automated-vm-backup.sh \
    scripts/benchmark-capture.sh \
    nixos/kernel-manager.sh
  do
    bash -n "$f"
  done
```

Run the syntax, formatting, and static-analysis checks used by normal CI:

```bash
for f in install.sh scripts/package-source-zip.sh scripts/verify-source-revision.sh scripts/test-source-revision.sh scripts/installer-lock.sh scripts/pci-address.sh scripts/test-installer-lock.sh nixos/hosts/nixos/hooks/qemu scripts/test-vfio-hook-driver-state.sh scripts/test-installer-invariants.sh scripts/test-installer-rollback.sh scripts/test-manual-vm-bootstrap.sh scripts/backup-vm.sh scripts/test-backup-vm.sh scripts/vfio-health.sh scripts/test-vfio-health.sh scripts/waybar-amdgpu.sh scripts/test-waybar-amdgpu.sh scripts/host-profile.sh scripts/test-host-profile.sh scripts/automated-vm-backup.sh scripts/test-automated-vm-backup.sh scripts/benchmark-capture.sh nixos/kernel-manager.sh; do
  bash -n "$f"
done
find ./nixos -type f -name "*.nix" -print0 | xargs -0 -r nixfmt --check
shellcheck -S warning install.sh scripts/package-source-zip.sh scripts/verify-source-revision.sh scripts/test-source-revision.sh scripts/installer-lock.sh scripts/pci-address.sh nixos/hosts/nixos/hooks/qemu scripts/test-vfio-hook-driver-state.sh scripts/test-installer-invariants.sh scripts/test-installer-lock.sh scripts/test-installer-rollback.sh scripts/test-manual-vm-bootstrap.sh scripts/backup-vm.sh scripts/test-backup-vm.sh scripts/vfio-health.sh scripts/test-vfio-health.sh scripts/waybar-amdgpu.sh scripts/test-waybar-amdgpu.sh scripts/host-profile.sh scripts/test-host-profile.sh scripts/automated-vm-backup.sh scripts/test-automated-vm-backup.sh scripts/benchmark-capture.sh nixos/kernel-manager.sh
bash scripts/test-installer-lock.sh
statix check .
deadnix .
```

The ShellCheck command includes `scripts/pci-address.sh` because the installer sources that helper. The formatting command checks every Nix expression under `nixos/` without rewriting it. Statix and Deadnix are required CI gates, not optional style suggestions.

Run the focused regression checks before proposing a change:

```bash
python3 scripts/test-documentation-integrity.py
python3 scripts/test-release-workflow-python.py
bash scripts/test-installer-lock.sh
python3 scripts/test-optiscaler-manager.py
python3 scripts/test-lsfg-vk-v2.py
python3 scripts/test-mako-renderer.py
python3 scripts/test-vm-xml.py
python3 scripts/test-vm-xml-structure.py
python3 scripts/test-vm-xml-paths.py
python3 scripts/test-vm-xml-sync.py
python3 scripts/test-vm-diagnostic.py
python3 scripts/test-vm-iso-paths.py
bash scripts/test-host-profile.sh
bash scripts/test-automated-vm-backup.sh
python3 scripts/test-benchmark-report.py
```

Build the LSFG-VK v2, Helium, and native Qt Kernel Manager flake outputs from the NixOS flake directory:

```bash
cd nixos
nix build .#lsfg-vk-v2
nix build .#helium
nix build .#kernel-manager
```

Normal push/PR CI runs the archive, installer, VM, VFIO hook, generated Lua, ShellCheck, Statix, Deadnix, regression, and Nix derivation-evaluation checks. It resolves the Mesa/RADV and pinned application-package derivations, but does not compile package outputs. Compilation of the complete default NixOS closure (including the selected Mesa/RADV ABIs and active system packages) stays in the separate manually dispatchable and weekly **Full NixOS System Build** workflow; this is not a per-commit check. The dedicated manual EAC workflow remains separate for official signed kernel artifacts. For `install.sh`, normal CI provides static and mocked regression coverage only; no end-to-end run has been recorded for the current `main` source, and the existing target-host attestations (re-published v1.6.0 source, Releases #52/#54) are maintainer declarations without committed transcripts. Normal CI is not a substitute for the full NixOS system build when NixOS modules, kernel settings, flake inputs, or other closure-affecting files change; see the release requirements below. A release requires a successful full-system build for the tagged commit or an unchanged allowlisted ancestor; see [RELEASING.md](RELEASING.md).

## Releasing

### Maintainer binary cache (Cachix) activation

The project has **three independent manual Cachix publishers**. They share the
same project cache and the GitHub Actions secret `CACHIX_AUTH_TOKEN`, but
their build targets and publication scopes are deliberately separate.

**System Mesa/RADV packages**

The **Mesa RADV binary cache (manual)** workflow
(`.github/workflows/cache-mesa-radv.yml`) builds and publishes every declared
output of the exact 64-bit and 32-bit Mesa packages selected by
`hardware.graphics.package` and `hardware.graphics.package32`. Before
building, it verifies that both Flake aliases match the evaluated NixOS
derivations. It tries the existing Cachix paths first, builds cache misses,
and publishes both output sets plus runtime closures. A separate verification
job checks the remote paths after the upload finishes. It is manual and
restricted to `main`; it does not build or activate the full system.

The Full NixOS System Build consumes the same Cachix endpoint read-only. A
matching Mesa path can be substituted; a cache miss is still built as part
of the complete system closure. The publisher does not replace the
full-system build/release qualification or the target-host Vulkan checks.

**Primary/default daily kernel**

The **CachyOS main kernel binary cache (manual)** workflow
(`.github/workflows/cache-main-kernel.yml`) builds only `.#cachyos-main-kernel`
and all declared outputs selected by `.#cachyos-main-kernel^*`. The flake
alias resolves to the kernel actually selected by
`nixosConfigurations.nixos.config.boot.kernelPackages.kernel`, currently the
boot-tested CachyOS 7.3.7 `linux-cachyos-rt-bore-lto-scx-test` profile.

The publisher collects the three kernel outputs (`out`, `dev`, and
`modules`) and their runtime closures. A separate dependent verification job
checks all three paths in Cachix after the publish action's post-job upload
has completed. It does not build the full NixOS toplevel, the EAC
specialisation, or either inactive legacy kernel. A configuration, source, or
KCFI change creates a different store path and therefore causes a cache miss
and a real build.

**Official EAC kernel**

The **CachyOS EAC kernel binary cache (manual)** workflow
(`.github/workflows/cache.yml`) handles only the official, prebuilt artifacts
from the pinned CachyOS kernel Flake input. It does not compile a custom EAC
kernel or rebuild the primary daily kernel. The workflow checks the EFI
signatures of `linux-cachyos-eac` and `systemd-boot-cachyos-signed` against
the public CachyOS EAC CA before publication.

The current `nixos/flake.lock` pin is CachyOS source
`478b9f7d63f69c4db8a502626db02bd6c457cfbc`, with nested Nixpkgs
`d9de78928f73d383d88bf4a88ed919277fad33fb`. Its upstream EAC metadata
currently reports kernel and headers `7.3.5-2`; the flake deliberately
overrides those entries to the tested `7.3.7-2` packages and their fixed
hashes. The kernel and headers come from the official CachyOS archive, while
signed systemd-boot `262.2_1-1` and public CA package `1-2` remain on the
CDN77 mirror. The publisher
pushes every declared kernel output (`out`, `dev`, `modules`), the signed
bootloader output, and the public CA package plus runtime closures. It does
not publish the main kernel, the two inactive legacy kernels, or the full
NixOS system toplevel.

Manual run [`#47188193664`](https://github.com/kUmutUK/nixos-hyprland-vfio/actions/runs/47188193664)
completed successfully: the official kernel and headers package signatures
and hashes passed, both EFI signatures verified against the CachyOS EAC CA,
and the post-publish job confirmed all five EAC store paths in Cachix. This
does not enroll the CA in firmware, create a UEFI entry, enable Secure Boot,
prove TPM measured boot, establish Epic's acceptance of the exact CA, or
prove that a protected game launches. The normal daily kernel remains
unsigned for Secure Boot; do not enable Secure Boot until a separate trusted
signing plan also preserves a working normal-boot/recovery path.

**Inspect the primary kernel cache paths.** Run these Fish commands from the
deployed `/etc/nixos/nixos` flake directory (or the repository's `nixos/`
directory):

```fish
set CACHE "https://kumutuk-nixos-hyprland-vfio.cachix.org"
set MAIN_KERNEL (sudo nix build --no-link --print-out-paths --no-update-lock-file .#cachyos-main-kernel)
set MAIN_KERNEL_OUTPUTS (sudo nix build --no-link --print-out-paths --no-update-lock-file '.#cachyos-main-kernel^*')

for STORE_PATH in $MAIN_KERNEL_OUTPUTS
    echo "=== $STORE_PATH"
    sudo nix path-info "$STORE_PATH"; or echo "LOCAL MISSING"
    sudo nix path-info --store "$CACHE" "$STORE_PATH"; or echo "CACHIX MISSING"
end

test -s "$MAIN_KERNEL/bzImage"
```

**Inspect the official EAC artifacts and their cache paths:**

```fish
set EAC_KERNEL (sudo nix build --no-link --print-out-paths --no-update-lock-file .#cachyos-eac-kernel)
set EAC_OUTPUTS (sudo nix build --no-link --print-out-paths --no-update-lock-file '.#cachyos-eac-kernel^*')
set EAC_BOOT (sudo nix build --no-link --print-out-paths --no-update-lock-file .#cachyos-eac-systemd-boot)
set EAC_CA (sudo nix build --no-link --print-out-paths --no-update-lock-file .#cachyos-eac-signing-key)

for STORE_PATH in $EAC_OUTPUTS $EAC_BOOT $EAC_CA
    echo "=== $STORE_PATH"
    sudo nix path-info "$STORE_PATH"; or echo "LOCAL MISSING"
    sudo nix path-info --store "$CACHE" "$STORE_PATH"; or echo "CACHIX MISSING"
end

test -s "$EAC_KERNEL/bzImage"
test -s "$EAC_BOOT/systemd-bootx64.efi"
test -s "$EAC_CA/cachyos-eac-ca.der"

# Inspect the upstream signatures with the packaged public CA; never re-sign them.
openssl x509 -inform DER -in "$EAC_CA/cachyos-eac-ca.der" -out /tmp/cachyos-eac-ca.pem
sudo sbverify --cert /tmp/cachyos-eac-ca.pem "$EAC_KERNEL/bzImage"
sudo sbverify --cert /tmp/cachyos-eac-ca.pem "$EAC_BOOT/systemd-bootx64.efi"
```

The remote `nix path-info --store` result proves that Cachix advertises a
store path. It does not prove anything about EFI signing. Cachix signatures
authenticate Nix store paths only; they are not Secure Boot signatures.

The **Full NixOS System Build** workflow consumes the project cache read-only.
It can substitute the exact primary-kernel derivation published by the
main-kernel workflow; a cache miss still builds that derivation as part of
the full system build. EAC remains a separate manual publisher and its
artifacts do not replace the daily-kernel cache. Keep the trusted Cachix key
in root-managed NixOS daemon configuration, not in `flake.nix`.

See [`RELEASING.md`](RELEASING.md) for the semantic-versioning process, release prerequisites, and GitHub Releases workflow. Normal CI must pass for the exact tagged commit (or manual-release commit), and a successful full NixOS system build must exist for that commit or an ancestor. An ancestor build is accepted automatically only when every intervening change is in the literal allowlist in `.github/workflows/release.yml`. `install.sh` remains outside that automatic allowlist; a post-build installer change normally requires a new full-system build, but a manual Release from `main` can accept it with `target_host_validated` only after the exact current installer was used for a clean installation and the documented boot/Windows VM/GPU-handback/Hyprland checks passed. The checkbox does not bypass exact-commit Normal CI or the requirement for a successful ancestor full-system build.

## License

MIT. See [`LICENSE`](LICENSE).
