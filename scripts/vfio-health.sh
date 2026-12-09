#!/usr/bin/env bash
# VFIO/VM health report: read-only checks over the IOMMU topology, the vfio
# hook log since the last VM release, the two passed-through PCI functions,
# and the Windows guest disk. Run it any time; it never writes anywhere
# except stdout/stderr and never touches the VM, its disk, or hook state.
#
# Exit status: 0 when no anomaly is found, 1 when at least one check flags an
# anomaly. Informational lines (skips, current driver state) never fail the
# run: the GPU functions legitimately sit on vfio-pci while the VM runs and
# on amdgpu/snd_hda_intel while the host owns them.
#
# Usage: scripts/vfio-health.sh
# Environment overrides (used by the regression test to fake a /sys tree):
#   VFIO_HEALTH_SYS_ROOT (default /sys)
#   VFIO_HEALTH_LOG      (default /var/log/libvirt/vfio.log)
#   VFIO_HEALTH_DISK      (optional override; otherwise resolved from inactive VM XML vda)
#   VFIO_HEALTH_VM_NAME   (default win10; qemu-img check requires state "shut off")
#   VFIO_HEALTH_GPU_PCI   (optional override; otherwise resolved from the deployed hook)
#   VFIO_HEALTH_GPU_AUDIO (optional override; otherwise resolved from the deployed hook)
set -euo pipefail

SYS_ROOT="${VFIO_HEALTH_SYS_ROOT:-/sys}"
VFIO_LOG="${VFIO_HEALTH_LOG:-/var/log/libvirt/vfio.log}"
HOOK_PATH="${VFIO_HEALTH_HOOK:-/var/lib/libvirt/hooks/qemu.d/vfio}"
VM_DISK="${VFIO_HEALTH_DISK:-}"
VM_NAME="${VFIO_HEALTH_VM_NAME:-win10}"
GPU_PCI="${VFIO_HEALTH_GPU_PCI:-}"
GPU_AUDIO="${VFIO_HEALTH_GPU_AUDIO:-}"

anomaly_count=0
report() {
  printf '%s\n' "$*"
}
warn() {
  printf 'ANOMALY: %s\n' "$*" >&2
  anomaly_count=$((anomaly_count + 1))
}

