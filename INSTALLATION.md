# NixOS Hyprland + VFIO Installation Guide


This guide walks through an AMD-oriented **NixOS + LUKS2 + Btrfs + Hyprland + VFIO** installation.

> **Recommended approach: install manually.** This guide is for a clean installation. Follow the steps in order and understand each command before running it. `install.sh` is not a clean installer or disk-partitioning tool; it is an optional, higher-risk helper for advanced users migrating an existing NixOS system. Read [`README.md`](README.md) for its risk notice and the alternative manual migration steps.
>
> **EXPERIMENTAL — LIVE VALIDATION EVIDENCE IS INCOMPLETE:** the 16 November owner note said `install.sh` had not been tried. Release #54 subsequently accepted `TARGET_HOST_VALIDATED=true` for the exact re-published v1.6.0 source `d845ccfb5dec3daf705b59bc29f2e5f14e4ee767`; the earlier Release #52 declaration covered only the superseded tag source `3c518e45d979db3234f7628ccbf3979a0057dcf2`. Both are maintainer declarations; the supporting target-host transcript is not committed and cannot be independently reproduced. The audited main baseline is six commits and 15 changed paths after v1.6.0; `install.sh` changed by 36 insertions and one deletion. The audited main installer adds the x86-64-v3 CPU/OS feature preflight, which is covered by Release #54's source scope but not by Release #52's declaration. CI syntax, ShellCheck, and mocked regressions do not exercise a retained live migration/rollback transcript. Treat the helper as experimental and prefer the manual procedure.
>
> The migration helper uses a non-blocking per-user process lock before prompting or deployment. A second run by the same user exits rather than overlapping backups and rollback; separately configured lock paths or different user accounts are not coordinated, so run the migration from one account at a time. Before any backup or system-file mutation, it now fails closed unless `/etc/nixos/hashedPassword` is non-empty and has `root:root` ownership with mode `0600`; create or repair the local-account hash using the manual migration instructions first.