# Resolve the deployed hook's PCI addresses; fixed reference-host BDFs are not
# safe defaults on other machines. Explicit overrides remain available for tests.
if [ -z "$GPU_PCI" ] && [ -r "$HOOK_PATH" ]; then
  GPU_PCI="$(sed -n 's/^GPU_PCI="\([^"]*\)"$/\1/p' "$HOOK_PATH" | head -n 1)"
fi
if [ -z "$GPU_AUDIO" ] && [ -r "$HOOK_PATH" ]; then
  GPU_AUDIO="$(sed -n 's/^GPU_AUDIO="\([^"]*\)"$/\1/p' "$HOOK_PATH" | head -n 1)"
fi
if [[ ! "$GPU_PCI" =~ ^[[:xdigit:]]{4}:[[:xdigit:]]{2}:[[:xdigit:]]{2}\.[0-7]$ ]] ||
   [[ ! "$GPU_AUDIO" =~ ^[[:xdigit:]]{4}:[[:xdigit:]]{2}:[[:xdigit:]]{2}\.[0-7]$ ]] ||
   [[ "$GPU_PCI" == "$GPU_AUDIO" ]]; then
  warn "could not resolve two distinct GPU/audio PCI addresses from $HOOK_PATH; set VFIO_HEALTH_GPU_PCI and VFIO_HEALTH_GPU_AUDIO explicitly"
  GPU_PCI=""
  GPU_AUDIO=""
fi

# 1. IOMMU groups are resolved and both GPU functions belong to a group.
iommu_root="$SYS_ROOT/kernel/iommu_groups"
if [ -n "$GPU_PCI" ] && [ -n "$GPU_AUDIO" ]; then
  if [ -d "$iommu_root" ] && [ -n "$(ls -A "$iommu_root" 2>/dev/null)" ]; then
    group_total="$(find "$iommu_root" -mindepth 1 -maxdepth 1 -type d | wc -l)"
    report "IOMMU: $group_total groups resolved under $iommu_root"
    for device in "$GPU_PCI" "$GPU_AUDIO"; do
      group_link="$SYS_ROOT/bus/pci/devices/$device/iommu_group"
      if [ -e "$group_link" ]; then
        report "IOMMU: $device in group $(basename "$(readlink "$group_link")")"
      else
        warn "no IOMMU group resolved for $device"
      fi
    done
  else
    warn "no IOMMU groups under $iommu_root (IOMMU disabled or not initialized)"
  fi
fi

# 2. The hook log records no ERROR/CRITICAL line after the last VM release.
if [ -r "$VFIO_LOG" ]; then
  release_mark="restoring the GPU to the host"
  last_release_line="$(grep -n -F "$release_mark" "$VFIO_LOG" | tail -1 | cut -d: -f1 || true)"
  if [ -n "$last_release_line" ]; then
    report "hook log: last VM release record at line $last_release_line of $VFIO_LOG"
    problems="$(tail -n +"$((last_release_line + 1))" "$VFIO_LOG" | grep -E 'ERROR:|CRITICAL:' || true)"
    if [ -n "$problems" ]; then
      while IFS= read -r line; do
        warn "hook log since last release: $line"
      done <<< "$problems"
    else
      report "hook log: no ERROR/CRITICAL lines since the last release"
    fi
  else
    report "hook log: no VM release record yet in $VFIO_LOG (the VM has not run)"
  fi
else
  report "hook log: $VFIO_LOG not readable yet; skipped"
fi

# 3. Report the current driver of both functions; only an unbound function is
# an anomaly — vfio-pci (VM running) and the host drivers are both healthy.
if [ -n "$GPU_PCI" ] && [ -n "$GPU_AUDIO" ]; then
  for device in "$GPU_PCI" "$GPU_AUDIO"; do
    driver_link="$SYS_ROOT/bus/pci/devices/$device/driver"
    if [ -e "$driver_link" ]; then
      report "driver: $device -> $(basename "$(readlink "$driver_link")")"
    else
      warn "no driver bound to $device"
    fi
  done
fi

# 4. qemu-img check is safe only after libvirt confirms the guest is shut off.
# Never inspect a disk that QEMU may be writing. If the VM state is unknown,
# fail closed instead of assuming the image is idle.
if ! command -v virsh >/dev/null 2>&1; then
  warn "virsh unavailable; cannot confirm VM '$VM_NAME' state or resolve its disk"
elif ! vm_state="$(virsh domstate "$VM_NAME" 2>&1)"; then
  warn "could not determine VM '$VM_NAME' state; the disk check was skipped: $(printf '%s\n' "$vm_state" | tail -1)"
elif [ "$vm_state" != "shut off" ]; then
  report "disk: qemu-img check skipped because VM '$VM_NAME' state is '$vm_state'; shut down the VM before checking its disk"
else
  # Resolve the Windows vda source from libvirt XML unless VFIO_HEALTH_DISK was supplied.
  if [ -z "$VM_DISK" ]; then
    if ! command -v python3 >/dev/null 2>&1; then
      warn "python3 unavailable; cannot safely resolve the registered Windows vda disk path"
    elif ! domain_xml="$(virsh dumpxml --inactive "$VM_NAME" 2>&1)"; then
      warn "could not read the registered inactive XML for VM '$VM_NAME': $(printf '%s\n' "$domain_xml" | tail -1)"
    elif ! VM_DISK="$(printf '%s' "$domain_xml" | python3 -c '
import os
import sys
import xml.etree.ElementTree as ET

try:
    root = ET.fromstring(sys.stdin.read())
    disks = []
    for disk in root.findall("./devices/disk"):
        target = disk.find("target")
        if disk.get("device") == "disk" and target is not None and target.get("dev") == "vda":
            disks.append(disk)
    if root.tag != "domain" or len(disks) != 1:
        raise ValueError("expected exactly one Windows disk at target vda")
    source = disks[0].find("source")
    path = source.get("file") if source is not None else None
    if not path or not os.path.isabs(path):
        raise ValueError("Windows vda does not have an absolute file-backed source")
    sys.stdout.write(path)
except (ET.ParseError, OSError, ValueError) as error:
    print(error, file=sys.stderr)
    raise SystemExit(1)
' 2>&1)"; then
      warn "could not resolve the Windows vda disk from libvirt XML: $(printf '%s\n' "$VM_DISK" | tail -1)"
      VM_DISK=""
    fi
  fi

  if [ -z "$VM_DISK" ]; then
    :
  elif ! command -v qemu-img >/dev/null 2>&1; then
    warn "qemu-img unavailable; the shut-off VM disk could not be checked ($VM_DISK)"
  elif [ ! -f "$VM_DISK" ]; then
    warn "Windows VM disk image is missing or not a regular file: $VM_DISK"
  else
    check_output="$(qemu-img check "$VM_DISK" 2>&1)" \
      && report "disk: qemu-img check OK for $VM_DISK" \
      || warn "qemu-img check failed for $VM_DISK: $(printf '%s\n' "$check_output" | tail -1)"
  fi
fi
if [ "$anomaly_count" -gt 0 ]; then
  report "health: $anomaly_count anomaly(ies) found"
  exit 1
fi
report "health: no anomalies found"