> **Windows 10 guest lifecycle:** the default VM template targets Windows 10 22H2, whose standard Home/Pro support ended on 14 October 2025. The repository does not enroll the guest in ESU or verify license eligibility/update status. Confirm that the installed edition and license receive current security updates under an applicable ESU or other supported lifecycle before using the VM online. See [Microsoft's guidance](https://support.microsoft.com/en-us/windows/windows-10-support-has-ended-on-october-14-2025) and [ESU FAQ](https://learn.microsoft.com/en-us/lifecycle/faq/extended-security-updates). The existing XML is not a Windows 11 migration path.

---

# ⚙️ Prerequisites

- NixOS 26.05 Live ISO
- UEFI system
- AMD Ryzen CPU
- AMD Radeon RX 6700 XT (Navi 22) — the reference GPU for this configuration. Other RX 6000/7000 cards are not considered supported until PCI/IOMMU groups, GPU reset behavior, and ROCm settings have been verified separately.
- At least 818 GiB of storage (about 879 GB decimal) for the 817 GiB system layout and a minimal remainder partition; a 1 TB-class drive is recommended in practice.

**ISO and installed-package channel are separate:** The NixOS 26.05 Live ISO is the installer environment only. The installed system's package set is selected by `nixos/flake.nix`: its root `nixpkgs` input follows `nixos-unstable`, with the exact source revision recorded in `nixos/flake.lock`. `system.stateVersion = "26.05"` selects compatibility defaults; it does not pin the installed packages to the 26.05 channel. The installed package snapshot can therefore differ from the Live ISO. Keep flake updates deliberate and review the lock-file diff.

**Gaming prerequisite:** If you plan to use LSFG-VK frame generation, install Lossless Scaling through Steam on the host. The Nix flake supplies the Vulkan layer, not the Lossless Scaling application. For a non-default Steam library, set the correct path in the LSFG-VK configuration.

**LSFG-VK version:** The active configuration uses upstream v2, with `version = 2` and `[[profile]]` entries generated declaratively by Home Manager. The flake builds the layer/UI/CLI from the hash-pinned source expression `nixos/lsfg-vk-v2.nix`. It is a required part of the Nix source tree when deploying manually; do not copy only `configuration.nix`, `home.nix`, `flake.nix`, and `flake.lock`. The optional MAKO Renderer v4.6.0 package is defined in `nixos/mako-renderer.nix`; Helium Browser 0.22.4.1 is packaged from the official x86-64 AppImage in `nixos/helium.nix`. The native Qt 6 Kernel Manager UI is built from `nixos/kernel-manager.nix` and `nixos/kernel-manager.cpp`, and Home Manager exposes it as **NixOS Kernel Manager**. These package/source files must be deployed with the other flake-root Nix files. Follow the README's fifteen-file migration instructions. See [MAKO on NixOS](docs/MAKO.md) and [Btrfs and kernel management](docs/BTRFS-AND-KERNEL-MANAGEMENT.md) for application usage. Upstream LSFG-VK v2 is licensed CC BY-NC-ND 4.0; the package expression does not patch upstream source. When moving from an existing v1 setup, follow upstream's migration/validation guidance and check for stale v1 layer files before relying on the v2 install.

---

# 🚀 1. Live environment

Boot the NixOS Live ISO in UEFI mode. Confirm that the firmware booted the ISO in UEFI mode:

```bash
test -d /sys/firmware/efi && echo "UEFI boot confirmed" || { echo "ERROR: reboot the ISO in UEFI mode." >&2; exit 1; }
```

Connect to the network and set the Turkish keyboard layout:

```bash
nmtui
sudo loadkeys trq
```

Confirm that internet access works before cloning the repository:

```bash
ping -c 3 github.com
```
---

# 🔌 2. Optional SSH access and tmux

SSH is optional; all commands can be run directly at the PC. For remote installation, set a temporary password for the Live ISO's `nixos` account, start SSH, and read the IP address:

```bash
passwd
sudo systemctl start sshd
ip -br addr
```

From another computer, connect with:

```bash
ssh nixos@LIVE-ISO-IP
```

**Android / Termux:** install the SSH client in Termux and keep the phone awake
for the remote session:

```bash
pkg update
pkg install openssh
termux-wake-lock
ssh nixos@LIVE-ISO-IP
```

In Android settings, set Termux battery usage to **Unrestricted** (or disable
battery optimization for Termux; menu names vary by Android vendor). A wake
lock helps prevent the phone from sleeping, while the server-side tmux session
keeps installation commands running if the SSH connection drops.

If SSH reports that the host key changed because the Live ISO was restarted,
remove only the old key for that exact IP on the client and reconnect:

```bash
ssh-keygen -R LIVE-ISO-IP
```

Keep long-running installation commands in tmux on the Live ISO so they survive
an SSH disconnect:

```bash
nix-shell -p tmux --run 'tmux new -A -s nixos-install'
```

After reconnecting, reattach to the same session:

```bash
nix-shell -p tmux --run 'tmux attach -t nixos-install'
```

The password set with `passwd` here belongs only to the temporary Live ISO
account. It is not the installed `localhost` or root password. SSH is not
required for the installation. After all remote installation work is complete,
release the Android wake lock in Termux with `termux-wake-unlock`.

---

# 💾 3. Select and validate the target disk

> ⚠️ **The commands below completely erase the selected disk's entire partition table**, including every existing partition, data volume, and operating system.
> This destructive clean-install path is not an in-place repair and will not preserve an existing `/mnt/media` partition. Back up everything on the selected disk before proceeding.
> First inspect all attached drives and verify the target drive's model and serial number:

```bash
lsblk -o NAME,SIZE,MODEL,SERIAL,FSTYPE,MOUNTPOINTS
```

For a 1 TB-class reference disk, the intended layout is:

| Device | Size | Purpose |
|---|---:|---|
| `/dev/nvme0n1p1` | 1 GiB | EFI, mounted at `/boot` |
| `/dev/nvme0n1p2` | 16 GiB | Swap backing partition; encrypted with a random key at boot |
| `/dev/nvme0n1p3` | 800 GiB | LUKS2 container holding the Btrfs system |
| `/dev/nvme0n1p4` | Remaining space (about 114.5 GiB on a 931.5 GiB disk) | ext4 media volume, mounted at `/mnt/media` |

The device names above are examples, not stable identifiers. In a Live ISO session, `/dev/sda` may be the installer USB; identify the target by model, serial number, and capacity, not by assuming that the first disk is the internal drive. Never select the Live USB.

> Check the target drive twice. Replace `/dev/nvme0n1` below with your own
> whole-disk device. Choose whether to create the fourth media partition. Keep
> this shell open for the later partition, format, and mount blocks: they reuse
> `DISK`, `DISK_REAL`, `PART_PREFIX`, and `CREATE_MEDIA_PARTITION`.

```bash
set -Eeuo pipefail
DISK=/dev/nvme0n1    # CHANGE THIS
CREATE_MEDIA_PARTITION=yes # yes: use remaining space for ext4 /mnt/media; no: leave it unused
case "$CREATE_MEDIA_PARTITION" in
  yes|no) ;;
  *) echo "ERROR: CREATE_MEDIA_PARTITION must be yes or no." >&2; exit 1 ;;
esac
EXPECTED_PARTITIONS=3
if [[ "$CREATE_MEDIA_PARTITION" == "yes" ]]; then
  EXPECTED_PARTITIONS=4
fi

# Accept only a whole disk; reject partitions and nonexistent paths.
if [ ! -b "$DISK" ]; then
  echo "ERROR: $DISK is not an existing block device." >&2
  exit 1
fi
DISK_TYPE=$(lsblk -dnro TYPE "$DISK") || exit 1
if [ "$DISK_TYPE" != "disk" ]; then
  echo "ERROR: $DISK is not a disk device (type: $DISK_TYPE)." >&2
  exit 1
fi

DISK_REAL=$(readlink -f -- "$DISK") || {
  echo "ERROR: Could not resolve the target disk canonical device path." >&2
  exit 1
}
DISK_MODEL=$(lsblk -dnro MODEL "$DISK" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')
DISK_SERIAL=$(lsblk -dnro SERIAL "$DISK" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')
DISK_BYTES=$(sudo blockdev --getsize64 "$DISK") || {
  echo "ERROR: Could not read disk capacity." >&2
  exit 1
}
printf '\nSelected disk:\n  Device: %s\n  Model: %s\n  Serial: %s\n  Size: %s bytes\n' \
  "$DISK_REAL" "${DISK_MODEL:-unknown}" "${DISK_SERIAL:-unknown}" "$DISK_BYTES"

# These functions are called again in later code blocks. Stop if the disk path/model/serial
# number/size changes or the disk is mounted, active as swap, or held by another device.
assert_disk_identity() {
  local real model serial bytes type
  [ -b "$DISK" ] || { echo "ERROR: $DISK is no longer a block device." >&2; return 1; }
  real=$(readlink -f -- "$DISK") || return 1
  type=$(lsblk -dnro TYPE "$DISK") || return 1
  model=$(lsblk -dnro MODEL "$DISK" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')
  serial=$(lsblk -dnro SERIAL "$DISK" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')
  bytes=$(sudo blockdev --getsize64 "$DISK") || return 1
  if [ "$real" != "$DISK_REAL" ] || [ "$type" != "disk" ] || \
     [ "$model" != "$DISK_MODEL" ] || [ "$serial" != "$DISK_SERIAL" ] || \
     [ "$bytes" != "$DISK_BYTES" ]; then
    echo "ERROR: Disk identity differs from the initial check; do not continue with destructive operations." >&2
    return 1
  fi
}

assert_disk_unused() {
  local mountpoints active_swaps swap_dev backing_devices backing_dev backing_real
  local device holders_dir holder
  assert_disk_identity || return 1
  mountpoints=$(lsblk -nrpo MOUNTPOINTS "$DISK") || return 1
  if [[ "$mountpoints" =~ [^[:space:]] ]]; then
    echo "ERROR: $DISK or one of its partitions is mounted; refusing to erase it." >&2
    return 1
  fi
  active_swaps=$(sudo swapon --noheadings --raw --show=NAME) || {
    echo "ERROR: Could not verify active swap devices." >&2; return 1;
  }
  while IFS= read -r swap_dev; do
    [ -n "$swap_dev" ] || continue
    [ -b "$swap_dev" ] || continue
    backing_devices=$(lsblk --inverse --noheadings --raw --paths --output NAME "$swap_dev") || return 1
    while IFS= read -r backing_dev; do
      [ -n "$backing_dev" ] || continue
      backing_real=$(readlink -f -- "$backing_dev") || return 1
      if [ "$backing_real" = "$DISK_REAL" ]; then
        echo "ERROR: Active swap ($swap_dev) is on the target disk; operation cancelled." >&2
        return 1
      fi
    done <<< "$backing_devices"
  done <<< "$active_swaps"
  local device_list
  device_list=$(lsblk -nrpo NAME "$DISK") || return 1
  while IFS= read -r device; do
    [ -n "$device" ] || continue
    holders_dir="/sys/class/block/${device##*/}/holders"
    [ -d "$holders_dir" ] || continue
    holder=$(find "$holders_dir" -mindepth 1 -maxdepth 1 -print -quit 2>/dev/null) || return 1
    if [ -n "$holder" ]; then
      echo "ERROR: $device is in use by an active device ($(basename "$holder")); operation cancelled." >&2
      return 1
    fi
  done <<< "$device_list"
}

assert_disk_unused || exit 1

# G in sgdisk is GiB. The three system partitions allocate 817 GiB; the optional media partition uses the remaining space.
MIN_DISK_BYTES=$((818 * 1024 * 1024 * 1024))
if [ "$DISK_BYTES" -lt "$MIN_DISK_BYTES" ]; then
  printf 'ERROR: Disk capacity is insufficient (%s bytes); at least 818 GiB (%s bytes) is required.\n' \
    "$DISK_BYTES" "$MIN_DISK_BYTES" >&2
  exit 1
fi
printf 'Capacity check passed: at least 818 GiB. Verify the model and serial number yourself above.\n'

# NVMe partition names use p1/p2; SATA/SCSI partition names use sda1/sda2.
case "$DISK_REAL" in
  *[0-9]) PART_PREFIX="${DISK_REAL}p" ;;
  *)      PART_PREFIX="$DISK_REAL" ;;
esac

assert_exact_partition_count() {
  local count
  if ! count="$(lsblk -nrpo TYPE "$DISK_REAL" | awk '$1 == "part" { count++ } END { print count + 0 }')"; then
    echo "ERROR: Could not count partitions on $DISK_REAL." >&2
    return 1
  fi
  if [[ "$count" -ne "$EXPECTED_PARTITIONS" ]]; then
    printf 'ERROR: Expected exactly %s partitions on %s, found %s; refusing to continue.\n' "$EXPECTED_PARTITIONS" "$DISK_REAL" "$count" >&2
    return 1
  fi
}

assert_partition_on_target() {
  local part="$1" type parent parent_real mountpoints
  [ -b "$part" ] || { echo "ERROR: Expected partition device was not found: $part" >&2; return 1; }
  type=$(lsblk -dnro TYPE "$part") || return 1
  [ "$type" = "part" ] || { echo "ERROR: $part is not a partition (type: $type)." >&2; return 1; }
  parent=$(lsblk -dnro PKNAME "$part") || return 1
  [ -n "$parent" ] || { echo "ERROR: No parent-disk information is available for $part." >&2; return 1; }
  parent_real=$(readlink -f -- "/dev/$parent") || return 1
  [ "$parent_real" = "$DISK_REAL" ] || {
    echo "ERROR: $part does not belong to the selected target disk." >&2; return 1;
  }
  mountpoints=$(lsblk -nrpo MOUNTPOINTS "$part") || return 1
  if [[ "$mountpoints" =~ [^[:space:]] ]]; then
    echo "ERROR: $part is mounted; formatting cancelled." >&2; return 1
  fi
  local holders_dir holder active_swaps swap_dev backing_devices backing_dev part_real backing_real
  holders_dir="/sys/class/block/${part##*/}/holders"
  if [ -d "$holders_dir" ]; then
    holder=$(find "$holders_dir" -mindepth 1 -maxdepth 1 -print -quit 2>/dev/null) || return 1
    if [ -n "$holder" ]; then
      echo "ERROR: $part is in use by an active device ($(basename "$holder")); formatting cancelled." >&2
      return 1
    fi
  fi
  part_real=$(readlink -f -- "$part") || return 1
  active_swaps=$(sudo swapon --noheadings --raw --show=NAME) || return 1
  while IFS= read -r swap_dev; do
    [ -n "$swap_dev" ] || continue
    [ -b "$swap_dev" ] || continue
    backing_devices=$(lsblk --inverse --noheadings --raw --paths --output NAME "$swap_dev") || return 1
    while IFS= read -r backing_dev; do
      [ -n "$backing_dev" ] || continue
      backing_real=$(readlink -f -- "$backing_dev") || return 1
      if [ "$backing_real" = "$part_real" ]; then
        echo "ERROR: $part is active swap; formatting cancelled." >&2
        return 1
      fi
    done <<< "$backing_devices"
  done <<< "$active_swaps"
}
```
| Partition | Description |
|---|---|
| EFI | 1 GiB FAT32, mounted at `/boot` |
| SWAP | 16 GiB backing partition; NixOS applies random-key encryption at boot |
| LUKS | 800 GiB LUKS2 container with the Btrfs system |
| MEDIA (optional; default: yes) | Remaining disk space, ext4, mounted at `/mnt/media` |

Set `CREATE_MEDIA_PARTITION=no` in Step 3 only when you deliberately want to reserve the remaining space for another operating system or leave it unallocated. In that case, remove/comment the repository's `fileSystems."/mnt/media"` block from `nixos/hosts/nixos/configuration.nix` before installation (see Step 9).

---

# 💾 4. Create the partition table

> `G` in the `sgdisk` commands means GiB. EFI, swap, and the LUKS system volume use 817 GiB; when enabled, the fourth media partition consumes all remaining usable space.
> Even if the capacity and mounted-device checks pass, `sgdisk -Z` irreversibly removes the entire existing partition table. Verify the model and serial number one final time.

```bash
set -Eeuo pipefail
# The disk or its usage state may have changed since the first check; check again.
assert_disk_unused
printf '\nFINAL CHECK — the disk below will be repartitioned irreversibly:\n'
printf '  Device: %s\n  Model: %s\n  Serial: %s\n  Size: %s bytes\n' \
  "$DISK_REAL" "${DISK_MODEL:-unknown}" "${DISK_SERIAL:-unknown}" "$DISK_BYTES"
read -r -p "Type exactly 'WIPE $DISK_REAL': " WIPE_CONFIRMATION
if [ "$WIPE_CONFIRMATION" != "WIPE $DISK_REAL" ]; then
  echo "Cancelled; nothing was written to the disk." >&2
  exit 1
fi

sudo sgdisk -Z "$DISK_REAL"
sudo sgdisk -n 1:0:+1G   -t 1:ef00 -c 1:EFI  "$DISK_REAL"
sudo sgdisk -n 2:0:+16G  -t 2:8200 -c 2:SWAP "$DISK_REAL"
sudo sgdisk -n 3:0:+800G -t 3:8309 -c 3:LUKS "$DISK_REAL"
if [[ "$CREATE_MEDIA_PARTITION" == "yes" ]]; then
  sudo sgdisk -n 4:0:0 -t 4:8300 -c 4:MEDIA "$DISK_REAL"
fi
sudo partprobe "$DISK_REAL"
sudo udevadm settle

# Verify the expected partition count as well as each partition's identity and parent disk.
assert_disk_identity
assert_exact_partition_count
assert_partition_on_target "${PART_PREFIX}1"
assert_partition_on_target "${PART_PREFIX}2"
assert_partition_on_target "${PART_PREFIX}3"
if [[ "$CREATE_MEDIA_PARTITION" == "yes" ]]; then
  assert_partition_on_target "${PART_PREFIX}4"
fi
printf 'Partition table created; all selected partition devices were verified. Review the output before formatting.\n'
```
---

# 🔒 5. LUKS2 setup

```bash
set -Eeuo pipefail
assert_disk_unused
assert_partition_on_target "${PART_PREFIX}3"
if [ -e /dev/mapper/cryptroot ]; then
  echo "ERROR: /dev/mapper/cryptroot already exists; inspect it before closing or continuing." >&2
  exit 1
fi
printf "The LUKS2 header on %s will be overwritten; verify this is the new installation target before continuing.\n" "${PART_PREFIX}3"
read -r -p "Type exactly 'FORMAT LUKS ${PART_PREFIX}3' to confirm LUKS formatting: " LUKS_CONFIRMATION
if [ "$LUKS_CONFIRMATION" != "FORMAT LUKS ${PART_PREFIX}3" ]; then
  echo "Cancelled; LUKS was not formatted." >&2
  exit 1
fi
sudo cryptsetup luksFormat "${PART_PREFIX}3" --type luks2
sudo cryptsetup isLuks "${PART_PREFIX}3"
sudo cryptsetup open "${PART_PREFIX}3" cryptroot
sudo cryptsetup status cryptroot
```
---

# 💽 6. Create filesystems

```bash
set -Eeuo pipefail
assert_disk_identity
assert_partition_on_target "${PART_PREFIX}1"
assert_partition_on_target "${PART_PREFIX}2"
if [[ "$CREATE_MEDIA_PARTITION" == "yes" ]]; then
  assert_partition_on_target "${PART_PREFIX}4"
fi
sudo cryptsetup isLuks "${PART_PREFIX}3"
sudo cryptsetup status cryptroot >/dev/null
if [ -e /dev/mapper/cryptroot ] && [ -n "$(findmnt -rn -S /dev/mapper/cryptroot -o TARGET || true)" ]; then
  echo "ERROR: /dev/mapper/cryptroot is already mounted; formatting cancelled." >&2
  exit 1
fi
printf '\nWARNING: EFI, encrypted Btrfs, and (when enabled) ext4 media filesystems will be created. Existing contents on these partitions may be erased.\n'
read -r -p "Type exactly 'FORMAT $DISK_REAL': " FORMAT_CONFIRMATION
if [ "$FORMAT_CONFIRMATION" != "FORMAT $DISK_REAL" ]; then
  echo "Cancelled; filesystems were not created." >&2
  exit 1
fi
sudo mkfs.fat -F32 "${PART_PREFIX}1"
sudo mkfs.btrfs -L nixos /dev/mapper/cryptroot
if [[ "$CREATE_MEDIA_PARTITION" == "yes" ]]; then
  sudo mkfs.ext4 -L media "${PART_PREFIX}4"
fi
sudo blkid "${PART_PREFIX}1" "${PART_PREFIX}2" "${PART_PREFIX}3" /dev/mapper/cryptroot
if [[ "$CREATE_MEDIA_PARTITION" == "yes" ]]; then
  sudo blkid "${PART_PREFIX}4"
fi
```

> **Do not run `mkswap` on the raw swap partition.** The installed configuration
> uses `randomEncryption.enable = true;`: NixOS opens a temporary dm-crypt mapping
> with a fresh random key at boot and initializes swap on that encrypted mapping.
> The backing partition is selected by **PARTUUID**, because its filesystem UUID/label
> is not stable across activations. This is not a persistent LUKS volume and it must
> not be used for hibernation.
---

# 🌳 7. Create Btrfs subvolumes

```bash
sudo mount /dev/mapper/cryptroot /mnt

sudo btrfs subvolume create /mnt/@
sudo btrfs subvolume create /mnt/@home
sudo btrfs subvolume create /mnt/@nix
sudo btrfs subvolume create /mnt/@log
sudo btrfs subvolume create /mnt/@snapshots
# NOTE: @home/.snapshots cannot be created here because @home is not mounted yet.
# The subvolume required by services.snapper.configs.home (SUBVOLUME="/home")
# must be created after @home is mounted below (see Step 8).

sudo umount /mnt
```
---

# 📦 8. Mount filesystems

```bash
sudo mount -o subvol=@,noatime,compress=zstd:1,ssd,discard=async /dev/mapper/cryptroot /mnt

sudo mkdir -p /mnt/{boot,home,nix,var/log,.snapshots}

# Create this only AFTER mounting @home (below).

sudo mount -o subvol=@home,noatime,compress=zstd:1,ssd,discard=async /dev/mapper/cryptroot /mnt/home

# @home is mounted; create and mount the Home Snapper subvolume now.
sudo btrfs subvolume create /mnt/home/.snapshots
sudo mount -o subvol=@home/.snapshots,noatime,compress=zstd:1,ssd,discard=async /dev/mapper/cryptroot /mnt/home/.snapshots

sudo mount -o subvol=@nix,noatime,nodatacow,ssd,discard=async /dev/mapper/cryptroot /mnt/nix

sudo mount -o subvol=@log,noatime,ssd,discard=async /dev/mapper/cryptroot /mnt/var/log

sudo mount -o subvol=@snapshots,noatime,compress=zstd:1,ssd,discard=async /dev/mapper/cryptroot /mnt/.snapshots

sudo mount "${PART_PREFIX}1" /mnt/boot

# Do not swapon the raw backing partition in the Live ISO. The installed system
# creates and activates its random-key encrypted swap mapping during boot.

# Impermanence is not enabled in this configuration; no persistent-home directory is needed.
```
---

# 🧠 9. Set up the repository and generate machine hardware configuration

`nixos-generate-config` already creates `/mnt/etc/nixos/configuration.nix` and
`/mnt/etc/nixos/hardware-configuration.nix`, so cloning the repository directly into `/mnt/etc/nixos`
causes an “already exists and is not an empty directory” error. Clone it into a separate
directory first, copy the machine-specific `hardware-configuration.nix` into the clone,
and then replace the generated target configuration with the repository contents:

```bash
set -Eeuo pipefail
sudo nixos-generate-config --root /mnt

git clone https://github.com/kUmutUK/nixos-hyprland-vfio.git /tmp/repo
SOURCE_REVISION="$(git -C /tmp/repo rev-parse --verify HEAD)"
cp /mnt/etc/nixos/hardware-configuration.nix /tmp/repo/nixos/hosts/nixos/hardware-configuration.nix

# Keep the generated files as a unique backup before replacing the install tree.
TARGET_BACKUP="/mnt/etc/nixos-generated-backup-$(date +%Y%m%d-%H%M%S)"
if [ -e "$TARGET_BACKUP" ] || [ -L "$TARGET_BACKUP" ]; then
  echo "ERROR: Backup path already exists: $TARGET_BACKUP" >&2
  exit 1
fi
sudo mv /mnt/etc/nixos "$TARGET_BACKUP"
sudo mkdir -p /mnt/etc/nixos
# Copy repository contents but do not copy Git history into the target system configuration.
tar --exclude='./.git' -C /tmp/repo -cf - . | sudo tar --no-same-owner -C /mnt/etc/nixos -xf -
# The target flake is evaluated as a standalone source (the .git parent is
# deliberately omitted), so include its embedded script sources under flake root.
sudo install -d -m 0755 /mnt/etc/nixos/nixos/scripts
sudo cp -a /tmp/repo/scripts/. /mnt/etc/nixos/nixos/scripts/
# Pin post-reboot VM tooling to the checkout used for this installation.
printf '%s\n' "$SOURCE_REVISION" | sudo tee /mnt/etc/nixos/.source-revision >/dev/null
sudo chmod 0644 /mnt/etc/nixos/.source-revision
```

**Directory placement:** `/mnt/etc/nixos/nixos/` is the active flake root
(`flake.nix`, `flake.lock`, `hosts/`, and the copied `scripts/`). The
full-repository copy also leaves the checkout's top-level `scripts/` at
`/mnt/etc/nixos/scripts/`; that copy is distinct from the one under the
flake root. The VM templates remain at `/mnt/etc/nixos/vm-xml/` and are not
read during Nix evaluation. After reboot, VM helper commands use the verified
persistent checkout under `$REPO`, including `$REPO/scripts/` and
`$REPO/vm-xml/`.

**Configure the optional media mount before installing:**

- With `CREATE_MEDIA_PARTITION=yes`, read partition 4's ext4 UUID and replace only the `device` value in the `fileSystems."/mnt/media"` block of `/mnt/etc/nixos/nixos/hosts/nixos/configuration.nix`. The UUID in the repository is for the reference machine and is not reusable:

  ```bash
  MEDIA_UUID="$(sudo blkid -s UUID -o value "${PART_PREFIX}4")"
  printf 'Use this value: /dev/disk/by-uuid/%s' "$MEDIA_UUID"; echo
  sudoedit /mnt/etc/nixos/nixos/hosts/nixos/configuration.nix
  ```

  Keep `fsType = "ext4";`, `nofail`, and `noatime`. Set `device` to the exact `/dev/disk/by-uuid/...` value printed above.

- With `CREATE_MEDIA_PARTITION=no`, remove or comment out the entire `fileSystems."/mnt/media"` block. Do not leave the repository's reference UUID in the new installation.

> ℹ️ The clean-install commands also record the original Git commit in `/mnt/etc/nixos/.source-revision`. The post-reboot VM-preparation block checks out and verifies that exact revision and refuses a dirty or mismatched checkout, so the VM XML/helper cannot silently come from a newer `main` commit.
>
> ℹ️ The `hardware-configuration.nix` file was replaced by the version generated for
> **your own machine** by `nixos-generate-config`, using the `cp` command above, so its
> UUIDs should already be correct. You normally do not need to edit them manually; check
> them if the output of `lsblk -f` does not match what you expect.
>
> ⚠️ **Do not replace the UUIDs on the already-installed host.** The committed
> `nixos/hosts/nixos/hardware-configuration.nix` contains intentional host-specific Btrfs and LUKS
> identifiers. A filesystem UUID, a LUKS UUID, and a PARTUUID identify different layers;
> do not interchange them or copy them to another machine. Only regenerate this file for
> a different host or after a deliberate storage change, then verify the mapping with
> `lsblk -f`, `blkid`, and `findmnt`. See
> [UUID and machine-identity safeguards](docs/UUID-AND-MACHINE-IDENTITY.md).
>
> **Swap encryption:** the example configuration uses `randomEncryption.enable = true;`
> to encrypt the swap partition with a random key on each activation. Preserve your own
> swap device path in the `swapDevices` entry generated by `nixos-generate-config` and add
> `randomEncryption.enable = true;` to that same entry. Edit
> `sudoedit /mnt/etc/nixos/nixos/hosts/nixos/hardware-configuration.nix`. You may also set
> `priority = 10;`, as in the reference configuration; zram has priority 100 and is used
> first. Random-key swap encryption does not use a persistent LUKS key, so old swap
> contents cannot be decrypted after a reboot.
>
> The repository layout is preserved, so the flake is under `/mnt/etc/nixos/nixos`.
> The path before `#nixos` in the installation command must point to that directory
> (see the next step).

---

# 🔎 10. Verify UUIDs, mounts, and swap configuration

The generated `hardware-configuration.nix` copied in Step 9 belongs to this machine.
Inspect the identifiers created during this installation:

```bash
sudo blkid "${PART_PREFIX}1" "${PART_PREFIX}2" "${PART_PREFIX}3" /dev/mapper/cryptroot
if [[ "$CREATE_MEDIA_PARTITION" == "yes" ]]; then
  sudo blkid "${PART_PREFIX}4"
  printf 'Media filesystem UUID: '
  sudo blkid -s UUID -o value "${PART_PREFIX}4"
fi
printf 'Btrfs filesystem UUID: '
sudo blkid -s UUID -o value /dev/mapper/cryptroot
printf 'LUKS UUID: '
sudo cryptsetup luksUUID "${PART_PREFIX}3"
printf 'EFI filesystem UUID: '
sudo blkid -s UUID -o value "${PART_PREFIX}1"
printf 'Swap PARTUUID: '
sudo blkid -s PARTUUID -o value "${PART_PREFIX}2"

sudo findmnt -R /mnt -o TARGET,SOURCE,FSTYPE,OPTIONS
sudo grep -nE 'rootDev|fileSystems|device =|subvol|neededForBoot|swapDevices|randomEncryption|priority' \
  /mnt/etc/nixos/nixos/hosts/nixos/hardware-configuration.nix
sudo grep -n -A6 'fileSystems."/mnt/media"' /mnt/etc/nixos/nixos/hosts/nixos/configuration.nix
```

Verify the mappings in the generated hardware configuration and `nixos/hosts/nixos/configuration.nix`:

| Storage layer | Must match |
|---|---|
| Btrfs filesystem UUID | The `rootDev` value used by `/`, `/home`, `/nix`, `/var/log`, and both Snapper mounts |
| LUKS UUID | `boot.initrd.luks.devices."cryptroot".device` |
| EFI filesystem UUID | `fileSystems."/boot".device` |
| Swap PARTUUID | `swapDevices.*.device`, using `/dev/disk/by-partuuid/...` |
| Media filesystem UUID (when enabled) | `fileSystems."/mnt/media".device` in `nixos/hosts/nixos/configuration.nix`, using `/dev/disk/by-uuid/...` and partition 4's ext4 UUID |

When the media partition is enabled, `nixos/hosts/nixos/configuration.nix` must point
`fileSystems."/mnt/media".device` to the ext4 filesystem UUID read from
`${PART_PREFIX}4`; the UUID committed in the repository belongs to the reference
machine and must not be reused on a new disk. If the media partition is disabled,
remove/comment that entire mount block rather than keeping the reference UUID.

The `/home/.snapshots` entry must use subvolume `@home/.snapshots` and
`neededForBoot = true;`. The swap entry must keep
`randomEncryption.enable = true;` and use the swap **PARTUUID**, not a filesystem UUID
or label. The guide's historical UUID values are not reusable: do not run static
`sed` substitutions with another machine's identifiers. If a mapping is wrong,
edit the generated file deliberately and re-check it with `blkid`, `lsblk -f`,
and `findmnt` before proceeding.

---

# ⚠️ 11. Review personal settings

When `win10` is already registered, the documented XML helper uses the persistent `virsh dumpxml --inactive win10` definition and stops without writing if libvirt cannot be queried or exported. It saves recovery copies of the registered definition and any existing on-disk XML before synchronizing PCI addresses.

The manual path copies the `nixos/` directory as-is and does not prompt for machine-specific
values. Before installation, review these five settings in `nixos/hosts/nixos/host-settings.nix` (the `kumutuk.host` option defaults) and customize the ones
that do not match your setup. Some defaults (such as `monitorMode = "preferred"`) are
valid as-is; placeholder identity values and paths should be replaced where applicable:

| # | Setting | Default | What happens if it is wrong |
|---|---|---|---|
| 1 | `monitorMode` | `"preferred"` | Preferred mode by default. Set a fixed mode such as `"2560x1440@170"` when needed; the installer accepts only `preferred` or a width × height mode with an optional refresh rate. |
| 2 | `monitorOutput` | `"DP-3"` (reference host) | The exact output name used for the Hyprland monitor rule and optional `mpvpaper` wallpaper. The installer detects and asks for the target output; a manually empty value remains a catch-all and disables live wallpaper. |
| 3 | `gitName` | `"changeme"` | Commits are attributed to a placeholder name. |
| 4 | `gitEmail` | `"you@example.com"` | Commits are attributed to a placeholder email address. |
| 5 | `wallpaperVideo` | `~/Downloads/Sunless-Lost-from-Light-4K.mp4` | If the file is missing, `Unit.ConditionPathExists` prevents the service from starting. A login-time warning is shown only when `monitorOutput` is non-empty. |

Manual installation is recommended; fill in these values yourself. `install.sh` is optional
for advanced users migrating an existing NixOS system and carries additional risk because
it modifies system configuration and VM XML automatically:

```bash
# Find the monitor output name.
hyprctl monitors | grep -oPm1 '^Monitor \K\S+'
# Or read it from DRM.
for c in /sys/class/drm/card*-*; do
  [ "$(cat $c/status 2>/dev/null)" = connected ] && basename $c | sed 's/card[0-9]*-//'
done
```
Before installation, while the target system is mounted under `/mnt`, edit the option
defaults in `/mnt/etc/nixos/nixos/hosts/nixos/host-settings.nix` (the `kumutuk.host`
options; the values used to live in home.nix's `let` block). The following is an
**edited example** of a fully customized file — these are NOT the repository's shipped
defaults. The actual defaults are the five values in the table above (`"preferred"`,
`"DP-3"`, `"changeme"`, `"you@example.com"`, and the Sunless wallpaper path);
copy the shape below only to replace them with your own values:

```nix
    gitName = lib.mkOption {
      type = lib.types.str;
      default = "Your Name";                                # was "changeme"
    };
    monitorOutput = lib.mkOption {
      type = lib.types.str;
      default = "DP-1";                                     # was "DP-3"; exact output name from hyprctl monitors
    };
    monitorMode = lib.mkOption {
      type = lib.types.str;
      default = "2560x1440@170";                            # was "preferred"
    };
    wallpaperVideo = lib.mkOption {
      type = lib.types.str;
      default = "/home/localhost/Downloads/wallpaper.mp4";  # was ~/Downloads/Sunless-Lost-from-Light-4K.mp4
    };
```
> The Lua `hl.monitor` rule reads `monitorOutput` and `monitorMode` through the host
> module. An empty `monitorOutput` is a catch-all for manual setups and disables the
> `mpvpaper` live wallpaper. In `install.sh`, type `none` at the monitor prompt to store
> an empty value; pressing Enter keeps the detected output when one is available.
> Prefer an explicit name such as `DP-1` on a multi-monitor system. `home.nix` keeps
> fallback literals for standalone Home Manager use; deployed values come from
> `host-settings.nix`.

### Native Hyprland Lua configuration

Hyprland 0.55+ uses the Lua API. The config is declared inline in `nixos/hosts/nixos/home.nix` and
Home Manager writes it to `~/.config/hypr/hyprland.lua`; the greetd wrapper and
`HYPRLAND_CONFIG` both point to that exact file. There is no parallel `hyprland.conf`
source to drift out of sync. Old manually copied `.conf` files are not the active config.

Check this after installation:

```bash
echo "$HYPRLAND_CONFIG"   # /home/localhost/.config/hypr/hyprland.lua
hyprctl configversion
hyprctl monitors
```
The Lua configuration keeps the existing gaming rules, Turkish keyboard layout,
Waybar/notification startup, scratchpads, translation helpers, and optional `mpvpaper`
services. A real monitor name is used for the output rule; select `preferred` or a fixed
mode in `monitorMode`.
---

# 🔑 12. Set the installed user's password and optional SSH key

`configuration.nix` reads the `localhost` user's password from
`hashedPasswordFile = "/etc/nixos/hashedPassword"`. For a clean installation, create this
file **before installation** at the target system's root, i.e. `/mnt/etc/nixos/hashedPassword`.
Do not overwrite an existing file containing a valid hash. If the file is missing or empty,
the following commands create a new hash:

```bash
sudo install -d -m 755 /mnt/etc/nixos
if [ ! -s /mnt/etc/nixos/hashedPassword ]; then
  HASH=$(nix-shell -p whois --run 'mkpasswd --method yescrypt')
  printf '%s\n' "$HASH" | sudo tee /mnt/etc/nixos/hashedPassword >/dev/null
fi
sudo chown root:root /mnt/etc/nixos/hashedPassword
sudo chmod 600 /mnt/etc/nixos/hashedPassword
sudo test -s /mnt/etc/nixos/hashedPassword
password_meta=$(sudo stat -c '%U:%G:%a' /mnt/etc/nixos/hashedPassword)
[ "$password_meta" = "root:root:600" ] || { echo "hashedPassword must be root:root:600 (found: $password_meta)" >&2; exit 1; }
```
> `tee` alone can create a file with more permissive permissions, so do not skip the
> ownership and `0600` permission steps. `nix-shell -p whois` temporarily provides
> `mkpasswd`; the hash command prompts for the password interactively.
>
> The `localhost` password is for the Hyprland/tuigreet desktop session. The root password
> is separate and is used for console/emergency access; set it after installation succeeds
> (Step 15).

> 🔑 **SSH access (key-only by default):** the SSH server listens on TCP port 22 and the
> host firewall allows that port, but password and keyboard-interactive authentication are
> disabled. Before activating the configuration, add your own public key (never a private
> key) to `users.users.localhost.openssh.authorizedKeys.keys`, then verify
> `ssh localhost@<server-ip>` from a second device and a fresh session. Find the server address
> with `ip -br address`. `AllowUsers = [ "localhost" ]` restricts the login name, not the source
> IP; restrict port 22 at the network edge or with a host-firewall allow-list. Root SSH login
> is disabled and Fail2ban remains enabled. Keep physical console/recovery access until
> key-based login is confirmed.

To add the key before installation, edit the target configuration:

```bash
sudoedit /mnt/etc/nixos/nixos/hosts/nixos/configuration.nix
```

Replace the commented example inside `users.users.localhost.openssh.authorizedKeys.keys`
with the complete `ssh-ed25519 ...` public-key line. Never paste or commit the private
`id_ed25519` file. Check the resulting block:

```bash
grep -n -A4 'openssh.authorizedKeys.keys = \[' /mnt/etc/nixos/nixos/hosts/nixos/configuration.nix
```

---

# 📌 13. Preserve the repository's flake lock

Do **not** run `nix flake update` during a clean installation. The checkout's
`nixos/flake.lock` pins the exact input revisions expected by that source snapshot.
Inspect the locked CachyOS input without changing it:

```bash
cd /mnt/etc/nixos/nixos
grep -n -A9 '"cachyos-kernel"' flake.lock
nix flake metadata --json --no-update-lock-file . | jq -r '.locks.nodes["cachyos-kernel"].locked.rev'
```

Also verify that the two intentional Rust kernel symbols remain disabled in
the selected configuration. This is a read-only check; do not change the values
just to make the output match:

```bash
grep -n -A4 'structuredExtraConfig' /mnt/etc/nixos/nixos/hosts/nixos/configuration.nix
```

The block must include both `BLK_DEV_RUST_NULL = lib.kernel.no;` and
`CPUFREQ_DT_RUST = lib.kernel.no;`. If either is absent, stop and compare the
checked-out source revision rather than copying settings from an unrelated
configuration.

If the lock file was accidentally changed during setup, restore it from the exact
source commit recorded in Step 9, not from a SHA copied from an old message:

```bash
SOURCE_REVISION="$(cat /mnt/etc/nixos/.source-revision)"
git -C /tmp/repo show "$SOURCE_REVISION:nixos/flake.lock" |
  sudo tee /mnt/etc/nixos/nixos/flake.lock >/dev/null
```

> **Latest published release:** Use the live [GitHub latest-release page](https://github.com/kUmutUK/nixos-hyprland-vfio/releases/latest) as the version authority. Each immutable release records its exact tag, source commit, and source-archive digest; historical release provenance belongs in the corresponding `CHANGELOG.md` section.
>
> **Normal CI snapshot for the pre-repair main commit (9 December 2026):** base `main` was `1fb68b07617f59ecf356ba9af96debcd30e397c7`; Normal CI #2243 [run](https://github.com/kUmutUK/nixos-hyprland-vfio/actions/runs/48422828036) failed at the documentation-integrity regression on six stale lock-provenance assertions. The preceding installer, workflow, formatting, and VM XML checks passed. This documentation-only update corrects the recorded pins without relaxing the regression test; its resulting commit still needs its own passing Normal CI run.
>
> **Active Flake lock (10 December 2026, after weekly PR #90):** the current `nixos/flake.lock` resolves CachyOS source `b1a0c978e67b5f91f017e675e1c3a95745c439a0`, its nested `nixos-unstable-small` Nixpkgs package set `76e5f03029dfcfad3daca73b0818d87b838c54f1`, and root `nixos-unstable` Nixpkgs `f13cc2263db2091fb4650f8029eb334455cbde33`. The nested CachyOS package set is reached through `cachyos-kernel.inputs.nixpkgs`; the root package set is reached through `root.inputs.nixpkgs`. These are distinct input nodes and must not be interchanged. The same lock snapshot pins Serpantinum source `1becfd21ee50e81f3934cd9779059e1611ef5463`, its own nested Nixpkgs `c555305170f8bdcc9d420912c04cdf3d6d61d08c`, Ski `a8850097476bc3ccd6c93c734788a27809f283d0`, and shell wallpapers `6c9517d02470623fa98c742bfd9d3a305a24ecc1`; resolve those through the Serpantinum node and its inputs. The earlier EAC metadata observation of kernel/headers `7.3.5-2` was made against the previous CachyOS source pin `478b9f7d63f69c4db8a502626db02bd6c457cfbc`; it must not be assumed to describe the new source revision without rechecking upstream metadata. The local flake continues to select the tested official EAC kernel and headers `7.3.7-2` with fixed archive hashes. The root Nixpkgs `proton-ge-bin` package remains GE-Proton11-15.
>
> **Latest successful full-system build (6 December 2026):** Build #31 [run](https://github.com/kUmutUK/nixos-hyprland-vfio/actions/runs/47661158008) succeeded on exact source `7366043c7a00c62893834b5e2192ac497a7c4cf4`. It predates weekly PR #90 and therefore does not validate the newly refreshed CachyOS/root/nested Nixpkgs inputs recorded above. A fresh full-system build against the current lock remains required before release.
>
> **Historical Release #74 attestation boundary:** the release workflow accepted `TARGET_HOST_VALIDATED=true` and `VM_XML_VALIDATED=true` for exact v1.6.5 source `4d8f2fad6a6a058a9afd2d67c465749e54b0424d`. These are maintainer attestations; the supporting target-host and guest transcripts are not committed and cannot be independently reproduced from this repository.
>
> **Historical CI records:** v1.6.0 exact-tag Normal CI #1663 and re-published-source Normal CI #1683 remain historical. Consult the live [main-branch workflow history](https://github.com/kUmutUK/nixos-hyprland-vfio/actions/workflows/check.yml) for the current SHA and result.
>
> **Current full-system build boundary:** Build #31 passed on exact source `7366043c7a00c62893834b5e2192ac497a7c4cf4`, before weekly PR #90 advanced the active lock to CachyOS `b1a0c978e67b5f91f017e675e1c3a95745c439a0`, nested CachyOS Nixpkgs `76e5f03029dfcfad3daca73b0818d87b838c54f1`, and root Nixpkgs `f13cc2263db2091fb4650f8029eb334455cbde33`. It is not a build of the current lock or the current source. Normal CI #2243 on base `main` `1fb68b07617f59ecf356ba9af96debcd30e397c7` failed only the six documentation provenance assertions now corrected by this update; its replacement commit still needs a green CI result. Normal CI does not compile the full NixOS system, and neither build nor CI result substitutes for target-host installation/VM lifecycle validation. The current `vm-xml/win10.xml` also changed after Build #31 and remains subject to the separate VM XML release gate.
>
> **Reference-host EAC result (5 December 2026):** Fortnite launched successfully after the owner selected a generation-specific NixOS Type #1 entry for the official `7.3.7-2-cachyos-eac` kernel. The working command line contained both `iommu.passthrough=0` and `intel_iommu=on`. The old EAC UKI path reproduced the failure. This is a target-host observation, not an independent test or current-main full-system build; the stable `nixos-cachyos-eac.conf` entry and automatic legacy-UKI cleanup still require deployment/verification by a local rebuild. The daily SCX UKI intentionally remains the persistent default, so the EAC entry must be selected one-shot before each restart that should run Fortnite.
>
> **Release #54 target-host attestation:** the successful Release #54 log records `TARGET_HOST_VALIDATED=true` and confirms that the manual target-host attestation was accepted for exact re-published source `d845ccfb5dec3daf705b59bc29f2e5f14e4ee767`. The input asserts exact-source clean installation, host boot, Windows VM start/shutdown, GPU handback, and Hyprland recovery. The repository does not contain the underlying test transcript, so this is maintainer-attestation evidence, not an independently reproducible CI test. Historical audit comparison (superseded by subsequent main commits and releases): the baseline at that time was six commits and 15 changed paths after the original v1.6.0 tag; `install.sh` changed by 36 insertions and one deletion. The earlier Release #52 declaration covered only the `3c518e45` tag source and did not validate the x86-64-v3 preflight added later; Release #54's source scope includes that installer revision.
>
> **VM XML validation boundary:** Release #52's dispatch supplied `vm_xml_validated=true` while the XML was unchanged, so the workflow's separate changed-XML gate did not trigger. Release #54 supplied the same input with `vm-xml/win10.xml` changed between v1.5.9 and the re-published v1.6.0 (ICH9 PipeWire backend binding), so the changed-XML gate ran and accepted it as a maintainer attestation. Neither input is independent evidence of a new semantic-validation or guest-boot result. The installed NixOS `vdb` guest, guest networking, saved-state/managed-save restore, and exact-source booted-generation identity remain unverified in the retained technical record.
>
> **Historical Full-system Build #20:** [run](https://github.com/kUmutUK/nixos-hyprland-vfio/actions/runs/43653123079) succeeded on exact source `46d2b809e4fe9530dde58c85450b3544cf5d1ed0`. Build #21, Build #22, Build #25, and the later Build #26 above supersede it as subsequent full-system results. Build #20 and Build #21 used the 15 November input tuple: CachyOS source `c9620070e884d55c5b5566e3fd46611ee24c4d3b`, its nested `nixos-unstable-small` CachyOS Nixpkgs package set `82566dfe91ca5e12bc10b36272280628142f651d`, and root `nixos-unstable` Nixpkgs `d4f25a3e562008648d45bcf2d70bcc7422cad84e`; these are distinct inputs. Historical Build #19 used CachyOS `9df32f70be3550911f178b3ba9ad784996a4e80c`, nested Nixpkgs `4d6a01a11146f4691c0991682885ad9e4686e3ee`, and root Nixpkgs `f4a03c008967841f2a0b3cb7c436fc6fc31671f6`. The 19 November 2026 lock refresh (commit `2b7cfff`) advanced merged-main inputs to CachyOS `10e8df08ad828225575f448e6b49ae092132d9a8`, nested `nixos-unstable-small` Nixpkgs `d00708e733dc47417b440d7537b0349f1ee66e22`, and root `nixos-unstable` Nixpkgs `04906337b6d53e8bb0eaf0470ae9f070a4d4eb55`; Build #22 built the full system on those refreshed inputs. **Merged PR #30 lock (24 November 2026):** CachyOS `306480b9096055a06503167f975c027e244dd839`, nested `nixos-unstable-small` Nixpkgs package set `616ae05a769a23c143b19746b6a3b06366a9a28f`, and root `nixos-unstable` Nixpkgs `2786a2a72088ecf32aea5b3ec52099e6a7cff78f`. Build #25 validates the complete system/selected kernel on this merged lock at exact source `56ed16581bb45d22b4c24186fb00e0c6e11439de`; it does not cover current main's later changes.
>
> **Physical/functional validation boundary:** the 16 November owner-reported local build/ordinary VM start-shutdown has no recorded exact source SHA, derivation, or booted generation/kernel. Release #54's target-host attestation is for exact source `d845ccfb5dec3daf705b59bc29f2e5f14e4ee767` but has no supporting transcript committed here. Installed NixOS `vdb` guest boot/networking, saved-state/managed-save restore, and exact-source physical activation/boot remain separately qualified.
>
> **VM XML release gate:** `vm-xml/win10.xml` remains outside the automatic
> ancestor-build allowlist. When it differs from the previous stable tag, the
> Release workflow requires a separate `vm_xml_validated=true` manual-main
> attestation for libvirt/QEMU semantic validation and real Windows plus installed
> NixOS `vdb` guest boots. This is distinct from generic target-host attestation
> and does not make an untested VM path valid.
>
> **v1.4.7 release snapshot:** `c28250c34de4b4349023681305da99dee75aac9e`. Normal CI
> [#1299](https://github.com/kUmutUK/nixos-hyprland-vfio/actions/runs/42684408581)
> passed all 28 workflow-defined steps on that exact commit. The release snapshot is
> 23 commits ahead of Build #18 and includes runtime-affecting updates to
> `install.sh`, `nixos/hosts/nixos/configuration.nix`, `nixos/hosts/nixos/hardware-configuration.nix`, and
> `nixos/hosts/nixos/home.nix`. Release run
> [#23](https://github.com/kUmutUK/nixos-hyprland-vfio/actions/runs/42685329584)
> was accepted with the explicit `target_host_validated=true` maintainer attestation
> after the owner-reported clean install, boot, normal VM start/shutdown, GPU handback,
> and Hyprland recovery. The attestation does not mean a new full-system build ran
> on the v1.4.7 commit.
>
> **HDR setting:** the v1.4.7 Home Manager configuration sets
> `render.cm_auto_hdr = 0`, disabling automatic fullscreen HDR switching. The
> recorded installation/VM test does not separately validate HDR transitions or
> 10-bit output. Saved-state/managed-save restore remains unverified.
>
> **Previous reviewed source snapshot (historical):** normal CI [#1285](https://github.com/kUmutUK/nixos-hyprland-vfio/actions/runs/42625179836)
> passed on `f63250a4867105ea1e9e2724c0c47b5ae5e707cb`, before the v1.4.7 release
> snapshot.

>
> Do not replace a newer checkout's lock with a remembered revision; use the exact
> lock file from the commit you chose and read the current verification status in
> [README.md](README.md).

---

# ⚡ 14. Install NixOS

Because `flake.nix` is in the `nixos/` subdirectory rather than the repository root, the
path before `#nixos` must include that subdirectory:

```bash
# Use the project's public Cachix caches for the pinned kernel and dependencies.
# The public keys are passed explicitly; do not bypass flake-config review with --accept-flake-config.
# pipefail ensures a failed nixos-install is not hidden by a successful tee.
set -o pipefail
if ! sudo nixos-install --flake /mnt/etc/nixos/nixos#nixos \
    --option extra-experimental-features 'nix-command flakes' \
    --option extra-substituters 'https://kumutuk-nixos-hyprland-vfio.cachix.org https://nix-community.cachix.org' \
    --option extra-trusted-public-keys 'kumutuk-nixos-hyprland-vfio.cachix.org-1:wgWsd619A9+2Mj+iEDABPbnIB1YqJnVJWt2D7Bv9JTQ= nix-community.cachix.org-1:mB9FSh9qf2dCimDSUo8Zy7bkq5CX+/rkCWyvRCYg3Fs=' \
    2>&1 | tee /tmp/install.log; then
  echo "nixos-install failed; inspect the final errors in /tmp/install.log." >&2
  grep -nEi 'FAILED|error' /tmp/install.log | tail -n 20 || true
  exit 1
fi
```
After the installation command returns successfully, continue to Step 15. Do not reboot
until the installed system profile exists and the root password has been set.

> **Important:** The commands below that use `/etc/nixos/nixos` must be run on the installed
> system after the first reboot. Do not run them from the Live ISO; the target system is
> still mounted under `/mnt` there. To select a new kernel before the first installation,
> perform the equivalent update against `/mnt/etc/nixos/nixos` before running `nixos-install`.
>
> **Updating the kernel input:** `flake.nix` selects the primary kernel through
> `rtBoreLtoV3ScxTestKernelPackagesFor`, which derives from the
> `linux-cachyos-rt-bore-lto` kernel of the CachyOS upstream `release` input
> (overridden as `linux-cachyos-rt-bore-lto-scx-test`); the kernel version is not hard-coded.
> `flake.lock` records the resolved source revision for reproducibility. To move to a newer
> upstream revision, back up the current lock file, update only the CachyOS input, and review
> the resulting change:

> ```bash
> sudo cp /etc/nixos/nixos/flake.lock /tmp/flake.lock.before-cachyos-update
> sudo nix flake update --flake /etc/nixos/nixos cachyos-kernel
> sudo diff -u /tmp/flake.lock.before-cachyos-update /etc/nixos/nixos/flake.lock || test "$?" -eq 1
> ```
> The `diff` command returns `1` when the files differ and `2` on an error. If Nix asks to
> trust cache settings, inspect the URL and public key and accept them only if you trust
> them; do not use `--accept-flake-config` to bypass the review. The Fish `nup` shortcut
> performs the same targeted update from any directory and does not automatically accept
> settings. Do not switch the system until `dry-activate` succeeds.
> **The RT-Bore-LTO LTO variant is not published in the upstream binary cache.** The
> project Cachix workflow #6 successfully published the locked kernel's `out`, `modules`,
> and `dev` outputs on 25 November 2026. A cache hit can substitute those exact derivations;
> after a kernel input or derivation change, run the project's manual cache workflow again.
> If the matching outputs are absent or their signatures are not trusted, Nix may need to
> build the kernel locally. `overlays.pinned` selects the kernel package from the CachyOS
> flake's own locked nixpkgs input, which remains distinct from the root system flake's
> `nixpkgs` input.

**CS2 / LSFG-VK profile:** CS2 is intentionally excluded from the generated LSFG-VK v2 profiles so frame generation is not automatically applied to competitive play. The global low-latency layer remains enabled; its separate Source 2 frame-pacing caveat is below.

**CS2 / Source 2 low-latency note:** the [low_latency_layer v0.2.0 upstream release notes](https://github.com/Korthos-Software/low_latency_layer/releases/tag/v0.2.0) describe in-game FPS caps causing frame-pacing problems while the layer is enabled. Until the upstream issue is fixed, use `fps_max 0` in the CS2 console. External limiters such as MangoHud have not been reported to cause the same issue. If stuttering persists, compare frame times after disabling the layer only for CS2 with `DISABLE_LOW_LATENCY_LAYER=1 %command%` in Steam launch options.

**CS2 / Gamescope Steam launch options:** Use this complete line in CS2's Steam launch options on the reference host:

```bash
MANGOHUD_CONFIG=read_cfg,fps_limit=170 XKB_DEFAULT_LAYOUT=tr gamescope -f -w 1440 -h 1440 -W 2560 -H 1440 -S stretch --force-grab-cursor -- gamemoderun mangohud %command% +fps_max 0
```

It uses a 1440×1440 game surface stretched to a 2560×1440 output, Turkish Gamescope keyboard layout, fullscreen/cursor grab, GameMode, MangoHud, and an external 170 FPS cap. `+fps_max 0` keeps Source 2's in-game cap disabled for the low-latency-layer frame-pacing workaround above. The command does not choose the monitor refresh rate; set that separately.


**OBS Vulkan capture compatibility:** upstream `low_latency_layer` v0.2.0 also documents an incompatibility with the `obs_vkcapture` Vulkan layer. If capture or recording fails, test the game with `DISABLE_LOW_LATENCY_LAYER=1 %command%` and compare behavior.

**Optional Proton upscaler integration:** OptiScaler remains outside the NixOS and Home Manager package sets. The repository provides a manually invoked helper for verified, user-confirmed installation into one selected offline/single-player game directory. See [`docs/OPTISCALER.md`](docs/OPTISCALER.md) and [`docs/OPTISCALER-MANAGER.md`](docs/OPTISCALER-MANAGER.md); nothing is installed or enabled during NixOS installation.

---

> ⚠️ **VM preparation:** the XML and qcow2 files are prepared after installation on the first boot; see the post-install VM setup immediately after Step 15.

---

# 🔄 15. Set root password, reboot, and verify first boot

While the target system is still mounted under `/mnt`, confirm that the system profile
was created, then set the separate root password:

```bash
ls -l /mnt/nix/var/nix/profiles/system
sudo nixos-enter --root /mnt -c 'passwd root'
sudo reboot
```

Remove the Live ISO USB when the machine restarts. At the next boot, enter the LUKS2
passphrase, then sign in as `localhost` with the yescrypt password created in Step 12.

After logging in, run the first-boot checks:

```bash
uname -r
swapon --show
lsblk -o NAME,TYPE,FSTYPE,PKNAME,MOUNTPOINTS
systemctl --failed
findmnt -T /home/.snapshots -o TARGET,SOURCE,FSTYPE,OPTIONS
ls -ld /home/.snapshots
REPO="$HOME/nixos-hyprland-vfio"  # change if your checkout is elsewhere
python3 "$REPO/scripts/check-home-snapper-layout.py" /etc/nixos/nixos/hosts/nixos/hardware-configuration.nix
```

The kernel release should identify the CachyOS kernel. With random swap encryption,
`swapon --show` should list the encrypted mapper, not the raw swap partition. The
strict Home Snapper checker must pass: `/home` must be the `@home` Btrfs subvolume,
and `/home/.snapshots` must be its existing `@home/.snapshots` child. Review
any output from `systemctl --failed` before proceeding; an empty list is the expected
healthy result.

When the optional ext4 media partition was created, verify that it is mounted
before changing its ownership. Do not run `chown` against the unmounted directory
under the root filesystem:

```bash
if findmnt --mountpoint /mnt/media >/dev/null 2>&1; then
  sudo chown localhost:users /mnt/media
  ls -ld /mnt/media
else
  echo "/mnt/media is not mounted; check whether the optional media partition was configured."
fi
```

Skip this step when `CREATE_MEDIA_PARTITION=no`. Also verify IOMMU/AMD-Vi in
firmware and at runtime before using VFIO.

---

## Optional Secure Boot and EAC direct-kernel boot — after the first successful boot

This stage is optional. The clean-install path deliberately installs and boots
NixOS with firmware Secure Boot **disabled** first. During the initial
`nixos-install`, the host does not yet have its own sbctl DB key pair. The
post-install hook therefore installs the CachyOS-signed systemd-boot, prints a
warning that the local keys are missing, and skips the daily UKI and EAC
direct-boot assets. This is expected: the first boot uses a normal NixOS
Type #1 generation entry. Do not enable Secure Boot at this stage.

After the installed system has booted successfully, complete the one-time
firmware-key setup below. The next `nixos-rebuild switch` installs and signs
the daily SCX UKI, then verifies and installs the original CachyOS-signed EAC
kernel with its matching NixOS initrd and dedicated Type #1 boot entry. The
EAC kernel is **not** wrapped in a UKI and is never re-signed by sbctl.

For the full explanation of the EAC certificate, ASUS enrollment behavior,
signature checks, and the distinction between firmware Secure Boot and Epic
EAC acceptance, see [EAC RT-Bore-LTO](docs/EAC-RT-BORE-LTO.md).

### A. Back up before changing firmware keys

Use an external drive that is encrypted or otherwise stored securely. Back up
the complete ESP and export the current firmware Secure Boot variables
(`PK`, `KEK`, `db`, and `dbx`) before clearing any keys. On the reference
ASUS firmware, **Secure Boot → Key Management → Save all Secure Boot
variables** exports those variables to removable media. BIOS labels and
export behavior vary; verify that the exported files exist and are non-empty
before continuing.

Back up the mounted ESP from the installed system. Change
`BACKUP_MOUNT` to the actual mount point of your external backup drive:

```bash
BACKUP_MOUNT="/run/media/$USER/SECURE_BACKUP" # CHANGE THIS
mountpoint -q "$BACKUP_MOUNT" || {
  echo "ERROR: mount the external backup drive at $BACKUP_MOUNT first." >&2
  exit 1
}
sudo install -d -m 0700 "$BACKUP_MOUNT/esp"
sudo cp -a /boot/. "$BACKUP_MOUNT/esp/"
sudo test -s "$BACKUP_MOUNT/esp/EFI/SYSTEMD/SYSTEMD-BOOTX64.EFI"
```

Do not save firmware exports or private signing keys only on the ESP that
you are about to modify. Keep the backups disconnected when not in use.

### B. Enter Setup Mode and create the local signing keys

1. Reboot into UEFI Setup. Leave Secure Boot verification disabled.
2. Confirm the ESP and all four firmware-variable backups from section A are
   available on the external drive.
3. On the reference ASUS board, use **Secure Boot → Key Management →
   Clear Secure Boot Keys** to enter Setup Mode. Do not choose **Restore
   Factory Keys / Install Default Keys** after this step. Clearing the
   firmware keys changes the Secure Boot trust database; it does not format
   the NixOS disk, but it replaces the factory trust configuration.
4. Boot the installed NixOS again with Secure Boot still disabled. Confirm
   that the public CachyOS EAC CA was installed by the first system
   activation:

```bash
sudo test -s /etc/cachyos-eac/cachyos-eac-ca.der
sudo test -f /var/lib/sbctl/keys/custom/db/cachyos-eac-ca.der
sudo openssl x509 -inform DER \
  -in /etc/cachyos-eac/cachyos-eac-ca.der \
  -noout -subject -fingerprint -sha256
```

The custom CA must be a regular file in `/var/lib/sbctl/keys/custom/db/`;
the NixOS activation script copies it there for
`sbctl enroll-keys --custom`. If either file is missing, stop and inspect
the activation result instead of enrolling an incomplete key set.

Create the local sbctl hierarchy once. First inspect `sudo sbctl status`
and `/var/lib/sbctl/keys/`. If the local key set already exists, do not
recreate or overwrite it. On a fresh install with no existing local keys:

```bash
sudo sbctl create-keys
```

Back up the new private local keys to the encrypted external drive. Keep
this archive offline and private; never commit it, copy it into the Nix
store, or upload it to a public cache:

```bash
# Re-set this after the BIOS reboot; shell variables do not survive a reboot.
BACKUP_MOUNT="/run/media/$USER/SECURE_BACKUP" # CHANGE THIS to the mounted encrypted drive
mountpoint -q "$BACKUP_MOUNT" || {
  echo "ERROR: mount the external backup drive at $BACKUP_MOUNT first." >&2
  exit 1
}
sudo tar --numeric-owner -czf "$BACKUP_MOUNT/sbctl-keys.tar.gz" \
  -C /var/lib/sbctl keys
sudo chmod 0600 "$BACKUP_MOUNT/sbctl-keys.tar.gz"
sudo test -s "$BACKUP_MOUNT/sbctl-keys.tar.gz"
```

### C. Enroll the keys and let NixOS install the boot paths

Enroll the local owner keys, Microsoft certificates, and the CachyOS EAC
public CA:

```bash
sudo sbctl enroll-keys --microsoft --custom
sudo sbctl list-enrolled-keys
sudo sbctl status
```

Reboot once after enrollment so the firmware can leave Setup Mode, then
confirm the keys remained enrolled while Secure Boot verification is still
disabled:

```bash
sudo reboot
# After logging in again:
sudo sbctl status
sudo sbctl list-enrolled-keys
```

**ASUS-specific rule:** do not add `--firmware-builtin` to this command.
The repository's tested ASUS procedure uses exactly
`sbctl enroll-keys --microsoft --custom`; adding the firmware-builtin
certificates can create duplicates on affected ASUS/Gigabyte firmware.
After enrollment, verify that Setup Mode is disabled, Microsoft and custom
keys are present, and **CachyOS EAC CA** appears under the firmware `db`
list. Keep Secure Boot verification disabled for the next rebuild and
boot tests.

Now run the rebuild from the installed system:

```bash
sudo nixos-rebuild switch --flake /etc/nixos/nixos#nixos
```

The bootloader post-install hook detects the local DB key pair, then
automatically:

- installs and signs only the daily SCX UKI under `/boot/EFI/Linux/`;
- builds the EAC specialisation toplevel after the system generation exists,
  then copies its original CachyOS-signed kernel and matching NixOS initrd to
  `/boot/EFI/Linux/`;
- verifies the EAC kernel against the CachyOS EAC CA and checks its command
  line has `root=` plus every required EAC option;
- creates `/boot/loader/entries/nixos-cachyos-eac.conf` as a Type #1
  systemd-boot entry that directly loads the signed kernel and matching initrd;
- removes the old local-DB-signed EAC UKI from the sbctl database and ESP,
  then prunes only stale direct-kernel/initrd files owned by this integration;
- preserves the CachyOS-signed systemd-boot and locally signs its retained
  previous-loader recovery copy when required; and
- sets the daily SCX UKI as the persistent systemd-boot default.

The ESP is not encrypted. The EAC specialisation therefore rejects any
non-empty `boot.initrd.secrets` configuration instead of copying a secret
into the initrd stored there. The current host uses interactive LUKS unlocking
and does not configure `boot.initrd.secrets`.

### D. Verify signatures and test the daily UKI and EAC direct entry

First verify that the daily UKI chains to the local DB certificate, then
verify the original EAC kernel chains to the CachyOS EAC CA:

```bash
sudo sbverify --cert /var/lib/sbctl/keys/db/db.pem \
  /boot/EFI/Linux/nixos-cachyos-scx-test-*.efi

CA_PEM="$(mktemp)"
trap 'rm -f "$CA_PEM"' EXIT
sudo openssl x509 -inform DER \
  -in /etc/cachyos-eac/cachyos-eac-ca.der -out "$CA_PEM"
sudo sbverify --list /boot/EFI/Linux/nixos-cachyos-eac-7.3.7-2-vmlinuz
sudo sbverify --cert "$CA_PEM" \
  /boot/EFI/Linux/nixos-cachyos-eac-7.3.7-2-vmlinuz
sudo sbverify --cert "$CA_PEM" /boot/EFI/systemd/systemd-bootx64.efi
sudo sbverify --cert "$CA_PEM" /boot/EFI/BOOT/BOOTX64.EFI
sudo bootctl list
```

The EAC kernel must show exactly one signature issued by `CachyOS EAC CA`
and `Signature verification OK`. The daily UKI uses the local DB key; the
EAC kernel and CachyOS-signed systemd-boot use the CachyOS EAC CA. The
`bootctl list` output must show the daily SCX Type #2 UKI as the persistent
default and a separate Type #1 entry named `nixos-cachyos-eac.conf`.

Before enabling Secure Boot, test the daily UKI once while firmware Secure
Boot is still disabled. Copy the exact entry ID from `bootctl list`:

```bash
sudo bootctl set-oneshot nixos-cachyos-scx-test-7.3.7.efi
sudo reboot
```

After the daily system boots, verify `uname -r` reports
`7.3.7-cachyos-lto-scx-test`. Then select the EAC direct-kernel entry for
one boot:

```bash
sudo bootctl set-oneshot nixos-cachyos-eac.conf
sudo reboot
```

Verify `uname -r` reports `7.3.7-2-cachyos-eac` and inspect `cat /proc/cmdline` for both `iommu.passthrough=0` and `intel_iommu=on`. On the AMD reference host, `intel_iommu=on` is retained as an EAC command-line compatibility token; it does not enable AMD-Vi. Verify AMD-Vi independently through firmware settings, `dmesg`, and `/sys/kernel/iommu_groups`. The EAC entry loads the original CachyOS-signed kernel directly, not a locally signed UKI. These are one-shot selections; they do not replace the persistent daily default. The bootloader hook sets the daily SCX UKI as the persistent default on each successful rebuild.

The generation-specific SCX and EAC Type #1 entries share the `nixos` systemd-boot sort key and generation version. The newest generation therefore keeps its SCX entry directly followed by its own EAC specialisation. The EAC specialisation must inherit the parent sort key; assigning it a separate key would split it away from the matching SCX generation.

The one-shot selection is consumed by that boot. After the next restart the machine returns to the daily SCX default, by design. Select the EAC entry again before each reboot when the following session should run Fortnite. Do not select the legacy `nixos-cachyos-eac-7.3.7-2.efi` UKI; it is the old path that lacks the complete EAC command line. If the stable Type #1 entry is absent, the local rebuild that runs the post-install hook has not yet completed successfully. A generation-specific `(eac-cachyos-signed)` Type #1 entry may be used temporarily only after confirming its `options` line contains both required tokens.

### E. Enable Secure Boot and verify the running system

Only after both paths boot successfully and all relevant signatures pass,
enter UEFI Setup and enable signature enforcement. On the reference ASUS
board, select `Windows UEFI Mode` under Secure Boot. Keep the
custom-enrolled keys; do not restore factory keys or clear the key database
again.

After booting, verify:

```bash
sudo sbctl status
sudo bootctl status
uname -r
cat /sys/kernel/security/lockdown
```

Expected state: `Secure Boot: Enabled`, `Setup Mode: Disabled`, and
`Measured OS: yes`. The daily SCX session should report
`7.3.7-cachyos-lto-scx-test`; the EAC session should report
`7.3.7-2-cachyos-eac`. The EAC Type #1 entry is measured by the signed
systemd-boot boot chain; it is deliberately not presented as a UKI.

If either path fails to boot after enabling Secure Boot, use the persistent
daily SCX UKI or an existing NixOS generation entry to recover. Keep the
enrolled keys; do not restore factory keys as a troubleshooting shortcut.
The dedicated EAC Type #1 entry uses the copied vendor kernel and matching
initrd; legacy Type #1 generation entries remain recovery options.

This procedure validates the firmware boot chain only. It does not prove
that Epic accepts the CachyOS EAC CA as a well-known key or guarantee that
Fortnite/EAC will launch. See [EAC RT-Bore-LTO](docs/EAC-RT-BORE-LTO.md)
for that separate limitation.

---

## Next task after Step 15 — Register the VM with libvirt

The base NixOS installation is complete at this point. Register and prepare the Windows
VM only after the first successful boot.

> **Reference-host NixOS-only smoke-test alternative (11 November 2026):** the normal procedure below is for a real Windows vda plus optional NixOS vdb. A separate target-host smoke test used a derived win10 XML with Windows vda omitted because no Windows qcow2 was available. That temporary definition exists only to exercise the existing TARGET_VM="win10" VFIO hook while booting NixOS installation media; it replaces the registered win10 definition and must never be used over an existing/recoverable Windows VM. See [README: NixOS-only first-start smoke test when the Windows disk is unavailable](README.md#nixos-only-first-start-smoke-test-when-the-windows-disk-is-unavailable) for its scope, P4-backed qcow2 path, USB address caveat, successful checks, and remaining validation. It does not install NixOS or validate the normal Windows/NixOS dual-guest XML.


> **Correction (2026-10-04):** this step was missing from the earlier documentation. If it
> is skipped, the domain remains undefined; the `if [ "$GUEST" != "$TARGET_VM" ]; then exit 0`
> filter in `nixos/hosts/nixos/hooks/qemu` (`TARGET_VM="win10"`) never matches, so the GPU is **never**
> bound to `vfio-pci`. In other words, the VFIO flow does not run at all.
>
> **USB keyboard/mouse passthrough:** the checked-in Win10 template has two required USB devices using source `bus/device` addresses. On the reference host, `bus=1 device=2` is the Razer mouse (`1532:0098`) and `bus=1 device=3` is the Apple keyboard (`05ac:024f`). These host addresses can change after re-enumeration and are not portable to other machines. Verify each device with `lsusb -d 1532:0098`, `lsusb -d 05ac:024f`, and `lsusb -nn`; compare the resulting `Bus` and `Device` columns with the `<source><address bus='...' device='...'/></source>` entries before defining the VM.
> If either source address no longer points to the intended device, update the source template `$REPO/vm-xml/win10.xml` before creating a new deployed XML. If `/var/lib/libvirt/win10.xml` already exists, update the deployed definition instead; editing only the source template does not update an existing VM. Re-define the active file with `sudo virsh define /var/lib/libvirt/win10.xml` only while the VM is shut off. The current Win10 template has exactly two required USB hostdev entries and no optional entries. Any extra removable device must set `startupPolicy='optional'` on its `<source>` element so libvirt can skip it when absent. The experimental Win11 XML uses the two required VID/PID entries plus optional `12d1:107d` and `18d1:d00d` devices; it remains unbooted.
>
> **Other fixed VM parameters in the template:** the domain uses 6 vCPUs, 16,777,216 KiB
> (16 GiB) of memory, an emulated TPM 2.0 (`tpm-crb`) with an `emulator` backend, UEFI/OVMF
> firmware with secure-boot disabled, and KVM vendor hiding plus Hyper-V enlightenments for
> the Windows guest. The ICH9 sound device binds to the PipeWire backend targeting the
> reference host's ALC897 analog output (`alsa_output.pci-0000_0d_00.4.analog-stereo`); hosts
> with a different PipeWire sink name must edit the `<audio>` backend output before use.
> These values are set in `vm-xml/win10.xml` itself; this guide does not restate them, so
> review the template directly when adapting the VM to different hardware.
>
> **Emulated input devices:** `vm-xml/win10.xml` also declares an emulated PS/2 keyboard and mouse. These are separate from the USB host devices above. Removing USB `<hostdev>` blocks leaves the PS/2 definitions in the XML, but does not by itself prove that host input events reach the guest.
>
> **NixOS QEMU runtime path:** the template uses `/run/libvirt/nix-emulators/qemu-system-x86_64` for QEMU and `/run/libvirt/nix-ovmf/` for OVMF firmware. NixOS's [libvirtd module](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/virtualisation/libvirtd.nix) creates stable runtime symlinks for these files. Before defining or starting the VM, verify `test -x /run/libvirt/nix-emulators/qemu-system-x86_64` on the installed host. Adapt the XML if those runtime paths are not present in the target environment.

> **Check ISO prerequisites before defining or starting the VM.** The default XML expects
> `Win10_22H2_English_x64v1.iso` and `virtio-win-0.1.285.iso` under
> `/mnt/media/` in the checked-in reference-host template. The Windows primary disk (`vda`)
> points to `/var/lib/libvirt/images/win10new.qcow2`, which is also the canonical path the
> fresh-VM bootstrap creates for a genuinely new VM. Confirm that the disk path and both ISO
> paths match the deployed XML before defining the VM. The bootstrap does not download or
> copy the Windows/VirtIO ISO files into `/mnt/media`; place them there or deliberately edit
> the deployed XML's CD-ROM source paths.
> The Windows 11 template (`vm-xml/win11.xml`) follows the same rule with its own
> host-specific paths: `/mnt/media/win11.qcow2` and `/mnt/media/Win11_24H2_English_x64.iso`
> (create the disk with `qemu-img create` and download the ISO yourself; the bootstrap
> helper only manages the win10 default). The current QEMU hook explicitly refuses
> win11 prepare/restore, so do not define or start this template as a GPU-passthrough VM
> until per-guest hook state and the host recovery lifecycle are implemented and tested.
> The active Windows 10 XML defines five VirtIOFS tags: `host-share` (`/mnt/media/win-share`, read/write),
> `home-localhost` (`/home/localhost`, read/write), `etc-root` (`/etc`, read-only),
> `etc-nixos` (`/etc/nixos`, read/write), and `nix-store` (`/nix/store`, read-only).
> Windows 11 currently has only the read-only `host-share` entry and remains an
> unbooted template. The tmpfiles rule creates `/mnt/media/win-share` at boot when
> it is missing; the other host paths must already exist. The two writable Windows 10
> shares expose the home directory and NixOS checkout to the guest, so use them only
> with a trusted guest.
> A missing Windows or VirtIO ISO prevents the VM from starting or completing Windows setup. The third SATA CD-ROM (`sdd`) is intentionally an empty tray for optional NixOS installation media; it is not a required path until you insert an ISO. The command block below runs `scripts/check-vm-iso-paths.py` against the staged XML before creating a VM disk and before `virsh define`; it checks file-backed CD-ROM source paths and accepts the unused empty tray.
>
> Regression test: run `bash -n scripts/test-manual-vm-bootstrap.sh && bash scripts/test-manual-vm-bootstrap.sh` from the repository root. It exercises missing-ISO retry, failed/partial disk creation, orphan-disk refusal, safe rollback when another process creates the final XML path concurrently, and successful bootstrap using isolated temporary paths and mocked libvirt/qemu-img/mv commands.
>
```bash
# Run these commands after the first reboot, not from the live ISO.
# The /tmp/repo checkout used during installation was temporary; keep this one
# outside /etc/nixos so it survives reboots and remains separate from system config.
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

# Copy the exact GPU_PCI and GPU_AUDIO values from the deployed /etc/nixos/nixos/hosts/nixos/hooks/qemu.
# The helper generates a fresh UUID/MAC for a new XML and preserves an existing VM XML.
# ⚠️ UUID/MAC are persistent VM identity. Let the helper generate a new pair only for a genuinely new VM.
# For an existing win10 domain, it preserves the registered/on-disk identity and only syncs PCI addresses.
# Do not edit the deployed <uuid> or copy the template over the existing VM XML.
# See docs/UUID-AND-MACHINE-IDENTITY.md before cloning or changing VM identity.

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

# A registered domain is sourced from `virsh dumpxml --inactive` by the XML helper;
# an unregistered existing VM keeps its deployed XML. New VMs use disposable staging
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

# Validate file-backed CD-ROM sources before creating a disk or defining the VM.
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
sudo virsh list --all     # win10 should appear as "shut off"
```
### Optional NixOS guest installation on the same VM

The `win10` template now includes a separate optional VirtIO disk (`vdb`, `/var/lib/libvirt/images/nixos-test.qcow2`) and an initially empty SATA installer tray (`sdd`). This leaves the existing Windows disk (`vda`), UUID, UEFI NVRAM, USB devices, and VFIO PCI mappings intact. The NixOS disk is marked `startupPolicy="optional"`, so the Windows VM can still start before the second qcow2 file exists. After defining the VM, follow the [NixOS guest-disk and installer procedure in README](README.md#install-nixos-on-a-separate-guest-disk). During NixOS setup, select `/dev/vdb` only; never format the existing Windows `/dev/vda` disk. The VM exposes the passed-through RX 6700 XT to one guest OS at a time.

### Temporary display channel on first start (optional diagnostics)

The production XML uses `<video><model type="none"/></video>` and therefore provides no VNC
console. If you need to debug the first launch, run the following commands from the repository
root to generate a **separate copy of the deployed XML with synchronized PCI addresses**.
The main `/var/lib/libvirt/win10.xml` file is not modified:

```bash
sudo python3 scripts/prepare-vm-diagnostic.py \
  --input /var/lib/libvirt/win10.xml \
  --output /var/lib/libvirt/win10-diagnostic.xml
sudo virsh define /var/lib/libvirt/win10-diagnostic.xml
sudo systemd-run --unit=vmstart --collect /run/current-system/sw/bin/virsh start win10
```
The hook may terminate local graphical sessions on `seat0` without filtering by user, so do
not start the VM from a normal graphical shell. `systemd-run` creates a separate service
started by the system manager; this command does not target the SSH session. Check the result
and VNC display from another session:

```bash
sudo journalctl -u vmstart.service -b --no-pager
sudo virsh vncdisplay win10
```
VNC listens only on `127.0.0.1`. After testing, shut down the VM and restore the production
XML definition with `sudo virsh define /var/lib/libvirt/win10.xml`. This diagnostic setup is
only for startup troubleshooting; it is not a permanent gaming configuration.

> ⚠️ **PCI addresses (clean install):** if `install.sh` was not run, both the hook and VM XML
> use the repository defaults `0000:0b:00.0` / `0000:0b:00.1`. Verify with `lspci -Dnn` that
> these are the target GPU's display and audio functions. If they differ, update **both** files:
>
> - `/etc/nixos/nixos/hosts/nixos/hooks/qemu`: the `GPU_PCI` and `GPU_AUDIO` values near the top.
> - `$REPO/vm-xml/win10.xml` is the source template; keep it separate from the deployed VM XML.
>   Do not copy it over an existing VM. After updating the deployed hook, use the
>   `scripts/sync-vm-xml.py` command documented above to synchronize PCI addresses safely; it
>   backs up and preserves an existing deployed XML, and only writes to
>   `/var/lib/libvirt/win10.xml`.
>
> Run `python3 scripts/test-vm-xml.py` from the repository root for the repository template. To validate
> the installed VM definition against the deployed hook source, pass the actual file paths:
>
> ```bash
> python3 scripts/test-vm-xml.py \
>   --xml-path /var/lib/libvirt/win10.xml \
>   --hook-path /etc/nixos/nixos/hosts/nixos/hooks/qemu \
>   --allow-custom-usb-ids
> ```
>
> `--allow-custom-usb-ids` permits local vendor/product values when the XML uses VID/PID-based
> source addressing. The checked-in Win10 template uses numeric host `bus/device` source addresses;
> the experimental Win11 template uses VID/PID sources. Both templates require two USB hostdevs;
> Win11 additionally contains two optional VID/PID entries. Extra devices are accepted only when
> their `<source>` sets `startupPolicy='optional'`.
> The test compares PCI addresses and other XML invariants; it cannot prove that a PCI address
> identifies the correct physical device.
> `/etc/nixos/nixos/hosts/nixos/hooks/qemu` is the source hook, not necessarily the currently active generated
> libvirt hook. To compare against the hook output selected by the deployed NixOS flake, use:
>
> ```bash
> ACTIVE_HOOK="$(cd /etc/nixos/nixos && nix build --no-link --no-update-lock-file --print-out-paths .#nixosConfigurations.nixos.config.virtualisation.libvirtd.hooks.qemu.vfio)"
> python3 scripts/test-vm-xml.py \
>   --xml-path /var/lib/libvirt/win10.xml \
>   --hook-path "$ACTIVE_HOOK" \
>   --allow-custom-usb-ids
> ```
>
> The path-override regression is covered by `python3 scripts/test-vm-xml-paths.py`. Then rebuild the hook with
> `sudo nixos-rebuild switch --flake /etc/nixos/nixos#nixos`. Finally, define the synchronized
> active file with `sudo virsh define /var/lib/libvirt/win10.xml`. Updating only the hook does not
> update the VM's PCI resources, and updating only an XML does not activate the new hook.

> ⚠️ The XML contains fixed disk and NVRAM paths. If they do not match your own files,
> `virsh start win10` fails because a disk or NVRAM file cannot be found.
>
> ⚠️ **Start the VM through a detached systemd unit.** The hook terminates local graphical
> sessions with `loginctl terminate-seat seat0`; it intentionally does not terminate SSH
> sessions. If a process is still using the GPU, the hook cancels the handoff and attempts
> rollback instead of continuing. Start it with:
>
> ```bash
> sudo systemd-run --unit=vmstart --collect /run/current-system/sw/bin/virsh start win10
> sudo journalctl -u vmstart.service -b --no-pager
> ```
> Keep a physical recovery TTY available and verify on real hardware that an SSH connection
> from a second device survives while the VM starts.
>
> **Verify the domain:** `sudo virsh dominfo win10` should show the name, UUID, and PCI host
> devices. Monitor the hook with `sudo journalctl -u libvirtd -f` and
> `sudo tail -f /var/log/libvirt/qemu/win10.log`.
>
> ⚠️ **Hook log:** `sudo cat /var/log/libvirt/vfio.log` records whether the GPU was bound to
> `vfio-pci`, its reset state, and (where available for Navi 2x) recovery steps.
>
> **Session scope:** the hook does not use `HOST_USER` or call `loginctl terminate-user`.
> `loginctl terminate-seat seat0` terminates local sessions on `seat0` without filtering by
> user, but it does not target SSH sessions. If a background process still holds the GPU,
> the GPU-use check safely aborts the handoff.
>
> This behavior cannot be changed by adding an environment variable: `virtualisation.libvirtd.hooks.qemu`
> entries are file paths, and this hook does not currently read a user-selection variable. To
> change the session scope, deliberately modify the session-management code in `nixos/hosts/nixos/hooks/qemu`,
> test it, and rebuild NixOS. The separate `VFIO_ALLOW_SUSPEND_RECOVERY` setting only enables an
> optional VFIO recovery path; it does not change user/seat selection.

### Historical hardware validation with the previous kernel — 16 October 2026

> **Historical scope:** the successful result recorded here applies to the previous standard BORE-LTO
> kernel. At the time of this 16 October entry, RT-Bore-LTO had not yet been validated.
>
> On 2026-10-16, the repository owner reported that the rebuild and standard BORE-LTO kernel build
> completed, the Windows VM started and shut down, and the host display/Hyprland session returned.
> The later RT-Bore-LTO result is recorded separately below; neither owner-reported result is an
> independent reproduction or a guarantee for other hardware.

### Historical target-system validation update — 23 October 2026 (superseded)

> The owner-reported RT-Bore-LTO ThinLTO build and ordinary VM lifecycle result recorded at this date
> is retained as historical evidence. The newer 3 November target-machine validation below is the
> current physical-hardware record.

### Target-system validation update — 3 November 2026 (historical; superseded by 9 November validation)

> On 3 November 2026, the project owner reported a successful NixOS rebuild with the then-current
> target configuration, successful local compilation of the selected RT-Bore-LTO ThinLTO kernel,
> a normal Windows 10 VM start and shutdown, and return of GPU/display control to the Hyprland host
> session. The CachyOS kernel input was locked to
> `755712deee259ef7efbfe9154038a270c3d75a87` at that validation point. This is owner-reported
> physical-hardware evidence, not independent reproduction or a guarantee for other hardware.
> It covers ordinary VM start/shutdown and host recovery; libvirt saved-state/managed-save restore
> remains unverified. Every newly selected upstream kernel revision still needs a local build and
> its boot and VM lifecycle revalidated before relying on it.



### Target-host validation — 9 November 2026 (owner-reported)

> The project owner reports that NixOS was installed from scratch on the reference hardware without issues. The **Windows 10 VFIO VM** started successfully and shut down normally; GPU control returned to the host and Hyprland resumed. This records the ordinary VM lifecycle only. A libvirt saved-state/managed-save restore, HDR transitions, 10-bit output, and display flicker were not separately validated. This does not validate `install.sh`; the recorded clean-install report does not establish that the helper was used.

---

# 🧠 After installation

## Update the system

```bash
sudo nixos-rebuild dry-activate --flake /etc/nixos/nixos#nixos
```
```bash
sudo nixos-rebuild switch --flake /etc/nixos/nixos#nixos
```
## Optional local WuWa translation model (`wuwa-gemma`, based on Aya Expanse 8B)

`wuwa-gemma` is a custom Ollama name created from `aya-expanse:8b`; it is not part of the
Gemma model family. The model service is not started automatically, so start it manually
before using WuWa OCR translation for the first time.

```bash
sudo systemctl start wuwa-gemma-init
sudo systemctl status wuwa-gemma-init --no-pager
```
After the service completes successfully and the `wuwa-gemma` model appears in Ollama,
start the OCR script. If the model is missing, the script now warns and exits.

## Reboot

```bash
sudo reboot
```
> ⚠️ Kernel parameters and initrd/VFIO module changes may require a reboot. A reboot alone
> does not prove that IOMMU is enabled. Check with `dmesg | grep -Ei "AMD-Vi|IOMMU"` and
> `/sys/kernel/iommu_groups/`; IOMMU/AMD-Vi must also be enabled in BIOS/UEFI. If the installer
> cannot resolve IOMMU groups for the GPU and its audio function, it stops before deploying
> configuration files. If unrelated devices share a group, inspect the group members and do
> not continue without explicitly acknowledging the risk. The hook running after `switch` does
> not by itself prove that IOMMU is active or that isolation is safe.

## Check logs

```bash
sudo journalctl -u libvirtd
```
```bash
cat ~/.local/share/hyprland/hyprland.log
```
---

# ⚠️ Important notes

- The display goes black during VFIO handoff; this is expected.
- Enter the correct GPU PCI ID.
- `nixos/hosts/nixos/configuration.nix` sets the default hostname to `nixos`; change it before activation if the target machine should use a different name.
- `hardware-configuration.nix` is machine-specific.
- **Home Snapper is boot-critical.** The shipped configuration requires `/home` to use Btrfs subvolume `@home` and `/home/.snapshots` to be its own Btrfs child subvolume `@home/.snapshots`. The target hardware configuration must mount that child with the same Btrfs device/UUID as `/home`, `fsType = "btrfs"`, and `neededForBoot = true`. A clean install creates and mounts it in Step 8. For an existing-system migration, do not run a build or activation until the mandatory **Home Snapper preflight** in [README.md, Path B](README.md) passes. If the path exists but is not a Btrfs subvolume, inspect its contents and mount state; do not delete or convert it automatically. The optional `install.sh` helper checks that `/home` is Btrfs and creates/verifies a missing subvolume only on Btrfs, but it does not replace review of machine-specific UUIDs. For a non-Btrfs `/home`, adapt both Home Snapper and the mount definition before deploying.
- UEFI is required.
- SSH key authentication is recommended.
- The LUKS passphrase is requested at boot.

---

# 💡 Note

By default, the fourth partition uses all remaining disk space for the ext4
`/mnt/media` volume. This matches the reference configuration. To reserve that
space for dual boot, another distribution, or test systems, set
`CREATE_MEDIA_PARTITION=no` in Step 3 and remove/comment the
`fileSystems."/mnt/media"` block from `nixos/hosts/nixos/configuration.nix` before building.

---

# 📄 License

MIT License
