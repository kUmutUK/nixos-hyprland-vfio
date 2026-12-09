#!/usr/bin/env python3
"""Regression checks for current documentation, archive notes, and VM requirements."""

from pathlib import Path
from contextlib import redirect_stderr
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = (ROOT / "install.sh").read_text(encoding="utf-8")
INSTALLER_TEST = (ROOT / "scripts/test-installer-invariants.sh").read_text(encoding="utf-8")
INSTALLER_ROLLBACK_TEST = (ROOT / "scripts/test-installer-rollback.sh").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
DISCLAIMER = (ROOT / "DISCLAIMER.md").read_text(encoding="utf-8")
INSTALLATION = (ROOT / "INSTALLATION.md").read_text(encoding="utf-8")
CONTRIBUTING = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
MIGRATION_GUIDE = (ROOT / "docs/MIGRATION-GUIDE.md").read_text(encoding="utf-8")
GAMING_DOC = (ROOT / "docs/GAMING.md").read_text(encoding="utf-8")
PRE_COMMIT_CONFIG = (ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")
VFIO_HEALTH = (ROOT / "scripts/vfio-health.sh").read_text(encoding="utf-8")
VFIO_HEALTH_TEST = (ROOT / "scripts/test-vfio-health.sh").read_text(encoding="utf-8")
RELEASING = (ROOT / "RELEASING.md").read_text(encoding="utf-8")
RELEASE_WORKFLOW = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
CLIFF_CONFIG = (ROOT / ".git-cliff.toml").read_text(encoding="utf-8")
CHECK_WORKFLOW = (ROOT / ".github/workflows/check.yml").read_text(encoding="utf-8")
FULL_SYSTEM_WORKFLOW = (ROOT / ".github/workflows/full-system-build.yml").read_text(encoding="utf-8")
KERNEL_BUILD = (ROOT / ".github/workflows/kernel-build.yml").read_text(encoding="utf-8")
VFIO_HOOK = (ROOT / "nixos/hosts/nixos/hooks/qemu").read_text(encoding="utf-8")
VFIO_HOOK_TEST = (ROOT / "scripts/test-vfio-hook-driver-state.sh").read_text(encoding="utf-8")
AMD_GPU_WAYBAR = (ROOT / "scripts/waybar-amdgpu.sh").read_text(encoding="utf-8")
AMD_GPU_WAYBAR_TEST = (ROOT / "scripts/test-waybar-amdgpu.sh").read_text(encoding="utf-8")
HOST_PROFILE = (ROOT / "scripts/host-profile.sh").read_text(encoding="utf-8")
HOST_PROFILE_TEST = (ROOT / "scripts/test-host-profile.sh").read_text(encoding="utf-8")
BACKUP_VM = (ROOT / "scripts/backup-vm.sh").read_text(encoding="utf-8")
BACKUP_VM_TEST = (ROOT / "scripts/test-backup-vm.sh").read_text(encoding="utf-8")
AUTOMATED_VM_BACKUP = (ROOT / "scripts/automated-vm-backup.sh").read_text(encoding="utf-8")
AUTOMATED_VM_BACKUP_TEST = (ROOT / "scripts/test-automated-vm-backup.sh").read_text(encoding="utf-8")
BENCHMARK_CAPTURE = (ROOT / "scripts/benchmark-capture.sh").read_text(encoding="utf-8")
BENCHMARK_REPORT = (ROOT / "scripts/benchmark-report.py").read_text(encoding="utf-8")
BENCHMARK_REPORT_TEST = (ROOT / "scripts/test-benchmark-report.py").read_text(encoding="utf-8")
CHANGELOG = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
CONFIG = (ROOT / "nixos/hosts/nixos/configuration.nix").read_text(encoding="utf-8")
FLAKE = (ROOT / "nixos/flake.nix").read_text(encoding="utf-8")
FLAKE_LOCK = json.loads((ROOT / "nixos/flake.lock").read_text(encoding="utf-8"))
lock_nodes = FLAKE_LOCK.get("nodes", {})
cachyos_node = lock_nodes.get("cachyos-kernel", {})
cachyos_locked = cachyos_node.get("locked", {})
cachyos_revision = cachyos_locked.get("rev")

# Resolve each nixpkgs node from the input that owns it. The top-level
# nodes["nixpkgs"] entry belongs to cachyos-kernel, not to the root system.
root_inputs = lock_nodes.get("root", {}).get("inputs", {})
root_nixpkgs_node_name = root_inputs.get("nixpkgs")
cachyos_nixpkgs_node_name = cachyos_node.get("inputs", {}).get("nixpkgs")
if not isinstance(root_nixpkgs_node_name, str) or not isinstance(cachyos_nixpkgs_node_name, str):
    raise SystemExit("FAIL: root and CachyOS nixpkgs lock nodes must resolve to node names.")
root_nixpkgs_node = lock_nodes.get(root_nixpkgs_node_name, {})
cachyos_nixpkgs_node = lock_nodes.get(cachyos_nixpkgs_node_name, {})
root_nixpkgs_locked = root_nixpkgs_node.get("locked", {})
cachyos_nixpkgs_locked = cachyos_nixpkgs_node.get("locked", {})
root_nixpkgs_revision = root_nixpkgs_locked.get("rev")
cachyos_nixpkgs_revision = cachyos_nixpkgs_locked.get("rev")
root_nixpkgs_ref = root_nixpkgs_node.get("original", {}).get("ref")
cachyos_nixpkgs_ref = cachyos_nixpkgs_node.get("original", {}).get("ref")
HOME_NIX = (ROOT / "nixos/hosts/nixos/home.nix").read_text(encoding="utf-8")
HOST_SETTINGS = (ROOT / "nixos/hosts/nixos/host-settings.nix").read_text(encoding="utf-8")
HELIUM_PACKAGE = (ROOT / "nixos/helium.nix").read_text(encoding="utf-8")
HOST_TEMPLATE = (ROOT / "nixos/hosts/.template/configuration.nix").read_text(encoding="utf-8")
VM_XML_TEXT = (ROOT / "vm-xml/win10.xml").read_text(encoding="utf-8")
WIN11_VM_XML_TEXT = (ROOT / "vm-xml/win11.xml").read_text(encoding="utf-8")
UUID_DOC = (ROOT / "docs/UUID-AND-MACHINE-IDENTITY.md").read_text(encoding="utf-8")
UUID_GUIDE = (ROOT / "docs/UUID-AND-MACHINE-IDENTITY.md").read_text(encoding="utf-8")
OPTISCALER_DOC = (ROOT / "docs/OPTISCALER.md").read_text(encoding="utf-8")
OPTISCALER_MANAGER_DOC = (ROOT / "docs/OPTISCALER-MANAGER.md").read_text(encoding="utf-8")
OPTISCALER_MANAGER_SCRIPT = (ROOT / "scripts/optiscaler_manager.py").read_text(encoding="utf-8")
OPTISCALER_MANAGER_TEST = (ROOT / "scripts/test-optiscaler-manager.py").read_text(encoding="utf-8")
BTRFS_KERNEL_GUIDE = (ROOT / "docs/BTRFS-AND-KERNEL-MANAGEMENT.md").read_text(encoding="utf-8")
SERPANTINUM_DOC = (ROOT / "docs/SERPANTINUM.md").read_text(encoding="utf-8")
EAC_KERNEL_GUIDE = (ROOT / "docs/EAC-RT-BORE-LTO.md").read_text(encoding="utf-8")
CACHE_GUIDE = (ROOT / "docs/CACHIX-BINARY-CACHE.md").read_text(encoding="utf-8")
CACHE_WORKFLOW = (ROOT / ".github/workflows/cache.yml").read_text(encoding="utf-8")
MAIN_KERNEL_CACHE_WORKFLOW = (ROOT / ".github/workflows/cache-main-kernel.yml").read_text(encoding="utf-8")
KERNEL_MANAGER_SCRIPT = (ROOT / "nixos/kernel-manager.sh").read_text(encoding="utf-8")
KERNEL_MANAGER_PACKAGE = (ROOT / "nixos/kernel-manager.nix").read_text(encoding="utf-8")
KERNEL_MANAGER_GUI = (ROOT / "nixos/kernel-manager.cpp").read_text(encoding="utf-8")
VM_XML_SYNC = (ROOT / "scripts/sync-vm-xml.py").read_text(encoding="utf-8")
VM_XML_SYNC_TEST = (ROOT / "scripts/test-vm-xml-sync.py").read_text(encoding="utf-8")
MANUAL_VM_BOOTSTRAP_TEST = (ROOT / "scripts/test-manual-vm-bootstrap.sh").read_text(encoding="utf-8")
VM_XML_VALIDATOR = (ROOT / "scripts/test-vm-xml.py").read_text(encoding="utf-8")
VM_XML_STRUCTURE_TEST = (ROOT / "scripts/test-vm-xml-structure.py").read_text(encoding="utf-8")
SOURCE_ZIP_HELPER = (ROOT / "scripts/package-source-zip.sh").read_text(encoding="utf-8")
errors = []


def require(condition: bool, message: str) -> None:
    if not condition:
        errors.append(message)


def exit_on_errors(check_errors: list[str]) -> None:
    if check_errors:
        for message in check_errors:
            print(f"FAIL: {message}", file=sys.stderr)
        print(f"FAIL: {len(check_errors)} documentation integrity check(s) failed.", file=sys.stderr)
        raise SystemExit(1)
    print("OK: documentation integrity checks passed.")


def test_error_exit_contract() -> None:
    """Prove an accumulated assertion failure becomes a non-zero process exit."""
    captured = io.StringIO()
    try:
        with redirect_stderr(captured):
            exit_on_errors(["synthetic regression used by the error-exit self-test"])
    except SystemExit as exc:
        if exc.code != 1 or "synthetic regression" not in captured.getvalue():
            raise SystemExit("documentation integrity error-exit self-test failed")
    else:
        raise SystemExit("documentation integrity error-exit self-test accepted a synthetic failure")


def github_heading_anchors(markdown: str) -> set[str]:
    """Return the GitHub-style anchors generated by Markdown headings."""
    anchors: set[str] = set()
    occurrences: dict[str, int] = {}
    in_fence = False
    for line in markdown.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = re.match(r"^#{1,6}[ \t]+(.+?)\s*#*\s*$", line)
        if match is None:
            continue
        title = re.sub(r"`([^`]*)`", r"\1", match.group(1))
        base = re.sub(r"[^\w\- ]", "", title.lower(), flags=re.UNICODE)
        base = re.sub(r"\s+", "-", base.strip())
        if not base:
            continue
        occurrence = occurrences.get(base, 0)
        anchors.add(base if occurrence == 0 else f"{base}-{occurrence}")
        occurrences[base] = occurrence + 1
    return anchors


def extract_readme_contents_anchors(markdown: str) -> list[str] | None:
    """Extract fragment targets from the README's Contents section."""
    marker = re.search(r"(?m)^## Contents[ \t]*$", markdown)
    if marker is None:
        return None
    remainder = markdown[marker.end():]
    next_section = re.search(r"(?m)^## (?!#)", remainder)
    contents = remainder[:next_section.start()] if next_section else remainder
    return re.findall(r"(?m)^\s*-\s+\[[^\]]+\]\(#([^)]+)\)", contents)


def enclosing_h2_section(markdown: str, heading: str) -> str | None:
    """Return the nearest level-two section title containing a heading."""
    position = markdown.find(heading)
    if position < 0:
        return None
    parents = list(re.finditer(r"(?m)^##[ \t]+(.+?)[ \t]*$", markdown[:position]))
    return parents[-1].group(1) if parents else None


readme_contents_anchors = extract_readme_contents_anchors(README)
require(
    readme_contents_anchors is not None
    and bool(readme_contents_anchors)
    and all(anchor in github_heading_anchors(README) for anchor in readme_contents_anchors),
    "every README Contents link must match a generated GitHub heading anchor",
)


def extract_release_allowlists(
    releasing: str, workflow: str
) -> tuple[list[str], list[str]] | None:
    """Parse the documented and workflow release path lists exactly once."""
    marker = "**Editable-after-build allowlist (63 unique literal paths; must match the release workflow's editable case exactly):**"
    if marker not in releasing:
        return None
    documented_block = releasing.partition(marker)[2].partition("\n\n")[0]
    documented_paths = re.findall(r"`([^`]+)`", documented_block)
    workflow_match = re.search(
        r"(?m)^\s*(\S[^\n]*?\.github/workflows/release\.yml)\)\s*$",
        workflow,
    )
    if workflow_match is None:
        return None
    workflow_paths = workflow_match.group(1).strip().split("|")
    if not documented_paths or not workflow_paths or any(not item for item in workflow_paths):
        return None
    return documented_paths, workflow_paths





def test_release_manual_attestation_gate_behavior() -> None:
    """Exercise the exact post-build changed-path gate from release.yml."""
    match = re.search(
        r"(?ms)^          # BEGIN post-build change and manual host-attestation gate\n(?P<body>.*?)^          # END post-build change and manual host-attestation gate$",
        RELEASE_WORKFLOW,
    )
    require(
        match is not None,
        "release workflow must expose the exact post-build/attestation gate for regression testing",
    )
    if match is None:
        return

    with tempfile.TemporaryDirectory(prefix="release-manual-attestation-") as temporary:
        fixture = Path(temporary)

        def git(*args: str) -> str:
            result = subprocess.run(
                ["git", *args],
                cwd=fixture,
                check=True,
                capture_output=True,
                text=True,
            )
            return result.stdout.strip()

        git("init", "-q")
        git("config", "user.name", "Release Gate Regression")
        git("config", "user.email", "release-gate@example.invalid")
        (fixture / "README.md").write_text("baseline\n", encoding="utf-8")
        (fixture / "install.sh").write_text(
            "#!/usr/bin/env bash\necho baseline\n", encoding="utf-8"
        )
        git("add", "README.md", "install.sh")
        git("commit", "-q", "-m", "successful full-system build baseline")
        build_sha = git("rev-parse", "HEAD")

        def run_gate(sha: str, event: str, ref: str, attested: str) -> subprocess.CompletedProcess[str]:
            environment = os.environ.copy()
            environment.update({
                "build_sha": build_sha,
                "GITHUB_SHA": sha,
                "GITHUB_EVENT_NAME": event,
                "GITHUB_REF": ref,
                "TARGET_HOST_VALIDATED": attested,
            })
            return subprocess.run(
                ["bash", "-e", "-u", "-o", "pipefail", "-c", match.group("body")],
                cwd=fixture,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )

        (fixture / "install.sh").write_text(
            "#!/usr/bin/env bash\necho changed\n", encoding="utf-8"
        )
        git("add", "install.sh")
        git("commit", "-q", "-m", "change installer")
        installer_sha = git("rev-parse", "HEAD")

        # The checkbox must allow this path only on manual Release from main.
        accepted = run_gate(
            installer_sha, "workflow_dispatch", "refs/heads/main", "true"
        )
        require(
            accepted.returncode == 0
            and "including install.sh when changed" in accepted.stdout
            and "current source was clean-installed" in accepted.stdout,
            "manual main-branch host attestation must accept a post-build install.sh change",
        )

        rejected_without_attestation = run_gate(
            installer_sha, "workflow_dispatch", "refs/heads/main", "false"
        )
        require(
            rejected_without_attestation.returncode != 0
            and "Run a new full-system build" in (
                rejected_without_attestation.stdout
                + rejected_without_attestation.stderr
            ),
            "a post-build install.sh change must still require a new build when the checkbox is off",
        )

        rejected_tag_event = run_gate(
            installer_sha, "push", "refs/tags/v9.9.9", "true"
        )
        require(
            rejected_tag_event.returncode != 0
            and "Run a new full-system build" in (
                rejected_tag_event.stdout + rejected_tag_event.stderr
            ),
            "tag-triggered releases must not use the manual target-host attestation",
        )

        # A literal allowlisted documentation-only change needs no attestation.
        git("reset", "--hard", build_sha)
        (fixture / "README.md").write_text(
            "documentation-only change\n", encoding="utf-8"
        )
        git("add", "README.md")
        git("commit", "-q", "-m", "documentation-only change")
        documentation_sha = git("rev-parse", "HEAD")
        documentation_result = run_gate(
            documentation_sha, "workflow_dispatch", "refs/heads/main", "false"
        )
        require(
            documentation_result.returncode == 0
            and "::error::" not in documentation_result.stdout
            and "::error::" not in documentation_result.stderr,
            "an allowlisted documentation-only change must remain releasable without host attestation",
        )


test_release_manual_attestation_gate_behavior()

release_allowlists = extract_release_allowlists(RELEASING, RELEASE_WORKFLOW)
if release_allowlists is None:
    documented_release_path_list: list[str] = []
    workflow_release_path_list: list[str] = []
else:
    documented_release_path_list, workflow_release_path_list = release_allowlists
documented_release_paths = set(documented_release_path_list)
workflow_release_paths = set(workflow_release_path_list)
require(
    release_allowlists is not None
    and len(documented_release_path_list) == len(documented_release_paths)
    and len(workflow_release_path_list) == len(workflow_release_paths)
    and documented_release_paths == workflow_release_paths
    and len(workflow_release_paths) == 63,
    "RELEASING.md and release.yml must contain the same unique exhaustive 63-path editable allowlist",
)
require(
    "no wildcard rules or blanket exemptions" in RELEASING
    and "changed path matches the exact literal allowlist documented in RELEASING.md" in RELEASE_WORKFLOW,
    "release policy must state that documentation/CI labels do not grant blanket path exemptions",
)
require(
    "40-path" not in CHANGELOG
    and "scripts/test-release-workflow-python.py" in CHECK_WORKFLOW
    and "scripts/test-release-workflow-python.py" in RELEASING
    and "scripts/test-release-workflow-python.py" in RELEASE_WORKFLOW
    and "scripts/test-release-workflow-python.py" in CONTRIBUTING
    and "scripts/test-release-workflow-python.py" in README,
    "the changelog must avoid a stale fixed path count and the release Python syntax test must be wired into CI, contributor docs, and both allowlists",
)







# Keep current source-derived values and release attestations aligned with documentation.
hypridle_suspend_match = re.search(
    r"services\.hypridle\s*=\s*\{.*?timeout\s*=\s*(\d+)\s*;"
    r"\s*on-timeout\s*=\s*\"[^\n]*systemctl suspend",
    HOME_NIX,
    re.DOTALL,
)
require(
    hypridle_suspend_match is not None
    and int(hypridle_suspend_match.group(1)) == 3600
    and "requests suspend after 3600 seconds" in README,
    "README suspend timeout must match the systemctl suspend listener in home.nix",
)

zram_block_match = re.search(
    r"(?ms)^\s*zramSwap\s*=\s*\{(.*?)^\s*\};",
    CONFIG,
)
zram_algorithm_match = (
    re.search(r'(?m)^\s*algorithm\s*=\s*"([^"]+)"\s*;', zram_block_match.group(1))
    if zram_block_match else None
)
zram_priority_match = (
    re.search(r"(?m)^\s*priority\s*=\s*(\d+)\s*;", zram_block_match.group(1))
    if zram_block_match else None
)
zram_percent_match = (
    re.search(r"(?m)^\s*memoryPercent\s*=\s*(\d+)\s*;", zram_block_match.group(1))
    if zram_block_match else None
)
require(
    zram_algorithm_match is not None
    and zram_algorithm_match.group(1) == "lz4"
    and zram_priority_match is not None
    and zram_priority_match.group(1) == "100"
    and zram_percent_match is not None
    and zram_percent_match.group(1) == "100"
    and "memoryPercent = 100" in README
    and "does **not** reserve 32 GB" in README
    and "LZ4 is selected explicitly" in README
    and "module default is ZSTD" in README
    and "priority `100`" in README,
    "README must match configured 100%-RAM ZRAM capacity, LZ4, and priority-100 choices without implying eager RAM allocation",
)

performance_check = README.partition("### Verify the active performance configuration")[2].partition("\n## ")[0]
require(
    all(command in performance_check for command in (
        "uname -r", "swapon --show", "zramctl",
        "cat /sys/module/zswap/parameters/enabled",
        "systemctl is-active systemd-oomd",
        "cat /sys/kernel/sched_ext/state",
        "cat /sys/kernel/sched_ext/root/ops",
        "systemd-analyze", "systemd-analyze blame | head",
        "systemd-analyze critical-chain",
    ))
    and "read-only" in performance_check
    and "does not reserve 32 GB" in performance_check
    and "scxctl stop" in performance_check,
    "README must document read-only live checks for swap, ZSwap, oomd, sched_ext, and boot critical chain",
)
require(
    "Initial Linux performance-guide application — superseded intermediate state" in CHANGELOG
    and "superseded by the later Release workflow [#38]" in CHANGELOG,
    "Unreleased changelog must label superseded x86-64-v3 and v1.5.4 visibility observations as historical",
)
require(
    'nixpkgs.hostPlatform = system;' in FLAKE
    and 'arch = "x86-64-v3";' not in FLAKE
    and 'tune = "znver3"' not in FLAKE
    and 'processorOpt = "x86_64-v3"' in FLAKE
    and 'allowInsecurePredicate = _: true;' not in FLAKE
    and "NixOS userland stays on the generic `x86_64-linux` host-platform baseline" in README
    and 'applied **only to the CachyOS RT-Bore-LTO kernel**' in README
    and "config.default_sched = config.kumutuk.host.schedScheduler;" in CONFIG
    and "schedScheduler = lib.mkOption" in HOST_SETTINGS
    and 'default = "scx_bpfland";' in HOST_SETTINGS
    and "enableRootSlice = true;" in CONFIG
    and "enableUserSlices = true;" in CONFIG
    and '"zswap.enabled=0"' in CONFIG
    and '"vm.swappiness" =' not in CONFIG
    and "systemd.services.NetworkManager-wait-online.enable = false;" in CONFIG,
    "NixOS performance configuration must limit x86-64-v3 to the kernel while retaining BPF-Land, oomd, no-ZSwap, default-swappiness, and local-boot choices from the guide",
)

vm_xml_root = ET.parse(ROOT / "vm-xml/win10.xml").getroot()
usb_hostdevs = [
    node for node in vm_xml_root.findall("./devices/hostdev")
    if node.get("type") == "usb"
]
usb_source_addresses = [node.find("./source/address") for node in usb_hostdevs]
require(
    ('profile name="default-v1"' in VM_XML_TEXT or "profile name='default-v1'" in VM_XML_TEXT)
    and "libvirt 10.10.0 or newer" in README
    and len(usb_hostdevs) == 2
    and all(node.find("address") is not None for node in usb_hostdevs)
    and all(address is not None and address.get("bus", "").isdigit() and address.get("device", "").isdigit() for address in usb_source_addresses)
    and "two required USB `hostdev` entries" in README
    and "guest-side USB port assignment" in README
    and "host bus/device" in README and "per-host" in README,
    "README must document the TPM profile floor and distinguish guest-side USB ports from per-host USB source addresses",
)
mpris_players = re.search(
    r"(?ms)^\s*mpris\s*=\s*\{\s*player\s*=\s*\[(?P<players>.*?)\]\s*;",
    HOME_NIX,
)
brave_watchdog = (
    HOME_NIX.partition('home.file.".local/bin/mpvpaper-watchdog" = {')[2]
    .partition("\n  };")[0]
)
require(
    mpris_players is not None
    and '"brave-origin"' in mpris_players.group("players")
    and 'MONITORED_CLASSES="brave-origin,helium"' in brave_watchdog
    and "is_gamemode_active()" in brave_watchdog
    and "com.feralinteractive.GameMode" in brave_watchdog
    and "if is_gamemode_active; then" in brave_watchdog
    and re.search(r"environment\.systemPackages\s*=\s*with pkgs;\s*\[(?s:.*?)\bbrave-origin\b", CONFIG) is not None
    and "This repository installs the `brave-origin` Nixpkgs package" in README
    and "GameMode behavior is unchanged" in README,
    "README and the repository-installed brave-origin package must agree while the watchdog retains independent GameMode handling",
)
require(
    'monitorOutput = hostCfg.monitorOutput or "DP-3";' in HOME_NIX
    and 'default = "DP-3";' in HOST_SETTINGS
    and '`monitorOutput` | `"DP-3"` (reference host)' in INSTALLATION,
    "INSTALLATION monitorOutput default must match the Home Manager reference configuration",
)
require(
    "Change wallpaperVideo in nixos/hosts/nixos/host-settings.nix" in HOME_NIX
    and "Set monitorOutput in nixos/hosts/nixos/host-settings.nix" in HOME_NIX,
    "Home Manager diagnostics must point to host-settings.nix, where the host-specific values are declared",
)
require(
    "x86_64_v3_missing_flags() {" in INSTALLER
    and "cpu-info-unreadable" in INSTALLER
    and "x86-64-v3 RT-Bore-LTO kernel" in INSTALLER
    and "x86_64_v3_missing_flags" in INSTALLER_TEST,
    "installer must fail closed when the CPU/OS cannot run the selected x86-64-v3 kernel",
)
require(
    "/var/lib/libvirt/images/win10new.qcow2" in VM_XML_TEXT
    and "/mnt/media/Win10_22H2_English_x64v1.iso" in VM_XML_TEXT
    and "/mnt/media/virtio-win-0.1.285.iso" in VM_XML_TEXT
    and "/var/lib/libvirt/images/win10new.qcow2" in INSTALLATION
    and "/mnt/media/" in INSTALLATION
    and "/var/lib/libvirt/images/win10new.qcow2" in INSTALLER
    and "/mnt/media/" in INSTALLER,
    "installation and installer guidance must distinguish host-specific VM template paths from the fresh-VM bootstrap disk path",
)
require(
    "c4e93db604904529654d3b1b8c53db0754ee3dd9" in CHANGELOG
    and "43935632624" in CHANGELOG
    and "43936167712" in CHANGELOG
    and "468,500 bytes" in CHANGELOG
    and "e1ea3edc75bd061b7460cf3c760ac7e5041b6407ce14f0a6f5c0cc37de0c8eed" in CHANGELOG,
    "CHANGELOG must retain historical v1.5.6 release, exact-commit CI, and source-archive provenance",
)

require(
    root_nixpkgs_node_name != cachyos_nixpkgs_node_name
    and root_nixpkgs_ref == "nixos-unstable"
    and cachyos_nixpkgs_ref == "nixos-unstable-small"
    and root_nixpkgs_revision != cachyos_nixpkgs_revision,
    "flake.lock must keep root nixos-unstable and CachyOS nested nixos-unstable-small as distinct inputs",
)
require(
    "nixos/flake.lock" in README
    and f"`{root_nixpkgs_revision}`" in CHANGELOG
    and f"`{cachyos_nixpkgs_revision}`" in CHANGELOG
    and "root Nixpkgs revision is" in CHANGELOG
    and "nested CachyOS Nixpkgs revision is" in CHANGELOG,
    "README/CHANGELOG must identify the active lock and distinguish root from CachyOS-nested Nixpkgs revisions",
)
require(
    f"`{cachyos_revision}`" in CONTRIBUTING
    and f"`{cachyos_nixpkgs_revision}`" in CONTRIBUTING
    and f"`{root_nixpkgs_revision}`" in CONTRIBUTING
    and "nested CachyOS Nixpkgs package set" in CONTRIBUTING
    and "9df32f70be3550911f178b3ba9ad784996a4e80c" in CONTRIBUTING
    and "same kernel input used by Build #18" not in CONTRIBUTING,
    "CONTRIBUTING must distinguish CachyOS, its nested Nixpkgs, root Nixpkgs, and historical build inputs",
)
require(
    f"`{cachyos_revision}`" in INSTALLATION
    and f"`{cachyos_nixpkgs_revision}`" in INSTALLATION
    and f"`{root_nixpkgs_revision}`" in INSTALLATION
    and "nested `nixos-unstable-small` Nixpkgs package set" in INSTALLATION
    and "Build #20" in INSTALLATION
    and "43653123079" in INSTALLATION
    and "`46d2b809e4fe9530dde58c85450b3544cf5d1ed0`" in INSTALLATION,
    "INSTALLATION must distinguish root/nested locked inputs and retain historical Build #20 provenance",
)
require(
    "f6689bcd5234f29a7cfcfc4151d161727b0658bc" in CHANGELOG
    and "445492077" in CHANGELOG
    and "43625112235" in CHANGELOG
    and "477,863 bytes" in CHANGELOG
    and "dca1f4ccd365df64d416a029f13ea821a58e4e05cf21a81c4d5bc3d2d65b5e6c" in CHANGELOG,
    "CHANGELOG must record the exact published v1.5.4 source/tag/release-asset provenance",
)

readme_top = "\n".join(README.splitlines()[:8])
require("NixOS · Hyprland · AMD GPU Passthrough (VFIO)" in readme_top, "README must identify the NixOS Hyprland VFIO project in its title")
require(
    "NixOS-only first-start smoke test when the Windows disk is unavailable" in README
    and "/mnt/media/nixos-test.qcow2" in README
    and "90 GiB virtual capacity" in README
    and "/mnt/media/nixos-minimal-26.05.iso" in README
    and "The original Windows source template remained unchanged" in README
    and "canonical dual-guest XML release gate stays open" in CHANGELOG,
    "README must preserve the scope and non-destructive boundary of the 11 November NixOS-only smoke test",
)
require(
    "immutable v1.5.0 source-archive snapshot" in CHANGELOG
    and "8818bd86dd55f8b456708902f16b01bf2052fbd8" in CHANGELOG
    and "The v1.5.0 asset will not be rewritten" in CHANGELOG,
    "CHANGELOG must distinguish the immutable v1.5.0 release ZIP from later main-branch documentation",
)
require(
    "VMXML-E-CDROM-SATA" in VM_XML_VALIDATOR
    and "VMXML-E-CDROM-SATA" in VM_XML_STRUCTURE_TEST,
    "VM XML structural tests must use a stable diagnostic code instead of English-message matching",
)
require(
    "A filesystem UUID, a PARTUUID, and a LUKS UUID are different identifiers." in UUID_GUIDE
    and "intentional, not placeholders" in UUID_GUIDE
    and "Do not edit, regenerate, swap, or replace the committed host identifiers" in UUID_GUIDE,
    "UUID guide must distinguish host storage identifiers and warn against casual changes",
)
require(
    "Genuinely new VM" in UUID_GUIDE
    and "Existing VM" in UUID_GUIDE
    and "keeps the existing UUID, MAC, disk path" in UUID_GUIDE
    and "Do not manually replace the UUID in an existing `win10` domain" in UUID_GUIDE,
    "UUID guide must distinguish fresh VM identity from preservation of an existing domain",
)
win10_template_root = ET.fromstring(VM_XML_TEXT)
win11_template_root = ET.fromstring(WIN11_VM_XML_TEXT)


def template_mac(root: ET.Element) -> str | None:
    for interface in root.findall("./devices/interface"):
        mac = interface.find("mac")
        if mac is not None and mac.get("address"):
            return mac.get("address")
    return None


require(
    "templates use distinct UUID, NVRAM, and MAC seeds." in UUID_GUIDE
    and template_mac(win10_template_root) is not None
    and template_mac(win11_template_root) is not None
    and template_mac(win10_template_root) != template_mac(win11_template_root),
    "public VM identity guide must match the distinct MAC seeds in both templates without publishing their values",
)
require(
    "fresh UUID/MAC for a new XML" in INSTALLATION
    and "preserves the registered/on-disk identity" in INSTALLATION,
    "installation guide must warn that VM identity is fresh only for a new domain and preserved for existing VMs",
)
require("- [License](#license)" in README and "## License" in README, "README contents must link to the License section")
require(".git-cliff.toml" in README and "RELEASING.md" in README and ".github/workflows/release.yml" in README, "README repository map must include the release configuration, guide, and workflow")
require("Normal CI must pass for the exact tagged commit" in README, "README must require successful CI for the exact tagged commit")
require("successful full NixOS system build must exist for that commit or an ancestor" in README, "README must describe the permitted ancestor full-system build")
require(
    "BLK_DEV_RUST_NULL = lib.kernel.no;" in CONFIG
    and "CPUFREQ_DT_RUST = lib.kernel.no;" in CONFIG,
    "the CachyOS RT-Bore-LTO workaround must keep both unused Rust modules out of the failing module-BTF path",
)
binder_module_block = re.search(r"(?ms)^  boot\.kernelModules = \[(.*?)^  \];", CONFIG)
require(
    binder_module_block is not None
    and '"binder_linux"' not in binder_module_block.group(1)
    and "# CONFIG_ANDROID_BINDER_IPC is not set" in CONFIG
    and "CONFIG_ANDROID_BINDER_IPC_RUST=y" in CONFIG
    and 'CONFIG_ANDROID_BINDER_DEVICES="binder,hwbinder,vndbinder"' in CONFIG
    and "built-in" in CONFIG
    and "Waydroid Binder on the pinned kernel" in BTRFS_KERNEL_GUIDE,
    "the pinned CachyOS Rust Binder driver must stay built in, documented, and absent from the legacy binder_linux module list",
)
require(
    isinstance(cachyos_revision, str) and re.fullmatch(r"[0-9a-f]{40}", cachyos_revision) is not None,
    "flake.lock must contain a full resolved CachyOS kernel revision",
)
require(
    isinstance(root_nixpkgs_revision, str) and re.fullmatch(r"[0-9a-f]{40}", root_nixpkgs_revision) is not None,
    "flake.lock must contain a full resolved root Nixpkgs revision",
)
historical_kernel_revision = "755712deee259ef7efbfe9154038a270c3d75a87"
kernel_limitations = README.split("## Known limitations", 1)[1].split("\n### ", 1)[0]
require(
    f"`{cachyos_revision}`" in kernel_limitations
    and f"`{root_nixpkgs_revision}`" in kernel_limitations
    and "Build #18" in kernel_limitations
    and "ancestor source commit" in kernel_limitations
    and "does not validate the current locked revision" in kernel_limitations
    and "derived x86-64-v3 kernel" in kernel_limitations
    and "exact kernel SHA booted for that test was not recorded" in kernel_limitations,
    "README must tie the active kernel note to flake.lock and distinguish the ancestor build from unrecorded target-host kernel identity",
)
historical_kernel_section = README.split(
    "### Target-system validation update — 2026-11-03 (historical)", 1
)[1].split("\n## Repository map", 1)[0]
require(
    cachyos_revision != historical_kernel_revision
    and f"`{historical_kernel_revision}`" in historical_kernel_section
    and "historical physical kernel test" in historical_kernel_section
    and "must not be attributed to the newer kernel revision" in historical_kernel_section,
    "README must keep the 3 November physical test tied to its historical SHA, not the current flake.lock revision",
)
require("scripts/test-vm-xml-structure.py" in CONTRIBUTING, "CONTRIBUTING validation commands must include the CI VM XML structure test")
require(
    "Expected exactly one lib.mkOption declaration" in INSTALLER
    and "len(blocks) != 1" in INSTALLER,
    "installer apply_var must reject ambiguous lib.mkOption declarations inside its atomic writer",
)
require(
    "Require target-host validation when install.sh changed since the previous stable release" in RELEASE_WORKFLOW
    and 'git diff --quiet "$PREVIOUS_TAG" "$GITHUB_SHA" -- install.sh' in RELEASE_WORKFLOW
    and "TARGET_HOST_VALIDATED" in RELEASE_WORKFLOW
    and "even when the changed installer was already present in the successful full-system-build ancestor" in RELEASING,
    "release must require exact-source host attestation for installer changes even when they predate the ancestor build",
)
eac_migration_sources = ("easyanticheat-eos-module.nix", "easyanticheat-eos-package.nix")
require(
    all(
        source in INSTALLER
        and f'"$NIXOS_FLAKE_DIR/{source}"' in INSTALLER
        for source in eac_migration_sources
    ),
    "installer must deploy, back up, and roll back both local EAC module/package source files",
)
require(
    'DOMAIN_LOCK_PATH="${BACKUP_VM_DOMAIN_LOCK_FILE:-/run/lock/vfio-win10-domain.lock}"' in BACKUP_VM
    and "flock -n 8" in BACKUP_VM
    and "acquire_vm_domain_lock" in VFIO_HOOK
    and "release_vm_domain_lock --force" in VFIO_HOOK
    and "systemd.services.vfio-win10-domain-lock" in CONFIG
    and "f /run/lock/vfio-win10-domain.lock 0660 root libvirtd -" in CONFIG
    and "BACKUP_VM_DOMAIN_LOCK_FILE" in CONFIG
    and "DOMAIN_LOCK_READY" in BACKUP_VM_TEST,
    "offline VM backups and the VFIO hook must hold the same exclusive lifecycle lock, with a regression test for backup rejection while the VM lock is held",
)
require(
    'MONITORED_CLASSES="brave-origin,helium"' in HOME_NIX
    and "Helium's Linux `helium` window class" in README
    and "Brave/Helium/GameMode watchdog" in SERPANTINUM_DOC,
    "the mpvpaper watchdog documentation and class filter must include Helium",
)
require(
    "locked upstream EAC metadata still reports `7.3.5-2`" in BTRFS_KERNEL_GUIDE
    and "local Flake deliberately overrides" in BTRFS_KERNEL_GUIDE
    and "7.3.7-2`" in BTRFS_KERNEL_GUIDE,
    "Btrfs/kernel management guide must distinguish the locked upstream EAC metadata from the local 7.3.7-2 override",
)
require(
    'SOURCE="${BACKUP_SOURCE_DISK:-}"' in AUTOMATED_VM_BACKUP
    and "BACKUP_SOURCE_DISK explicitly" in AUTOMATED_VM_BACKUP
    and "BACKUP_SOURCE_DISK must be an absolute path" in AUTOMATED_VM_BACKUP
    and "vmBackupSourceDisk must be a non-empty absolute path" in CONFIG,
    "automatic VM backup must reject an absent or relative source path without using a reference-host default",
)
host_backup_source = re.search(
    r'vmBackupSourceDisk\s*=\s*lib\.mkOption\s*\{\s*type\s*=\s*lib\.types\.str;\s*default\s*=\s*"([^"]*)";',
    HOST_SETTINGS,
)
require(
    host_backup_source is not None and host_backup_source.group(1) == "",
    "reference host must not silently default automatic VM backup to its private qcow2 source path",
)
require(
    'themes."Catppuccin Mocha".src = pkgs.fetchurl {' in HOME_NIX
    and "https://raw.githubusercontent.com/catppuccin/bat/6810349b28055dce54076712fc05fc68da4b8ec0/themes/Catppuccin%20Mocha.tmTheme" in HOME_NIX
    and 'hash = "sha256-OVVm8IzrMBuTa5HAd2kO+U9662UbEhVT8gHJnCvUqnc=";' in HOME_NIX
    and 'theme = "Catppuccin Mocha";' in HOME_NIX,
    "bat must provide its configured Catppuccin Mocha theme from a commit- and hash-pinned upstream file",
)
require(
    "U+F023" in HOME_NIX,
    "hyprlock's Nerd Font private-use lock glyph must be documented in the source",
)
require(
    "Hyprland 0.57 removed" in README and "repository therefore uses Lua" in README,
    "README must distinguish the temporary hyprlang compatibility period from the 0.57 .conf removal",
)
require(
    "apply_var updates only one mkOption default" in INSTALLER_TEST
    and "duplicate mkOption declarations" in INSTALLER_TEST
    and "optional assignment is absent" in INSTALLER_TEST
    and 'default = "DP-3";' in INSTALLER_TEST
    and "Exact Hyprland output name." in INSTALLER_TEST,
    "installer invariants must test a unique mkOption default, preserve its schema, and reject duplicate or missing Home Manager assignments",
)
require("domain is not None and domain != template_domain" in VM_XML_SYNC, "VM XML sync must reject a --domain name that differs from the template domain")
require("VM domain/template mismatch" in VM_XML_SYNC_TEST, "VM XML sync regressions must prove mismatched domain names fail without writing")
require("def snapshot_file_set" in OPTISCALER_MANAGER_SCRIPT and "def restore_file_set" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler must share snapshot/restore helpers for multi-file recovery")
require(".rollback-recovery-" in OPTISCALER_MANAGER_SCRIPT and ".remove-transaction-" in OPTISCALER_MANAGER_SCRIPT and "Preserve the recovery snapshot at" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler must retain named recovery snapshots when automatic restoration also fails")
require(all(name in OPTISCALER_MANAGER_TEST for name in (
    "test_rollback_copy_failure_restores_current_install",
    "test_rollback_state_write_failure_restores_current_install",
    "test_rollback_recovery_failure_keeps_manual_snapshot",
    "test_remove_recovery_failure_keeps_manual_snapshot",
    "test_original_backup_failure_preserves_previous_rollback_and_game",
    "test_per_game_operation_lock_rejects_concurrent_access_and_releases",
)), "OptiScaler tests must cover rollback and removal recovery failures")
require("scripts/test-vm-xml-structure.py" in CHECK_WORKFLOW, "CI must continue to run the VM XML structure regression test")
workflow_defined_step_count = len(re.findall(r"(?m)^      - (?:name|uses|run):", CHECK_WORKFLOW))
workflow_step_note = f"all {workflow_defined_step_count} workflow-defined steps"
require(
    "`nixos-unstable`" in INSTALLATION
    and "`nixos/flake.lock`" in INSTALLATION
    and '`system.stateVersion = "26.05"`' in INSTALLATION
    and "does not pin the installed packages to the 26.05 channel" in INSTALLATION,
    "installation guide must distinguish the Live ISO release, flake package channel, and stateVersion",
)
require(
    "CREATE_MEDIA_PARTITION=yes" in INSTALLATION
    and "CREATE_MEDIA_PARTITION=no" in INSTALLATION
    and 'sudo sgdisk -n 4:0:0 -t 4:8300 -c 4:MEDIA "$DISK_REAL"' in INSTALLATION
    and 'sudo mkfs.ext4 -L media "${PART_PREFIX}4"' in INSTALLATION
    and 'fileSystems."/mnt/media".device' in INSTALLATION
    and "MEDIA_UUID" in INSTALLATION
    and "Expected exactly %s partitions" in INSTALLATION
    and "ext4 `/mnt/media`" in README
    and "16 GiB swap" in README
    and "system partitions total 817 GiB" in README
    and "about 114.5 GiB for media" in README
    and "Use a disk with at least 818 GiB of total capacity" in README
    and "| `/dev/nvme0n1p2` | 16 GiB |" in INSTALLATION
    and "817 GiB system layout" in INSTALLATION
    and "at least 818 GiB" in INSTALLATION
    and "about 114.5 GiB" in INSTALLATION
    and "sudo sgdisk -n 2:0:+16G" in INSTALLATION
    and "when enabled, the media partition uses the remaining space" in README
    and "Use at least 810 GiB when creating the media partition" not in README
    and 'sudo blkid -s UUID -o value' in README
    and "fileSystems." in README
    and "/mnt/media" in README
    and "MEDIA_UUID=" in INSTALLER
    and "findmnt /mnt/media" in INSTALLER
    and 'fileSystems."/mnt/media"' in CONFIG,
    "installation, README, and migration helper must document the optional fourth ext4 media partition and its machine-specific UUID mapping",
)
require(
    "pkg install openssh" in INSTALLATION
    and "termux-wake-lock" in INSTALLATION
    and "termux-wake-unlock" in INSTALLATION
    and "battery optimization" in INSTALLATION.lower()
    and "nix-shell -p tmux" in INSTALLATION
    and "ssh-keygen -R LIVE-ISO-IP" in INSTALLATION,
    "installation guide must cover Android Termux SSH, wake-lock, battery optimization, host-key recovery, and server-side tmux",
)
require(
    "grep -n -A4 'structuredExtraConfig' /mnt/etc/nixos/nixos/hosts/nixos/configuration.nix" in INSTALLATION
    and "BLK_DEV_RUST_NULL = lib.kernel.no;" in CONFIG
    and "CPUFREQ_DT_RUST = lib.kernel.no;" in CONFIG,
    "installation guide must verify the two deliberate Rust kernel-symbol workarounds without changing them",
)
require(
    "set -o pipefail" in INSTALLATION
    and "extra-experimental-features 'nix-command flakes'" in INSTALLATION
    and "tee /tmp/install.log" in INSTALLATION
    and "grep -nEi 'FAILED|error' /tmp/install.log" in INSTALLATION
    and "set -Eeuo pipefail" in README
    and "tee /tmp/install.log" in README,
    "the installation command must preserve nixos-install's failure status and log its output",
)
require(
    "findmnt --mountpoint /mnt/media" in INSTALLATION
    and "chown localhost:users /mnt/media" in INSTALLATION
    and "CREATE_MEDIA_PARTITION=no" in INSTALLATION,
    "the first-boot guide must set media ownership only after confirming the optional mount exists",
)
require("grep -E '^v(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)$' |" in RELEASE_WORKFLOW, "release workflow must use a closed stable-semver regex when finding previous tags")
require("stable `vMAJOR.MINOR.PATCH` form" in RELEASING and "numeric components must not contain" in RELEASING, "release guide must document the strict stable tag format")
require(
    "previous-tag-to-HEAD" in RELEASING
    and "first release-note" in RELEASING
    and "already carries another stable version tag" in RELEASING,
    "release guide must explain version range, heading validation, and duplicate-commit tag protection",
)
cliff_tag_match = re.search(r'(?m)^tag_pattern = "([^"]+)"$', CLIFF_CONFIG)
release_tag_match = re.search(r'\[\[ ! "\$release_tag" =~ (.*?) \]\]', RELEASE_WORKFLOW)
previous_tag_match = re.search(r"grep -E '([^']+)' \|", RELEASE_WORKFLOW)
expected_stable_tag_pattern = r"^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$"
cliff_tag_pattern = (
    cliff_tag_match.group(1).replace("\\\\", "\\")
    if cliff_tag_match is not None
    else None
)
release_tag_pattern = release_tag_match.group(1) if release_tag_match else None
previous_tag_pattern = previous_tag_match.group(1) if previous_tag_match else None
require(
    cliff_tag_pattern == expected_stable_tag_pattern
    and release_tag_pattern == expected_stable_tag_pattern
    and previous_tag_pattern == expected_stable_tag_pattern,
    "git-cliff, release validation, and previous-tag selection must use the same strict vMAJOR.MINOR.PATCH pattern",
)
for valid_tag in ("v0.0.1", "v1.3.9", "v1.4.0", "v10.20.300"):
    require(
        re.fullmatch(expected_stable_tag_pattern, valid_tag) is not None,
        f"strict stable-semver pattern must accept {valid_tag}",
    )
for invalid_tag in ("1.4.0", "v01.4.0", "v1.04.0", "v1.4.00", "v1.4", "v1.4.0-rc.1", "v1.4.0+build.1"):
    require(
        re.fullmatch(expected_stable_tag_pattern, invalid_tag) is None,
        f"strict stable-semver pattern must reject {invalid_tag}",
    )

for step_name in ("Find previous version tag", "Generate release notes with git-cliff", "Use curated notes for the first tagged release", "Verify release notes", "Build and validate canonical source ZIP", "Create SHA-256 manifest", "Create annotated tag for manual releases", "Publish GitHub Release"):
    require(RELEASE_WORKFLOW.count(f"- name: {step_name}") == 1, f"release workflow must contain exactly one {step_name!r} step")
require("actionlint" in CHECK_WORKFLOW and "go run github.com/rhysd/actionlint/cmd/actionlint@v1.7.7" in CHECK_WORKFLOW, "normal CI must run the pinned actionlint validator")
require(
    "go run github.com/rhysd/actionlint/cmd/actionlint@v1.7.7" in CONTRIBUTING
    and "nixos/hooks/qemu" in CONTRIBUTING
    and "bash scripts/test-vfio-hook-driver-state.sh" in CONTRIBUTING
    and "luac -p" in CONTRIBUTING
    and "does not build the Nix-generated VFIO wrapper solely to lint it" in CONTRIBUTING
    and "ShellCheck of the source VFIO hook" in CONTRIBUTING
    and "ShellCheck of the Nix-generated VFIO hook" not in CHECK_WORKFLOW
    and "bash scripts/test-vfio-hook-driver-state.sh" in CHECK_WORKFLOW
    and "nixos/hooks/qemu" in CHECK_WORKFLOW,
    "CONTRIBUTING and CI must agree on source-hook ShellCheck and VFIO regression coverage without a generated-hook derivation build",
)
require(
    "format('{0}..{1} --tag {2} --strip header', steps.previous.outputs.tag, github.sha, steps.release.outputs.tag)" in RELEASE_WORKFLOW
    and "github.event_name == 'push' && '--current --strip header'" in RELEASE_WORKFLOW,
    "tag pushes must use git-cliff --current while manual releases use the explicit previous-tag..HEAD range and requested version",
)
require(
    'sudo cp -a -- "$src" "$BACKUP_DIR/$backup_name"' in INSTALLER,
    "installer backups must read root-owned deployment targets through sudo",
)
require(
    'python3 "$REPO/scripts/check-home-snapper-layout.py" "$TARGET_HW"' in README
    and '"$REPO_DIR/scripts/check-home-snapper-layout.py" "$hardware_config" --allow-missing-snapshots' in INSTALLER
    and "existing child `@home/.snapshots` subvolume" in README
    and "--allow-missing-snapshots" in INSTALLER,
    "manual migration must require the existing child subvolume while installer mode permits only a missing child for its later transaction create step",
)
require(
    "check-home-snapper-layout.py" in INSTALLATION and "check-home-snapper-layout.py" in README,
    "README and INSTALLATION must direct manual checks through the shared Home Snapper validator",
)
require(
    all(item in INSTALLER for item in (
        "trap 'exit 130' INT",
        "trap 'exit 143' TERM",
        "trap 'exit 129' HUP",
        "trap 'rollback_deployment \"$?\"' EXIT",
    )),
    "installer must convert INT/TERM/HUP to non-zero exits before EXIT rollback",
)
require(
    'git tag --points-at "$GITHUB_SHA"' in RELEASE_WORKFLOW
    and "already has stable release tag(s)" in RELEASE_WORKFLOW,
    "manual releases must refuse a commit that already has another stable version tag",
)
require(
    r'rf"^## {re.escape(release_tag)} - \d{{4}}-\d{{2}}-\d{{2}}$"' in RELEASE_WORKFLOW
    and "Release notes heading does not match" in RELEASE_WORKFLOW,
    "release workflow must preserve literal date quantifiers inside its raw f-string",
)
LATEST_RELEASES_URL = "https://github.com/kUmutUK/nixos-hyprland-vfio/releases/latest"
require(
    f"[GitHub Releases]({LATEST_RELEASES_URL})" in README
    and f"[GitHub Releases]({LATEST_RELEASES_URL})" in RELEASING,
    "README and release guide must use the stable GitHub latest-release URL instead of a copied version number",
)
require(
    "does not require a follow-up documentation" in RELEASING
    and "manual-dispatch input" in RELEASING,
    "release guide must preserve manual version selection while documenting the dynamic latest-release link",
)
require(
    "type 'none' to disable live wallpaper" in INSTALLER
    and "none|off|disabled)" in INSTALLER
    and "Monitor output name cannot be empty." not in INSTALLER
    and "type `none` at the monitor prompt" in INSTALLATION
    and 'default = "DP-1"' in INSTALLATION,
    "installer, Home Manager, and installation guide must agree on explicit live-wallpaper disablement",
)
v153_heading = CHANGELOG.find("## [v1.5.3] - 2026-11-12")
v152_heading = CHANGELOG.find("## [v1.5.2] - 2026-11-11")
v151_heading = CHANGELOG.find("## [v1.5.1] - 2026-11-11")
v150_heading = CHANGELOG.find("## [v1.5.0] - 2026-11-10")
v149_heading = CHANGELOG.find("## [v1.4.9] - 2026-11-10")
v148_heading = CHANGELOG.find("## [v1.4.8] - 2026-11-09")
v147_heading = CHANGELOG.find("## [v1.4.7] - 2026-11-09")
v146_heading = CHANGELOG.find("## [v1.4.6] - 2026-11-06")
v145_heading = CHANGELOG.find("## [v1.4.5] - 2026-11-05")
v144_heading = CHANGELOG.find("## [v1.4.4] - 2026-11-05")
v143_heading = CHANGELOG.find("## [v1.4.3] - 2026-11-05")
v142_heading = CHANGELOG.find("## [v1.4.2] - 2026-11-05")
v141_heading = CHANGELOG.find("## [v1.4.1] - 2026-11-04")
v140_heading = CHANGELOG.find("## [v1.4.0] - 2026-11-01")
require(
    v153_heading >= 0 and v152_heading > v153_heading and v151_heading > v152_heading
    and v150_heading > v151_heading and v149_heading > v150_heading
    and v148_heading > v149_heading and v147_heading > v148_heading
    and v146_heading > v147_heading and v145_heading > v146_heading
    and v144_heading > v145_heading and v143_heading > v144_heading
    and v142_heading > v143_heading and v141_heading > v142_heading
    and v140_heading > v141_heading,
    "CHANGELOG must include the v1.5.3 release and all v1.4.0-v1.4.6 headings newest-first",
)
require(
    "initial_tag" in CLIFF_CONFIG
    and "does not filter or hide earlier tags" in CLIFF_CONFIG
    and all(f"## [v1.4.{version}]" in CHANGELOG for version in range(0, 7)),
    "git-cliff fallback semantics and the missing v1.4.0-v1.4.6 release headings must remain explicit",
)
require(
    "for name in sorted(tracked_files):" in SOURCE_ZIP_HELPER
    and "entry.create_system != 3" in SOURCE_ZIP_HELPER
    and "expected_mode = 0o755 if name in tracked_executables else 0o644" in SOURCE_ZIP_HELPER
    and "entry.create_system = 3" in SOURCE_ZIP_HELPER
    and "os.replace(normalized_path, archive_path)" in SOURCE_ZIP_HELPER
    and '"nixos/kernel-manager.sh",' in SOURCE_ZIP_HELPER,
    "canonical source packaging must validate Unix creator and exact permissions for every tracked file",
)
require(
    'if ! check_local_password_hash "$NIXOS_DIR/hashedPassword"; then' in INSTALLER
    and 'error "Required /etc/nixos/hashedPassword is missing, empty, or not root:root mode 0600.' in INSTALLER
    and 'warn "Fix /etc/nixos/hashedPassword' not in INSTALLER
    and 'config.home.homeDirectory}/.local/share/Steam/steamapps/common/Lossless Scaling/lsfg-vk.dll' in HOME_NIX
    and '/home/localhost/.local/share/Steam/steamapps/common/Lossless Scaling/lsfg-vk.dll' not in HOME_NIX,
    "installer must fail closed on an unsafe account hash and LSFG DLL path must follow the configured home directory",
)

require(
    "exact tag commit `a20962f9be065f17c7c2ec143473c47b7a75aae9`" in CHANGELOG
    and "Normal CI #1309" in CHANGELOG
    and "410,138-byte" in CHANGELOG and "ad231d7529721eae343385cca9073790e4e3be61" in CHANGELOG,
    "v1.4.9 must distinguish the published a20962f tag from the preceding ad231d7 archive/CI snapshot",
)
require(
    "f46b8ac8" in CHANGELOG and "fbd105c8" in CHANGELOG
    and "ed6ca666" in CHANGELOG and "0c035b2c" in CHANGELOG and "91c4d58e" in CHANGELOG
    and "history does not prove when they were re-enabled" not in CHANGELOG,
    "USB and IOMMU chronology must agree with the dated commit history in the archive preface",
)
require(
    "Step 8" in INSTALLATION and "A clean install creates and mounts it in Section 6." not in INSTALLATION,
    "the Home Snapper child subvolume must be referenced to the actual Step 8 mount stage",
)
require(
    "The checked-in CachyOS lock in this tree resolves" not in CHANGELOG
    and "Historical lock snapshot" in CHANGELOG
    and "9df32f70be3550911f178b3ba9ad784996a4e80c" in CHANGELOG,
    "the old CachyOS revision must be dated as historical and kept distinct from the current flake.lock revision",
)
if (ROOT / ".git").exists():
    tracked_file_list = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "--cached", "-z"],
        check=True,
        stdout=subprocess.PIPE,
    ).stdout
    tracked_source_file_count = sum(bool(path) for path in tracked_file_list.split(b"\0"))
else:
    # Canonical source ZIPs intentionally omit .git metadata. Their extracted
    # regular files are the complete tracked-source inventory.
    tracked_source_file_count = sum(
        1
        for path in ROOT.rglob("*")
        if path.is_file()
        and ".git" not in path.parts
        and "__pycache__" not in path.parts
        and path.suffix != ".pyc"
    )
repo_map_count = re.search(
    r"not a complete inventory of the (\d+) tracked files",
    README,
)
require(
    "## Repository map (selected entry points; non-exhaustive)" in README
    and repo_map_count is not None
    and int(repo_map_count.group(1)) == tracked_source_file_count,
    "README repository-map tracked-file count must match the complete source tree (checkout and canonical ZIP)",
)

require(
    "restored and published on 10 November" in RELEASING
    and "440298465" in RELEASING
    and "has no associated GitHub Release" not in RELEASING,
    "RELEASING must not claim the restored v1.4.3 GitHub Release is still absent",
)
require(
    all(item in CHANGELOG for item in (
        "Release run [#25]", "42807672922", "exact tag commit `a20962f9be065f17c7c2ec143473c47b7a75aae9`",
        "410,138-byte", "f28f91955d05679b7ff64cb33fbd193a86f87527f856b9801f0e7a197c1f5e61",
        "published 411,239-byte asset", "56c3d8dfde3eb0b224803ccefa1b624b831a15eca02aaf62d5c4fd4907ff8a3e",
        "Normal CI #1309", "42807151011", "preceding commit `ad231d7529721eae343385cca9073790e4e3be61`",
    )),
    "CHANGELOG must preserve exact v1.4.9 release, CI, source commit, and archive provenance",
)
require(
    all(item in CHANGELOG for item in (
        "release run [#24]", "42699056863", "31acc15e5f590d67ab9d9ee477c7813e0766fe82",
        "410,656 bytes", "4db66f4c856da157b8fc6995aaea7b86d40397868455976b21cb76566b1cadab",
        "Normal CI [#1306]", "42698412118",
    )),
    "CHANGELOG must preserve exact v1.4.8 release, CI, source commit, and archive provenance",
)
require(
    "Changes from the v1.4.8 tag are limited to documentation, CI workflow, and regression-test paths" in CHANGELOG
    and "v1.4.9 is not a new full-system build" in CHANGELOG
    and "At the time of this 5 November historical section, v1.4.5 was the then-current published release; v1.4.6 was published on 6 November" in CHANGELOG,
    "CHANGELOG must distinguish the v1.4.9 documentation-only release boundary and date the v1.4.6 status historically",
)
require(
    "manual full-system build #18 completed successfully" in README
    and "has not yet been confirmed by a successful full-system build" not in README,
    "README must mark the two-symbol Rust/BTF workaround as validated by full-system build #18",
)
require(
    "Owner-reported local full-system build and VM check (16 November 2026) — latest target-machine update (owner-reported, 16 November 2026):**" in CONTRIBUTING
    and "3 November 2026" in CONTRIBUTING,
    "contributor guide must distinguish latest and historical target-host validation",
)

# The full-system baseline is the last source snapshot for which a complete
# NixOS toplevel/selected-kernel build is documented. Normal CI does not
# silently upgrade that build record. Subsequent changes must stay within the
# explicit release allowlist or documented pending-build paths.
verification_metadata_paths = {
    ".git-cliff.toml",
    ".envrc",
    ".github/workflows/check.yml",
    ".github/workflows/kernel-build.yml",
    ".github/workflows/release.yml",
    ".github/workflows/cache.yml",
    ".github/workflows/cache-main-kernel.yml",
    ".github/workflows/flake-update.yml",
    ".github/workflows/full-system-build.yml",
    ".gitignore",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "DISCLAIMER.md",
    "README.md",
    "INSTALLATION.md",
    "RELEASING.md",
    "docs/UUID-AND-MACHINE-IDENTITY.md",
    "docs/OPTISCALER.md",
    "docs/OPTISCALER-MANAGER.md",
    "docs/MAKO.md",
    "docs/SERPANTINUM.md",
    "docs/BTRFS-AND-KERNEL-MANAGEMENT.md",
    "docs/CACHIX-BINARY-CACHE.md",
    "docs/EAC-RT-BORE-LTO.md",
    "docs/MIGRATION-GUIDE.md",
    "nixos/hosts/.template/configuration.nix",
    "nixos/hosts/.template/host-settings.nix",
    "scripts/check-home-snapper-layout.py",
    "scripts/test-home-snapper-layout.py",
    "scripts/check-vm-iso-paths.py",
    "scripts/test-vm-iso-paths.py",
    "scripts/test-vm-xml.py",
    "scripts/test-vm-xml-structure.py",
    "scripts/extract-embedded-scripts.py",
    "scripts/test-extract-embedded-scripts.py",
    "scripts/prepare-vm-diagnostic.py",
    "scripts/test-vm-diagnostic.py",
    "scripts/test-vm-xml-paths.py",
    "scripts/test-installer-rollback.sh",
    "scripts/optiscaler_manager.py",
    "scripts/test-mako-renderer.py",
    "scripts/test-optiscaler-manager.py",
    "scripts/sync-vm-xml.py",
    "scripts/test-vm-xml-sync.py",
    "scripts/test-manual-vm-bootstrap.sh",
    "scripts/test-installer-invariants.sh",
    "scripts/test-vfio-hook-driver-state.sh",
    "scripts/test-documentation-integrity.py",
    "scripts/test-release-workflow-python.py",
    "scripts/test-lsfg-vk-v2.py",
    "scripts/package-source-zip.sh",
    "scripts/test-backup-vm.sh",
    "scripts/test-waybar-amdgpu.sh",
    "scripts/test-host-profile.sh",
    "scripts/test-automated-vm-backup.sh",
    "scripts/test-benchmark-report.py",
    "scripts/benchmark-capture.sh",
    "scripts/benchmark-report.py",
    "scripts/vfio-health.sh",
    "scripts/test-vfio-health.sh",
    ".github/renovate.json",
    ".pre-commit-config.yaml",
    "docs/GAMING.md",
}
for path in verification_metadata_paths:
    require(path in RELEASE_WORKFLOW, f"release workflow must keep {path!r} in the full-build ancestor allowlist")
require("fetch-depth: 0" in CHECK_WORKFLOW, "normal CI must fetch full Git history for the verified-baseline ancestry check")
require(
    'archive_test_dir="$RUNNER_TEMP/source-archive-test"' in CHECK_WORKFLOW
    and 'unzip -q "$RUNNER_TEMP/nixos-hyprland-vfio-source.zip" -d "$archive_test_dir"' in CHECK_WORKFLOW
    and 'python3 "$archive_test_dir/nixos-hyprland-vfio/scripts/test-documentation-integrity.py"' in CHECK_WORKFLOW,
    "normal CI must run static documentation checks from the canonical source ZIP without Git metadata",
)
try:
    git_root_result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
except OSError:
    git_root_result = None
git_checkout = (
    git_root_result is not None
    and git_root_result.returncode == 0
    and Path(git_root_result.stdout.strip()).resolve() == ROOT.resolve()
)
if git_checkout:
    current_head = os.environ.get("GITHUB_SHA")
    if not current_head:
        head_result = subprocess.run(
            ["git", "rev-parse", "--verify", "HEAD^{commit}"],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        current_head = head_result.stdout.strip() if head_result.returncode == 0 else None
else:
    # Canonical git-archive ZIPs expand this file through .gitattributes.
    # They intentionally contain no .git directory or commit graph.
    try:
        current_head = (ROOT / "SOURCE_REVISION").read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        current_head = None
require(
    current_head is not None
    and re.fullmatch(r"[0-9a-f]{40}", current_head or "") is not None,
    "documentation checks require either a Git checkout HEAD or a canonical source ZIP SOURCE_REVISION",
)
# The retired repair-and-validation report previously carried the verified
# full-system-build baseline and the ancestor/diff gate. Static documentation
# checks no longer depend on it; release-time build gating lives entirely in
# .github/workflows/release.yml and RELEASING.md.
require("DEGISIKLIK_GECMISI.md" in CHANGELOG and "DEGISIKLIK_GECISI_GECMISI.md" not in CHANGELOG, "CHANGELOG must use the correct root current-state filename")
require("### Fifth audit follow-up — 2026-10-30" in CHANGELOG, "CHANGELOG must number the inferred fifth audit follow-up")
require("### Tenth audit follow-up — 2026-10-30" in CHANGELOG, "CHANGELOG must record the tenth audit follow-up")
vm_xml_heading = "### VM XML and exact-HEAD audit reconciliation — 2026-11-04"
pypr_heading = "### Pyprland, PCI and cursor audit remediation — 2026-11-04"
require(
    CHANGELOG.find(vm_xml_heading) >= 0
    and CHANGELOG.find(pypr_heading) > CHANGELOG.find(vm_xml_heading),
    "CHANGELOG audit follow-ups must have unique descriptive names and a stable newest-first order",
)
cs2_start = CHANGELOG.find("### CS2 frame-generation profile — 2026-11-04")
mako_start = CHANGELOG.find("### MAKO Renderer integration — 2026-11-04", cs2_start)
cs2_entry = CHANGELOG[cs2_start:mako_start] if cs2_start >= 0 and mako_start > cs2_start else ""
require(
    "new full-system build gate" in cs2_entry and "Build #10" in cs2_entry and "before release" in cs2_entry,
    "CS2's home.nix change must explicitly reopen the full-system build gate",
)
require("$Format:%H# Changelog" not in CHANGELOG and "placeholder. Its embedded" not in CHANGELOG, "CHANGELOG must not contain the malformed heading/source-revision splice")
require("6b0111ca7cfb442d84bdbc22c516efbde2e90c6ea5a1f88bf9076317d99b4b11" in CHANGELOG and "587,335-byte ZIP" in CHANGELOG, "CHANGELOG must identify the most recently inspected supplied ZIP")

map_start = README.find("## Repository map")
map_end = README.find("## Validation", map_start)
require(map_start >= 0 and map_end > map_start, "README repository map section is missing")
if map_start >= 0 and map_end > map_start:
    repo_map = README[map_start:map_end]
    for required_path in (
        "OPTISCALER-MANAGER.md",
        "optiscaler_manager.py",
        "test-optiscaler-manager.py",
        "test-vm-xml-paths.py",
        "test-documentation-integrity.py",
        "lsfg-vk-v2.nix",
        "helium.nix",
        "kernel-manager.nix",
        "kernel-manager.cpp",
    ):
        require(required_path in repo_map, f"README repository map omits {required_path}")

requirements_start = README.find("## Requirements")
requirements_end = README.find("## Installation", requirements_start)
require(requirements_start >= 0 and requirements_end > requirements_start, "README requirements section is missing")
if requirements_start >= 0 and requirements_end > requirements_start:
    requirements = README[requirements_start:requirements_end]
    require("| Desktop environment |" in requirements and "Hyprland 0.55 or newer" in requirements and "native Lua API" in requirements, "README must state the Hyprland 0.55+ Lua requirement")
    require("| GPU |" in requirements and "gfx1031" in requirements and "gfx1030" in requirements and "10.3.0" in requirements, "README must distinguish the RX 6700 XT native target from its ROCm compatibility override")
    require("| Host memory |" in requirements and "32 GiB is recommended" in requirements and "not a hard minimum" in requirements, "README must document the qualified 32 GiB host-memory recommendation")
    require("| Guest memory |" in requirements and "16 GiB" in requirements, "README must document the template's 16 GiB guest memory")
    require("| Guest CPU |" in requirements and "6 vCPUs" in requirements, "README must document the template's 6 vCPUs")
    require("| VM devices |" in requirements and "ICH9" in requirements and "iTCO" in requirements and "e1000e" in requirements, "README must document ICH9 audio, e1000e networking, and the iTCO watchdog")

vm = ET.parse(ROOT / "vm-xml/win10.xml").getroot()
memory = vm.find("memory")
vcpu = vm.find("vcpu")
sound = vm.find("./devices/sound")
watchdog = vm.find("./devices/watchdog")
network_model = vm.find("./devices/interface/model")
vm_disks = vm.findall("./devices/disk[@device='disk']")
vm_disk_targets = {
    disk.find("target").get("dev"): disk
    for disk in vm_disks
    if disk.find("target") is not None
}
nixos_guest_disk = vm_disk_targets.get("vdb")
vm_cdroms = vm.findall("./devices/disk[@device='cdrom']")
vm_cdrom_targets = {
    disk.find("target").get("dev"): disk
    for disk in vm_cdroms
    if disk.find("target") is not None
}
nixos_guest_tray = vm_cdrom_targets.get("sdd")
require(len(vm_disks) == 2 and vm_disk_targets.get("vda") is not None and nixos_guest_disk is not None, "VM XML must preserve the Windows vda disk and add a separate NixOS vdb disk")
require(nixos_guest_disk is not None and nixos_guest_disk.find("source") is not None and nixos_guest_disk.find("source").get("startupPolicy") == "optional", "the NixOS qcow2 disk must be optional so the Windows VM can start before it is created")
require(len(vm_cdroms) == 3 and nixos_guest_tray is not None and nixos_guest_tray.find("source") is None, "VM XML must retain the Windows/VirtIO CD-ROMs and a source-free NixOS sdd tray")
require("Install NixOS on a separate guest disk" in README and "/dev/vdb" in README and "/dev/vda" in README, "README must document the separate NixOS disk and protect the existing Windows disk during installation")
require(memory is not None and memory.get("unit") == "KiB" and (memory.text or "").strip() == "16777216", "VM XML memory no longer matches the documented 16 GiB")
require(vcpu is not None and (vcpu.text or "").strip() == "6", "VM XML vCPU count no longer matches the documented 6 vCPUs")
require(sound is not None and sound.get("model") == "ich9", "VM XML sound model no longer matches the README")
sound_audio = sound.find("audio") if sound is not None else None
require(
    sound_audio is not None
    and sound_audio.get("id") == "1"
    and len([backend for backend in vm.findall("./devices/audio") if backend.get("id") == sound_audio.get("id")]) == 1,
    "ICH9 sound device must reference the single declared PipeWire audio backend",
)
audio = vm.find("./devices/audio")
audio_output = audio.find("output") if audio is not None else None
local_user_match = re.search(
    r"(?ms)^\s*users\.users\.localhost\s*=\s*\{(.*?)^\s*\};",
    CONFIG,
)
require(
    audio is not None
    and audio.get("type") == "pipewire"
    and audio.get("runtimeDir") == "/run/pipewire"
    and audio_output is not None
    and audio_output.get("name") == "alsa_output.pci-0000_0d_00.4.analog-stereo"
    and audio_output.get("streamName") == "win10-headphones",
    "VM XML must route ICH9 output to the reference host's ALC897 PipeWire sink",
)
require(
    "systemWide = true;" in CONFIG
    and local_user_match is not None
    and '"pipewire"' in local_user_match.group(1)
    and 'users.users.qemu-libvirtd.extraGroups = [ "pipewire" ];' in CONFIG
    and "PipeWire system socket" in README
    and "qemu-libvirtd" in README
    and "either endpoint" in README
    and "passed-through RX 6700 XT HDMI/DP audio function" in README,
    "README and host configuration must describe PipeWire access and retain the separate GPU monitor audio output",
)
require("nix build .#lsfg-vk-v2" in README and "nix build .#helium" in README and "nix build .#kernel-manager" in README and "nix build .#lsfg-vk` command" not in README, "README must use the current LSFG-VK v2, Helium, and Kernel Manager flake outputs")
require(
    'with tempfile.TemporaryDirectory(prefix="vm-xml-sync-mock-") as mock_root:' in VM_XML_SYNC_TEST
    and 'template.parent / "mock-bin"' not in VM_XML_SYNC_TEST,
    "VM XML sync test mocks must be isolated in an automatically cleaned temporary directory",
)
require(
    'repo_mock_bin = ROOT / "vm-xml" / "mock-bin"' in VM_XML_SYNC_TEST
    and "run_sync left a repository-local mock directory behind" in VM_XML_SYNC_TEST,
    "VM XML sync regression must detect repository-local test artifacts",
)
require(
    'git -C .. status --porcelain --untracked-files=all' in CHECK_WORKFLOW
    and "source checkout clean" in CHECK_WORKFLOW,
    "normal CI must reject untracked or modified files left by validation",
)
require("packages.${system} = {" in FLAKE and "lsfg-vk-v2 = lsfgVkV2Package;" in FLAKE and "helium = heliumPackage;" in FLAKE and "kernel-manager = kernelManagerPackage;" in FLAKE and "cachyos-main-kernel = self.nixosConfigurations.nixos.config.boot.kernelPackages.kernel;" in FLAKE and "packages.${system}.lsfg-vk =" not in FLAKE, "README package commands must match the declared grouped flake outputs")
require(
    'version = "0.22.4.1";' in HELIUM_PACKAGE
    and "helium-${finalAttrs.version}-x86_64.AppImage" in HELIUM_PACKAGE
    and "sha256-aJs8ayXmGSRpXDYOfhi4vgHlXBJ+nHQaCGMr9xibAYg=" in HELIUM_PACKAGE
    and "appimageTools.wrapType2" in HELIUM_PACKAGE
    and "NIXOS_OZONE_WL" in HELIUM_PACKAGE
    and "--no-sandbox" not in HELIUM_PACKAGE
    and "heliumBrowser = pkgs.callPackage ../../helium.nix { };" in CONFIG
    and "nix build --no-link --no-update-lock-file .#helium" in CHECK_WORKFLOW,
    "Helium must use the pinned upstream AppImage, preserve Chromium sandbox flags, install system-wide, and build in CI",
)
require(watchdog is not None and watchdog.get("model", "").lower() == "itco" and watchdog.get("action") == "reset", "VM XML watchdog no longer matches the README")
require(network_model is not None and network_model.get("type") == "e1000e", "VM XML network model no longer matches the README")
usb_hostdevs = vm.findall("./devices/hostdev[@type='usb']")
usb_required_sources = []
usb_optional_sources = []
usb_source_identities = []
usb_sources_are_numeric = True
usb_policies_are_supported = True
for hostdev in usb_hostdevs:
    source = hostdev.find("./source")
    source_address = source.find("address") if source is not None else None
    vendor_node = source.find("vendor") if source is not None else None
    product_node = source.find("product") if source is not None else None
    try:
        if source_address is not None:
            bus = int(source_address.get("bus", ""), 10)
            device = int(source_address.get("device", ""), 10)
            if not (1 <= bus <= 255 and 1 <= device <= 127) or vendor_node is not None or product_node is not None:
                usb_sources_are_numeric = False
                continue
            identity = ("address", bus, device)
        elif vendor_node is not None and product_node is not None:
            vendor = int(vendor_node.get("id", ""), 0)
            product = int(product_node.get("id", ""), 0)
            if not (0 <= vendor <= 0xFFFF and 0 <= product <= 0xFFFF):
                usb_sources_are_numeric = False
                continue
            identity = ("id", vendor, product)
        else:
            usb_sources_are_numeric = False
            continue
    except ValueError:
        usb_sources_are_numeric = False
        continue
    usb_source_identities.append(identity)
    if source.get("startupPolicy") == "optional":
        usb_optional_sources.append(identity)
    elif source.get("startupPolicy") is None:
        usb_required_sources.append(identity)
    else:
        usb_policies_are_supported = False
require(usb_sources_are_numeric, "every USB hostdev must declare a numeric vendor/product pair or host bus/device address")
require(usb_policies_are_supported, "USB hostdev startupPolicy must be omitted or set to optional")
require(
    len(usb_required_sources) == 2 and all(identity[0] == "address" for identity in usb_required_sources),
    "Win10 XML must retain exactly two required USB hostdevs using host bus/device source addresses",
)
require(len(usb_source_identities) == len(set(usb_source_identities)), "VM XML USB hostdev source identities must be unique")
win11_usb_hostdevs = ET.parse(ROOT / "vm-xml/win11.xml").getroot().findall("./devices/hostdev[@type='usb']")
win11_required_usb_ids = []
win11_optional_usb_ids = []
win11_usb_sources_valid = True
for hostdev in win11_usb_hostdevs:
    source = hostdev.find("./source")
    vendor_node = source.find("vendor") if source is not None else None
    product_node = source.find("product") if source is not None else None
    if source is None or source.find("address") is not None or vendor_node is None or product_node is None:
        win11_usb_sources_valid = False
        continue
    try:
        pair = (int(vendor_node.get("id", ""), 0), int(product_node.get("id", ""), 0))
    except ValueError:
        win11_usb_sources_valid = False
        continue
    if source.get("startupPolicy") == "optional":
        win11_optional_usb_ids.append(pair)
    elif source.get("startupPolicy") is None:
        win11_required_usb_ids.append(pair)
    else:
        win11_usb_sources_valid = False
require(
    len(win11_usb_hostdevs) == 4
    and win11_usb_sources_valid
    and set(win11_required_usb_ids) == {(0x1532, 0x0098), (0x05AC, 0x024F)}
    and set(win11_optional_usb_ids) == {(0x12D1, 0x107D), (0x18D1, 0xD00D)}
    and len(win11_required_usb_ids) == 2
    and len(win11_optional_usb_ids) == 2,
    "Win11 XML must keep two required and two optional numeric VID/PID USB hostdev entries",
)
require(
    "lsusb -d 1532:0098" in README and "lsusb -d 05ac:024f" in README
    and "reference host" in README and "<source><address" in README,
    "README must map the reference USB IDs to current source bus/device addresses and require target-host verification",
)
require(
    "two required USB passthrough entries" in README and "startupPolicy='optional'" in README,
    "README must distinguish the two required USB entries from additional optional passthrough devices",
)
input_buses = {(node.get("type"), node.get("bus")) for node in vm.findall("./devices/input")}
require({("mouse", "ps2"), ("keyboard", "ps2")}.issubset(input_buses), "VM XML must retain its separate emulated PS/2 mouse and keyboard inputs")
require("emulated PS/2 keyboard and mouse" in README and "emulated PS/2 keyboard and mouse" in INSTALLATION, "README and INSTALLATION must distinguish emulated PS/2 inputs from USB passthrough")
require("/run/libvirt/nix-emulators/qemu-system-x86_64" in README and "/run/libvirt/nix-ovmf/" in README and "NixOS's [libvirtd module]" in README, "README must document the NixOS QEMU and OVMF runtime paths")

require("## [Unreleased]" in CHANGELOG, "CHANGELOG must use the undated [Unreleased] heading")
require(
    not re.search(r"(?m)^#{1,6}\s+\d+(?:\.\d+){2,}\b", README),
    "README must not use an orphaned dotted-number heading without its parent section hierarchy",
)
require(
    "Dated third-level headings under `[Unreleased]` are editorial event labels" in CHANGELOG
    and "the top-level `[Unreleased]` bucket itself remains undated" in CHANGELOG,
    "CHANGELOG must distinguish dated editorial subheadings from dated release sections",
)
home_snapper_section = (
    CHANGELOG.partition("### Home Snapper preflight parsing — 2026-11-11")[2]
    .partition("\n### ")[0]
)
require(
    "separate optional NixOS VirtIO disk" not in home_snapper_section
    and "immutable v1.5.0 source-archive snapshot" not in home_snapper_section
    and "Replace brittle VM XML diagnostic text matching" not in home_snapper_section
    and "### Dual-guest VM disk layout — 2026-11-10" in CHANGELOG
    and "### v1.5.0 source archive and v1.4.9 asset provenance — 2026-11-10" in CHANGELOG
    and "### VM XML diagnostics and README bootstrap regression — 2026-11-10" in CHANGELOG,
    "Unreleased changelog workstreams must have separate dated headings rather than appearing under the unrelated Home Snapper heading",
)
require("update_qemu_hook_pci()" in INSTALLER and "if ! update_qemu_hook_pci" in INSTALLER, "installer must use the checked QEMU hook PCI updater and fail closed on error")
require(
    "## [v1.3.9] - 2026-11-01" in CHANGELOG
    and "430527720" in CHANGELOG
    and "cfe4d941ea7952ef15c2bafd05625ed6b9bf1ab46c0abed1d18565d74c72bdf0" in CHANGELOG,
    "CHANGELOG must carry the retroactively sourced v1.3.9 release section with its verified provenance (added 29 November 2026, closing the documented gap)",
)
require(
    "## Follow-up fixes — documented 2026-10-23 (includes earlier changes)" in CHANGELOG
    and "not a claim that every listed change first occurred on 23 October" in CHANGELOG,
    "23 October must be identified as the consolidation date, not the date of every historical change",
)
require("## Follow-up fixes — 2026-10-23" not in CHANGELOG, "CHANGELOG must not retain the ambiguous 23 October section heading")
require("rollback of the 2026-10-23 password-enabled SSH setting" in CHANGELOG, "CHANGELOG must state the SSH password-authentication rollback")
require("PasswordAuthentication" in CHANGELOG and "KbdInteractiveAuthentication" in CHANGELOG, "CHANGELOG must describe both disabled SSH password and keyboard-interactive authentication")
require("Superseded on 2026-10-29" in CHANGELOG, "the old system-wide Reflex entry must be marked superseded")
require("Superseded on 2026-10-30" in CHANGELOG, "the old password-enabled SSH entry must be marked superseded")
readme_bash_loop = re.search(
    r"(?ms)^  for f in \\\n(?P<body>.*?)^  do\n    bash -n \"\$f\"",
    README,
)
contrib_bash_loop = re.search(
    r"(?ms)^  for f in (?P<body>[^;\n]+); do\n    bash -n \"\$f\"",
    CONTRIBUTING,
)
ci_shellcheck = re.search(r"(?m)^\s+shellcheck -S warning (?P<files>[^\n]+)$", CHECK_WORKFLOW)
require(
    readme_bash_loop is not None and contrib_bash_loop is not None and ci_shellcheck is not None,
    "README, CONTRIBUTING, and CI must expose their complete Bash/ShellCheck script lists",
)
if readme_bash_loop is not None and contrib_bash_loop is not None and ci_shellcheck is not None:
    readme_bash_files = {line.strip().removesuffix("\\").strip() for line in readme_bash_loop.group("body").splitlines() if line.strip()}
    contributing_bash_files = set(contrib_bash_loop.group("body").split())
    ci_shellcheck_files = set(ci_shellcheck.group("files").split())
    require(readme_bash_files == contributing_bash_files, "README and CONTRIBUTING Bash syntax-check file lists have drifted")
    require(contributing_bash_files == ci_shellcheck_files, "CONTRIBUTING Bash syntax and CI ShellCheck file lists have drifted")

contributing_embedded_count = re.search(r"Expected (\d+) embedded Bash scripts", CONTRIBUTING)
ci_embedded_count = re.search(r'(?m)^\s+if \[ "\$n" -ne (\d+) \]; then$', CHECK_WORKFLOW)
require(
    contributing_embedded_count is not None
    and ci_embedded_count is not None
    and contributing_embedded_count.group(1) == ci_embedded_count.group(1) == "7",
    "CONTRIBUTING and CI must agree on the seven embedded Bash scripts",
)

require(
    "Patched RADV-PFP source and package" in GAMING_DOC
    and "sha256-Tk5Djqx7hAqTg5iMu3wI2tgEHaVEuTGfwm0xn6c0iWE=" in GAMING_DOC
    and "nixos/mesa-radv-pfp.nix" in MIGRATION_GUIDE,
    "gaming and migration guides must document the pinned Mesa PFP package and exact source hash",
)

require("copy all thirteen required Nix/flake and native application source files" in README and "mesa-radv-pfp.nix" in README and "easyanticheat-eos-module.nix easyanticheat-eos-package.nix" in README and "copy all twelve required Nix/flake and native application source files" not in README and "copy all eight required Nix/flake files" not in README and "copy all seven required Nix/flake files" not in README and "copy all six required Nix/flake files" not in README and "copy all five required Nix/flake files" not in README and "four flake files" not in README, "README must describe the thirteen-source migration accurately (hosts/ layout, Qt applications, RADV package, and the two local EAC module sources)")
require("host-settings.nix" in INSTALLATION, "INSTALLATION must point to the host-settings.nix customization module")
require(
    "scriptsDir =" in CONFIG
    and "builtins.pathExists ../../scripts" in CONFIG
    and 'builtins.readFile "${scriptsDir}/host-profile.sh"' in CONFIG
    and 'builtins.readFile "${scriptsDir}/automated-vm-backup.sh"' in CONFIG
    and '"${scriptsDir}/backup-vm.sh"' in CONFIG,
    "embedded NixOS scripts must resolve from either the deployed flake-local copy or the full repository checkout",
)
require(
    "homeScriptsDir =" in HOME_NIX
    and "builtins.pathExists ../../scripts" in HOME_NIX
    and "../../../scripts" in HOME_NIX
    and 'builtins.readFile "${homeScriptsDir}/waybar-amdgpu.sh"' in HOME_NIX,
    "Home Manager's AMDGPU reader must resolve from either the deployed flake-local scripts copy or the repository-root scripts directory",
)
require(
    'sudo cp -a "$REPO/scripts/." /etc/nixos/nixos/scripts/' in README
    and "/etc/nixos/vm-xml/" in README
    and "sudo cp -a /tmp/repo/scripts/. /mnt/etc/nixos/nixos/scripts/" in INSTALLATION
    and "/mnt/etc/nixos/vm-xml/" in INSTALLATION
    and "/etc/nixos/nixos/scripts/" in MIGRATION_GUIDE
    and "/etc/nixos/nixos/vm-xml/" not in MIGRATION_GUIDE,
    "installation and migration documentation must distinguish flake scripts from repository-level VM XML templates",
)
require(
    f"text = {chr(0xF023)};" in HOME_NIX
    and "N I X O S   /   K I N G   G R E Y" not in HOME_NIX
    and "ENTER PASSWORD TO UNLOCK" not in HOME_NIX
    and "text =   $USER" not in HOME_NIX
    and "path = screenshot" in HOME_NIX
    and "blur_passes = 3" in HOME_NIX
    and "blur_size = 7" in HOME_NIX
    and "brightness = 0.72" in HOME_NIX
    and "size = 480, 340" not in HOME_NIX
    and "position = 0, 72" in HOME_NIX
    and "valign = bottom" in HOME_NIX
    and re.search(r'(?m)^\s*text\s*=\s*;', HOME_NIX) is None,
    "Fullscreen Hyprlock must use a blurred screenshot, omit the center card and place the password field at the bottom",
)
require(
    "The helper synchronizes `/var/lib/libvirt/win10.xml` only when `win10` is registered" in README
    and "if neither condition is met, it writes no VM XML" in README
    and "Fresh XML generation is deferred to the documented post-install VM-preparation flow" in README,
    "README must distinguish existing VM synchronization from deferred new-VM XML generation",
)
require(
    "On a new VM, it starts from the repository template." not in README
    and "only a genuinely new, unregistered VM starts from the reviewed template." not in README,
    "README retains a stale claim that install.sh creates XML from the template for a new VM",
)
require(
    "For a new, unregistered VM with no deployed XML, the helper writes no VM XML." in DISCLAIMER
    and "Fresh XML generation is deferred to the documented post-install VM-preparation flow" in DISCLAIMER
    and "For a new domain, the repository XML template is used." not in DISCLAIMER,
    "DISCLAIMER must describe deferred new-VM XML generation rather than the old template behavior",
)
require(
    'assertion = lib.versionAtLeast config.programs.hyprland.package.version "0.55.0";' in CONFIG,
    "configuration must enforce the Hyprland Lua API minimum during evaluation",
)
require(
    'hl.curve("windowSpring", { type = "spring", mass = 1, stiffness = 160, damping = 24 })' in HOME_NIX
    and 'hl.curve("panelSpring", { type = "spring", mass = 1, stiffness = 190, damping = 27 })' in HOME_NIX
    and 'leaf = "windowsIn"' in HOME_NIX
    and 'leaf = "windowsOut"' in HOME_NIX
    and 'style = "popin 92%"' in HOME_NIX
    and 'style = "slidevert"' in HOME_NIX
    and 'style = "slidefadevert 12%"' in HOME_NIX
    and 'leaf = "fadeSwitch"' in HOME_NIX
    and 'leaf = "fadePopupsIn"' in HOME_NIX
    and 'leaf = "specialWorkspaceIn"' in HOME_NIX
    and 'leaf = "windowsMove"' in HOME_NIX
    and 'style = "loop"' not in HOME_NIX,
    "Hyprland motion profile must cover windows, focus fades, layers, workspaces, and special workspaces without perpetual loops",
)
require(
    "four Nix source files required at the time" in CHANGELOG
    and "fifth required source file" in CHANGELOG
    and "sixth" in CHANGELOG
    and "current preflight and regression coverage require all six" in CHANGELOG
    and "current preflight and regression coverage require all five" not in CHANGELOG,
    "CHANGELOG must distinguish the historical four/five-file preflight from the six-source preflight that preceded host-settings.nix",
)
require(
    "cp /mnt/etc/nixos/hardware-configuration.nix /tmp/repo/nixos/hosts/nixos/hardware-configuration.nix" in README
    and "cp /mnt/etc/nixos/hosts/nixos/hardware-configuration.nix" not in README
    and "`nixos-generate-config` already creates `/mnt/etc/nixos/configuration.nix`" in INSTALLATION
    and "/mnt/etc/nixos/hosts/nixos/configuration.nix" not in INSTALLATION,
    "manual install guides must copy the generated hardware configuration from /mnt/etc/nixos and must not claim nixos-generate-config writes a hosts/ subtree",
)


require("### Earlier unreleased work (2026-10-28)" not in CHANGELOG, "CHANGELOG still has an empty same-level group heading")
require("### Eighth audit follow-up — 2026-10-30" in CHANGELOG, "CHANGELOG must record the eighth audit follow-up")
require("### Ninth audit follow-up — 2026-10-30" in CHANGELOG, "CHANGELOG must record the ninth audit follow-up")
require("Historical pre-v2 design note (superseded 2026-10-29)" in CHANGELOG and "That statement no longer describes the current configuration" in CHANGELOG, "CHANGELOG must clearly supersede the old LSFG-VK v1 decision")
require(
    "formerly retained below a dated status preface" in CHANGELOG
    and "was removed from the current tree on 15 November 2026" in CHANGELOG,
    "CHANGELOG must identify the Turkish archive as a retired historical source",
)
require("kumutuk.host" in INSTALLATION and "approximately lines" not in INSTALLATION, "INSTALLATION must point to the current host-settings.nix kumutuk.host block")
wallpaper = re.search(r'(?m)^\s*wallpaperVideo\s*=\s*"([^"]+/Downloads/[^"]+)"\s*;', HOME_NIX) or re.search(r'(?m)^\s*default\s*=\s*"([^"]*Downloads/[^"]+)";\s* and "easyanticheat-eos-module.nix easyanticheat-eos-package.nix" in README and "copy all twelve required Nix/flake and native application source files" not in README and "copy all eight required Nix/flake files" not in README and "copy all seven required Nix/flake files" not in README and "copy all six required Nix/flake files" not in README and "copy all five required Nix/flake files" not in README and "four flake files" not in README, "README must describe the thirteen-source migration accurately (hosts/ layout, Qt applications, RADV package, and the two local EAC module sources)")
require("host-settings.nix" in INSTALLATION, "INSTALLATION must point to the host-settings.nix customization module")
require(
    "scriptsDir =" in CONFIG
    and "builtins.pathExists ../../scripts" in CONFIG
    and 'builtins.readFile "${scriptsDir}/host-profile.sh"' in CONFIG
    and 'builtins.readFile "${scriptsDir}/automated-vm-backup.sh"' in CONFIG
    and '"${scriptsDir}/backup-vm.sh"' in CONFIG,
    "embedded NixOS scripts must resolve from either the deployed flake-local copy or the full repository checkout",
)
require(
    "homeScriptsDir =" in HOME_NIX
    and "builtins.pathExists ../../scripts" in HOME_NIX
    and "../../../scripts" in HOME_NIX
    and 'builtins.readFile "${homeScriptsDir}/waybar-amdgpu.sh"' in HOME_NIX,
    "Home Manager's AMDGPU reader must resolve from either the deployed flake-local scripts copy or the repository-root scripts directory",
)
require(
    'sudo cp -a "$REPO/scripts/." /etc/nixos/nixos/scripts/' in README
    and "/etc/nixos/vm-xml/" in README
    and "sudo cp -a /tmp/repo/scripts/. /mnt/etc/nixos/nixos/scripts/" in INSTALLATION
    and "/mnt/etc/nixos/vm-xml/" in INSTALLATION
    and "/etc/nixos/nixos/scripts/" in MIGRATION_GUIDE
    and "/etc/nixos/nixos/vm-xml/" not in MIGRATION_GUIDE,
    "installation and migration documentation must distinguish flake scripts from repository-level VM XML templates",
)
require(
    f"text = {chr(0xF023)};" in HOME_NIX
    and "N I X O S   /   K I N G   G R E Y" not in HOME_NIX
    and "ENTER PASSWORD TO UNLOCK" not in HOME_NIX
    and "text =   $USER" not in HOME_NIX
    and "path = screenshot" in HOME_NIX
    and "blur_passes = 3" in HOME_NIX
    and "blur_size = 7" in HOME_NIX
    and "brightness = 0.72" in HOME_NIX
    and "size = 480, 340" not in HOME_NIX
    and "position = 0, 72" in HOME_NIX
    and "valign = bottom" in HOME_NIX
    and re.search(r'(?m)^\s*text\s*=\s*;', HOME_NIX) is None,
    "Fullscreen Hyprlock must use a blurred screenshot, omit the center card and place the password field at the bottom",
)
require(
    "The helper synchronizes `/var/lib/libvirt/win10.xml` only when `win10` is registered" in README
    and "if neither condition is met, it writes no VM XML" in README
    and "Fresh XML generation is deferred to the documented post-install VM-preparation flow" in README,
    "README must distinguish existing VM synchronization from deferred new-VM XML generation",
)
require(
    "On a new VM, it starts from the repository template." not in README
    and "only a genuinely new, unregistered VM starts from the reviewed template." not in README,
    "README retains a stale claim that install.sh creates XML from the template for a new VM",
)
require(
    "For a new, unregistered VM with no deployed XML, the helper writes no VM XML." in DISCLAIMER
    and "Fresh XML generation is deferred to the documented post-install VM-preparation flow" in DISCLAIMER
    and "For a new domain, the repository XML template is used." not in DISCLAIMER,
    "DISCLAIMER must describe deferred new-VM XML generation rather than the old template behavior",
)
require(
    'assertion = lib.versionAtLeast config.programs.hyprland.package.version "0.55.0";' in CONFIG,
    "configuration must enforce the Hyprland Lua API minimum during evaluation",
)
require(
    'hl.curve("windowSpring", { type = "spring", mass = 1, stiffness = 160, damping = 24 })' in HOME_NIX
    and 'hl.curve("panelSpring", { type = "spring", mass = 1, stiffness = 190, damping = 27 })' in HOME_NIX
    and 'leaf = "windowsIn"' in HOME_NIX
    and 'leaf = "windowsOut"' in HOME_NIX
    and 'style = "popin 92%"' in HOME_NIX
    and 'style = "slidevert"' in HOME_NIX
    and 'style = "slidefadevert 12%"' in HOME_NIX
    and 'leaf = "fadeSwitch"' in HOME_NIX
    and 'leaf = "fadePopupsIn"' in HOME_NIX
    and 'leaf = "specialWorkspaceIn"' in HOME_NIX
    and 'leaf = "windowsMove"' in HOME_NIX
    and 'style = "loop"' not in HOME_NIX,
    "Hyprland motion profile must cover windows, focus fades, layers, workspaces, and special workspaces without perpetual loops",
)
require(
    "four Nix source files required at the time" in CHANGELOG
    and "fifth required source file" in CHANGELOG
    and "sixth" in CHANGELOG
    and "current preflight and regression coverage require all six" in CHANGELOG
    and "current preflight and regression coverage require all five" not in CHANGELOG,
    "CHANGELOG must distinguish the historical four/five-file preflight from the six-source preflight that preceded host-settings.nix",
)
require(
    "cp /mnt/etc/nixos/hardware-configuration.nix /tmp/repo/nixos/hosts/nixos/hardware-configuration.nix" in README
    and "cp /mnt/etc/nixos/hosts/nixos/hardware-configuration.nix" not in README
    and "`nixos-generate-config` already creates `/mnt/etc/nixos/configuration.nix`" in INSTALLATION
    and "/mnt/etc/nixos/hosts/nixos/configuration.nix" not in INSTALLATION,
    "manual install guides must copy the generated hardware configuration from /mnt/etc/nixos and must not claim nixos-generate-config writes a hosts/ subtree",
)


require("### Earlier unreleased work (2026-10-28)" not in CHANGELOG, "CHANGELOG still has an empty same-level group heading")
require("### Eighth audit follow-up — 2026-10-30" in CHANGELOG, "CHANGELOG must record the eighth audit follow-up")
require("### Ninth audit follow-up — 2026-10-30" in CHANGELOG, "CHANGELOG must record the ninth audit follow-up")
require("Historical pre-v2 design note (superseded 2026-10-29)" in CHANGELOG and "That statement no longer describes the current configuration" in CHANGELOG, "CHANGELOG must clearly supersede the old LSFG-VK v1 decision")
require(
    "formerly retained below a dated status preface" in CHANGELOG
    and "was removed from the current tree on 15 November 2026" in CHANGELOG,
    "CHANGELOG must identify the Turkish archive as a retired historical source",
)
require("kumutuk.host" in INSTALLATION and "approximately lines" not in INSTALLATION, "INSTALLATION must point to the current host-settings.nix kumutuk.host block")
wallpaper = re.search(r'(?m)^\s*wallpaperVideo\s*=\s*"([^"]+/Downloads/[^"]+)"\s*;', HOME_NIX) or re.search(r'(?m)^\s*default\s*=\s*"([^"]*Downloads/[^"]+)";\s*$', HOST_SETTINGS)
require(wallpaper is not None and wallpaper.group(1).split("/")[-1] in INSTALLATION, "INSTALLATION wallpaper default must match the exact host-settings.nix filename")
require("installer backups are not automatically pruned" in CHANGELOG, "CHANGELOG must describe current backup retention rather than the historical five-backup policy")
require("verified current kernel defaults" in CHANGELOG and "0c035b2c" in CHANGELOG and "91c4d58e" in CHANGELOG, "CHANGELOG must distinguish current kernel parameters and record the historical IOMMU transition")
require(
    "7.3.3" in CONFIG
    and "historical" in CONFIG
    and "current version is determined by nixos/flake.lock" in CONFIG
    and "current flake.lock resolves 7.3.4" not in CONFIG,
    "kernel comments must distinguish the historical 7.3.3 BTF failure from the current lock-derived version",
)
require("amdgpu.ppfeaturemask" in CHANGELOG and "amdgpu.featuremask" not in CHANGELOG, "CHANGELOG must use the documented amdgpu.ppfeaturemask parameter name")
require("older `[1.2.0]` archive entry" in CHANGELOG and "`2a7a:8a47` is absent" in CHANGELOG and "f46b8ac8" in CHANGELOG and "fbd105c8" in CHANGELOG, "CHANGELOG must state current USB passthrough IDs and trace their history")
latency_vars = re.search(r"environment\.sessionVariables\s*=\s*\{(.*?)\};", CONFIG, re.DOTALL)
require(latency_vars is not None and re.search(r'(?m)^\s*LOW_LATENCY_LAYER\s*=\s*"1";', latency_vars.group(1)), "current configuration must opt in to low_latency_layer v0.2.0")
require(latency_vars is not None and not re.search(r"(?m)^\s*LOW_LATENCY_LAYER_REFLEX\s*=", latency_vars.group(1)), "Reflex must remain unset globally")

require("services.input-remapper.enable = true" in README and "input-remapper" in CONFIG and "services.input-remapper.enable" not in CONFIG, "README must disclose that input-remapper is installed but its daemon is not enabled")
require("Inspect active layers with:" in README and README.find("VK_LOADER_DEBUG=layer vulkaninfo") > README.find("Inspect active layers with:") and README.find("**CS2 / Source 2 note:**") > README.find("VK_LOADER_DEBUG=layer vulkaninfo"), "README layer-inspection command must follow its introduction before the separate CS2 note")
require("[0-9]+x[0-9]+(@[0-9.]+)?" in HOME_NIX, "WuWa monitor parser must accept resolutions with or without a refresh-rate suffix")
mpvpaper_service = (
    HOME_NIX.partition('mpvpaper = lib.mkIf (monitorOutput != "") {')[2]
    .partition('mpvpaper-watchdog = lib.mkIf (monitorOutput != "") {')[0]
)
require(
    re.search(r'"-l"\s+"bottom"', mpvpaper_service) is not None and '"-p"' in mpvpaper_service,
    "mpvpaper must use layer-shell bottom above Serpantinum's background wallpaper surface while retaining auto-pause",
)
require(
    'Description = "Stop the live wallpaper while Brave, Helium, or GameMode is active."' in HOME_NIX
    and 'Description = "Send GameMode state changes through the desktop notification service."' in HOME_NIX,
    "mpvpaper and GameMode unit descriptions must match the active Brave/Helium and desktop-notification integrations",
)
wuwa_auto_script = (
    HOME_NIX.partition('"hypr/scripts/wuwa-auto.sh" = {')[2]
    .partition('"hypr/scripts/auto-translate.sh" = {')[0]
)
auto_translate_script = (
    HOME_NIX.partition('"hypr/scripts/auto-translate.sh" = {')[2]
    .partition('home.file.".local/bin/waybar-temperature.sh" = {')[0]
)
require(
    'CloseNotification u "$notification_id"' in wuwa_auto_script
    and 'NOTIF_MAIN_ID=$(notify-send --print-id --replace-id "$NOTIF_MAIN_ID"' in wuwa_auto_script
    and 'NOTIF_CHOICE_ID=$(notify-send --print-id --replace-id "$NOTIF_CHOICE_ID"' in wuwa_auto_script
    and "dunstctl close" not in wuwa_auto_script
    and 'NOTIF_ID=$(notify-send --print-id --replace-id "$NOTIF_ID"' in auto_translate_script,
    "desktop notification scripts must use server-returned Freedesktop IDs, not Dunst-only commands or hard-coded IDs",
)
gamemode_notify_script = (
    HOME_NIX.partition('gamemodeNotifyScript = pkgs.writeShellScriptBin "gamemode-notify"')[2]
    .partition("'';")[0]
)
require(
    "GameRegistered" in gamemode_notify_script
    and "GameUnregistered" in gamemode_notify_script
    and gamemode_notify_script.count("refresh_wallpaper_watchdog") == 3
    and 'if [[ -n ${lib.escapeShellArg monitorOutput} ]]; then' in gamemode_notify_script
    and "--no-block restart mpvpaper-watchdog.service" in gamemode_notify_script,
    "GameMode D-Bus transitions must asynchronously refresh the live-wallpaper watchdog only when a monitor is configured",
)
hypridle_start = HOME_NIX.index("listener = [")
hypridle_end = HOME_NIX.index("\n  */", hypridle_start)
hypridle_listeners = HOME_NIX[hypridle_start:hypridle_end]


def hypridle_listener_timeout(command: str) -> tuple[int, int] | None:
    """Return the listener position and timeout for one exact action."""
    matches: list[tuple[int, int]] = []
    for listener in re.finditer(r"(?ms)^\s*\{\s*(.*?)^\s*\}", hypridle_listeners):
        body = listener.group(1)
        if command not in body:
            continue
        timeout = re.search(r"(?m)^\s*timeout\s*=\s*(\d+)\s*;", body)
        if timeout is not None:
            matches.append((listener.start(), int(timeout.group(1))))
    return matches[0] if len(matches) == 1 else None


brightness_listener = hypridle_listener_timeout(
    "${pkgs.brightnessctl}/bin/brightnessctl -s set 70%"
)
lock_listener = hypridle_listener_timeout(
    'on-timeout = "${pkgs.hyprlock}/bin/hyprlock";'
)
dpms_listener = hypridle_listener_timeout(
    'on-timeout = "${pkgs.hyprland}/bin/hyprctl dispatch dpms off";'
)
suspend_listener = hypridle_listener_timeout(
    'on-timeout = "${pkgs.systemd}/bin/systemctl suspend";'
)
require(
    brightness_listener is not None and lock_listener is not None
    and dpms_listener is not None and suspend_listener is not None
    and brightness_listener[0] < lock_listener[0] < dpms_listener[0] < suspend_listener[0]
    and brightness_listener[1] < lock_listener[1] < dpms_listener[1] < suspend_listener[1],
    "Hypridle must dim, lock, power off, and suspend in strictly increasing timeout order",
)
require(
    "gpu_device = 1;" in CONFIG and "gpu_device = 1" in CONTRIBUTING
    and "/sys/class/drm/card[0-9]*" in CONTRIBUTING and "cardN" in CONTRIBUTING,
    "GameMode's target-host DRM card index must stay documented and be verified on the target host before changing it",
)
require(
    'name = "scratchterm-float"' in HOME_NIX
    and 'match = { class = "^(pypr-term)$" }' in HOME_NIX
    and 'command = "kitty --class pypr-term"' in HOME_NIX
    and 'class = "pypr-term"' in HOME_NIX,
    "Pypr terminal floating rule must match the configured scratchpad window class",
)
require(
    'XCURSOR_THEME = "Plus-Cursor";' in CONFIG
    and 'XCURSOR_THEME = "Plus-Cursor";' in HOME_NIX
    and 'hl.exec_cmd("hyprctl setcursor Plus-Cursor 20")' in HOME_NIX,
    "system, Home Manager, and Hyprland startup cursor themes must agree",
)
plus_cursor_start = HOME_NIX.find('  plusCursorTheme = pkgs.stdenvNoCC.mkDerivation {')
plus_cursor_end = HOME_NIX.find("\n\n  pywal16Fixed", plus_cursor_start)
plus_cursor_definition = (
    HOME_NIX[plus_cursor_start:plus_cursor_end]
    if plus_cursor_start >= 0 and plus_cursor_end > plus_cursor_start
    else ""
)
require(
    'pkgs.librsvg' in plus_cursor_definition
    and 'pkgs.xcursorgen' in plus_cursor_definition
    and '<path fill="#FFFFFF"' in plus_cursor_definition
    and 'stroke=' not in plus_cursor_definition
    and 'rsvg-convert -w "$size" -h "$size" "$work/plus.svg"' in plus_cursor_definition
    and 'xcursorgen "$work/plus.conf" "$theme/cursors/plus"' in plus_cursor_definition
    and 'ln -sfn plus "$theme/cursors/$alias"' in plus_cursor_definition
    and "Name=Plus-Cursor" in plus_cursor_definition
    and 'name = "Plus-Cursor";' in HOME_NIX
    and 'package = plusCursorTheme;' in HOME_NIX
    and "gtk.enable = true;" in HOME_NIX
    and "x11.enable = true;" in HOME_NIX
    and "pkgs.clickgen" not in plus_cursor_definition,
    "every cursor state must use the same transparent, single-color white plus XCursor without Clickgen",
)
gamemode_renice_match = re.search(r"(?m)^\s*renice\s*=\s*(-?\d+);", CONFIG)
gamemode_comment_start = CONFIG.find("# Three components can change CPU scheduling/priority")
gamemode_comment_end = CONFIG.find("networking.hostName", gamemode_comment_start)
gamemode_comment_raw = (
    CONFIG[gamemode_comment_start:gamemode_comment_end]
    if gamemode_comment_start >= 0 and gamemode_comment_end > gamemode_comment_start
    else ""
)
# Join wrapped comment lines before checking the semantic description; source formatting
# should not make the regression depend on where a comment happens to wrap.
gamemode_comment = " ".join(
    re.sub(r"^\s*#\s?", "", line).strip()
    for line in gamemode_comment_raw.splitlines()
)
if gamemode_renice_match:
    gamemode_renice = int(gamemode_renice_match.group(1))
    applied_nice = -gamemode_renice
    nice_direction = (
        "lowering CPU scheduling priority" if applied_nice > 0
        else "raising CPU scheduling priority" if applied_nice < 0
        else "leaving CPU scheduling priority unchanged"
    )
    expected_nice = f"nice value ({applied_nice:+d})"
else:
    nice_direction = expected_nice = ""
require(
    gamemode_renice_match is not None
    and expected_nice in gamemode_comment
    and nice_direction in gamemode_comment,
    "GameMode comment must match the configured renice value and its CPU-priority direction",
)

package_start = CONFIG.find("environment.systemPackages = with pkgs; [")
package_end = CONFIG.find("\n  ];", package_start)
require(package_start >= 0 and package_end > package_start, "system package list must remain discoverable for the Steam ownership check")
if package_start >= 0 and package_end > package_start:
    require("\n    steam\n" not in CONFIG[package_start:package_end], "Steam must not be redundantly listed in environment.systemPackages")
    require("\n    bibata-cursors\n" not in CONFIG[package_start:package_end], "the original Bibata theme must not be separately exposed as a system cursor choice")
require("programs.steam.enable = true;" in CONFIG, "Steam must remain enabled through programs.steam.enable")

# 2026-11-24 host gaming and maintenance feature wave: pin the new settings so
# later edits cannot silently regress them.
require(
    '"ntsync"' in CONFIG and 'KERNEL=="ntsync"' in CONFIG,
    "NTSync kernel-module loading and its udev permission rule must remain enabled together",
)
require(
    'MESA_SHADER_CACHE_MAX_SIZE = "12G";' in CONFIG,
    "the Mesa shader-cache ceiling must stay pinned at 12G",
)
require(
    "boot.loader.systemd-boot.configurationLimit = 20;" in CONFIG,
    "the systemd-boot entry limit must stay bounded at 20",
)
require(
    "services.smartd.enable = true;" in CONFIG
    and "notifications.mail.enable = false;" in CONFIG,
    "S.M.A.R.T. monitoring must stay enabled with journal-only notifications",
)
require("services.fwupd.enable = true;" in CONFIG, "fwupd must stay enabled for LVFS firmware updates")
require(
    "programs.steam.extraCompatPackages = [ pkgs.proton-ge-bin ];" in CONFIG,
    "GE Proton must stay pinned declaratively through programs.steam.extraCompatPackages",
)
require(
    "### Host gaming and maintenance feature wave — 2026-11-24" in CHANGELOG,
    "the 2026-11-24 feature wave must stay recorded in the Unreleased changelog",
)
require(
    "workflow_dispatch:" in FULL_SYSTEM_WORKFLOW and "cron: '0 5 * * 2'" in FULL_SYSTEM_WORKFLOW,
    "the full-system build workflow must keep manual dispatch and the weekly Tuesday 05:00 UTC schedule",
)
require(
    ".github/workflows/full-system-build.yml" in RELEASING,
    "the full-system build workflow must be documented in the release allowlist",
)

# 2026-11-24 second feature wave: gamescope session, GameMode/PPD wrapper,
# BBR3, I/O scheduler rules, wlsunset, VM backup, and the gaming guide.
# Keep the unused LTS recovery specialisation out of the default system build.
require(
    "specialisation.lts-kernel.configuration" not in CONFIG
    and "linuxPackages-cachyos-lts" not in CONFIG,
    "the unnecessary CachyOS LTS recovery kernel specialisation must stay removed",
)
require(
    "bbr3 = true;" in FLAKE
    and '"tcp_bbr"' not in CONFIG
    and '"net.ipv4.tcp_congestion_control" = "bbr";' in CONFIG
    and '"net.core.default_qdisc" = "fq";' in CONFIG,
    "BBRv3 must be built in by the pinned CachyOS derivation and selected with fq",
)
require(
    "kernelKcfi = lib.mkOption" in HOST_SETTINGS
    and "default = false;" in HOST_SETTINGS
    and "inherit kcfi;" in FLAKE,
    "KCFI must be opt-in while AutoFDO remains disabled",
)
require(
    'ATTR{queue/rotational}=="1", ATTR{queue/scheduler}="bfq"' in CONFIG
    and 'ATTR{queue/rotational}=="0", ATTR{queue/scheduler}="${config.kumutuk.host.nvmeScheduler}"' in CONFIG
    and 'default = "none";' in HOST_SETTINGS
    and '"adios"' in HOST_SETTINGS,
    "NVMe must default to none while exposing the compiled ADIOS option",
)
require(
    "programs.steam.gamescopeSession" in CONFIG and '"--immediate-flips"' in CONFIG,
    "the Gamescope Steam session must remain an additional greetd session entry",
)
require(
    "host-profile game-start" in CONFIG
    and "host-profile game-end" in CONFIG
    and "scxctl restore" in HOST_PROFILE
    and "scxctl switch --mode gaming" in HOST_PROFILE
    and "scxctl switch --mode lowlatency" in HOST_PROFILE
    and "scxctl switch --mode server" in HOST_PROFILE
    and "both the PPD profile and sched_ext policy" in CONFIG
    and "game-start" in HOST_PROFILE_TEST
    and "game-end" in HOST_PROFILE_TEST,
    "GameMode must delegate to the tested shared PPD/scx-loader profile manager",
)
require(
    '"priority.session" = 2200;' in CONFIG
    and '"priority.session" = 1000;' in CONFIG
    and "52-headphone-default-priority" in CONFIG
    and "wpctl clear-default" in GAMING_DOC,
    "WirePlumber must prefer analog headphones while preserving the monitor no-suspend rule",
)
require("nix-output-monitor" in CONFIG, "nix-output-monitor must remain in the system profile")
require(
    "services.wlsunset" in HOME_NIX
    and "enable = false;" in HOME_NIX
    and "temperature.night = 4000;" in HOME_NIX
    and "Night-colour shifting is intentionally disabled" in HOME_NIX,
    "the wlsunset declaration must remain disabled while retaining its documented opt-in values",
)
require(
    "### LTS recovery kernel, gamescope session, and VM backup wave — 2026-11-24" in CHANGELOG,
    "the 2026-11-24 second feature wave must stay recorded in the Unreleased changelog",
)
require(
    "# Gaming guide" in GAMING_DOC
    and "PROTON_NO_NTSYNC=1 %command%" in GAMING_DOC
    and "programs.steam.extraCompatPackages = [ pkgs.proton-ge-bin ]" in GAMING_DOC,
    "the gaming guide must keep the NTSync per-game opt-out and the declarative GE Proton reference",
)
require(
    "scripts/backup-vm.sh" in GAMING_DOC
    and "qemu-img check" in (ROOT / "scripts/backup-vm.sh").read_text(encoding="utf-8")
    and "sha256sum -c" in (ROOT / "scripts/backup-vm.sh").read_text(encoding="utf-8")
    and "BACKUP_RETENTION_COUNT" in (ROOT / "scripts/backup-vm.sh").read_text(encoding="utf-8")
    and "findmnt" in AUTOMATED_VM_BACKUP
    and "BACKUP_TARGET_UUID" in AUTOMATED_VM_BACKUP
    and "test-automated-vm-backup.sh" in CHECK_WORKFLOW
    and 'OnCalendar = "Sun 04:00";' in CONFIG,
    "VM backup must verify offline qcow2 data and external disk identity before rotating copies",
)
require(
    "benchmark-capture.sh" in GAMING_DOC
    and "benchmark-report.py" in GAMING_DOC
    and "frametime_p99_ms" in BENCHMARK_REPORT
    and "one_percent_low_fps" in BENCHMARK_REPORT
    and "python3 scripts/test-benchmark-report.py" in CHECK_WORKFLOW,
    "benchmark capture and MangoHud FPS/1% low/frametime report must remain tested",
)

# 2026-11-24 third feature wave: VFIO health script, sched_ext policy option,
# clipboard menu, and pre-commit hooks. Pin the wiring so later edits cannot
# silently regress it.
require(
    "scripts/vfio-health.sh" in GAMING_DOC,
    "the gaming guide must reference the VFIO health script",
)
require(
    "sched_ext policy scx-loader starts by default" in HOST_SETTINGS
    and '"scx_lavd"' in HOST_SETTINGS
    and '"scx_cake"' in HOST_SETTINGS
    and '"scx_p2pq"' in HOST_SETTINGS,
    "the host-settings scheduler enum must keep the rustscheds policy names",
)
require(
    "VFIO_HEALTH_SYS_ROOT" in VFIO_HEALTH
    and "restoring the GPU to the host" in VFIO_HEALTH
    and 'virsh domstate "$VM_NAME"' in VFIO_HEALTH
    and 'elif [ "$vm_state" != "shut off" ]; then' in VFIO_HEALTH
    and "qemu-img check skipped because VM" in VFIO_HEALTH
    and "run_health running" in VFIO_HEALTH_TEST
    and "run_health query-error" in VFIO_HEALTH_TEST
    and "qemu-img must never inspect a disk while its VM is running" in VFIO_HEALTH_TEST,
    "the VFIO health script must inspect qcow2 files only after virsh confirms the VM is shut off, with running/unknown-state regressions",
)
require(
    # 2026-11-25 Serpantinum integration: the clipboard overlay replaced the
    # Rofi cliphist picker; the same cliphist history is fed by the dual
    # text/image wl-paste watchers the shell itself deploys.
    'mainMod .. " + B"' in HOME_NIX
    and "serpantinum msg toggle clipboard" in HOME_NIX
    and "wl-paste --type text --watch cliphist store" in HOME_NIX
    and "wl-paste --type image --watch cliphist store" in HOME_NIX
    and "cliphist list | rofi" not in HOME_NIX,
    "the Serpantinum clipboard overlay must stay bound (mainMod + B) with the dual cliphist watchers",
)
require(
    "pre-commit run --all-files" in PRE_COMMIT_CONFIG
    and "nixfmt" in PRE_COMMIT_CONFIG
    and "shellcheck" in PRE_COMMIT_CONFIG
    and "statix" in PRE_COMMIT_CONFIG
    and 'for file; do bash -n "$file" || exit; done' in PRE_COMMIT_CONFIG,
    "the pre-commit config must keep the dev-shell hook set",
)
require(
    "### VFIO health, scheduler option, and pre-commit wave — 2026-11-24" in CHANGELOG,
    "the 2026-11-24 third feature wave must stay recorded in the Unreleased changelog",
)

# 2026-11-24 fourth feature wave: Windows 11 template, read-only virtiofs share,
# audit-safe USBGuard, and the Cachix activation path. Pin the wiring so later
# edits cannot silently regress it.
WIN11_XML_TEXT = (ROOT / "vm-xml/win11.xml").read_text(encoding="utf-8")
win11_root = ET.parse(ROOT / "vm-xml/win11.xml").getroot()
require(
    (ROOT / "vm-xml/win11.xml").is_file()
    and win11_root.findtext("name") == "win11"
    and "baf3246e-2397-416f-836c-6c34dd219060" in WIN11_XML_TEXT
    and "microsoft.com/win/11" in WIN11_XML_TEXT
    and "edk2-x86_64-secure-code.fd" in WIN11_XML_TEXT
    and "win11_VARS.fd" in WIN11_XML_TEXT
    and "<smm state='on'/>" in WIN11_XML_TEXT
    and "name='secure-boot'" in WIN11_XML_TEXT
    and "Win11_24H2_English_x64.iso" in WIN11_XML_TEXT
    and "win11.qcow2" in WIN11_XML_TEXT
    and "win10.xml" not in WIN11_XML_TEXT.replace("win11", ""),
    "the Windows 11 template must keep its distinct identity, Secure Boot firmware, SMM, and its own disk/ISO paths",
)
win10_xml_root = ET.fromstring(VM_XML_TEXT)
win10_share_policy = {
    filesystem.find("target").get("dir"): (
        filesystem.find("source").get("dir"),
        filesystem.find("readonly") is not None,
    )
    for filesystem in win10_xml_root.findall("./devices/filesystem[@type='mount']")
}
win11_share_policy = {
    filesystem.find("target").get("dir"): (
        filesystem.find("source").get("dir"),
        filesystem.find("readonly") is not None,
    )
    for filesystem in win11_root.findall("./devices/filesystem[@type='mount']")
}
expected_win10_share_policy = {
    "host-share": ("/mnt/media/win-share", False),
    "home-localhost": ("/home/localhost", False),
    "etc-root": ("/etc", True),
    "etc-nixos": ("/etc/nixos", False),
    "nix-store": ("/nix/store", True),
}
require(
    win10_share_policy == expected_win10_share_policy
    and win11_share_policy == {"host-share": ("/mnt/media/win-share", True)}
    and "virtualisation.libvirtd.qemu.vhostUserPackages = [" in CONFIG
    and "pkgs.virtiofsd" in CONFIG
    and '"d /mnt/media/win-share 0755 root root -"' in CONFIG
    and "home-localhost" in README
    and "etc-nixos" in README
    and "nix-store" in README
    and "read-write" in README
    and "read-only" in README
    and "virtualisation.libvirtd.qemu.vhostUserPackages" in README
    and "/mnt/media/win-share" in GAMING_DOC,
    "Win10 five-share and Win11 read-only VirtIOFS contracts must match the host daemon configuration and docs",
)
require(
    "services.usbguard = {" in CONFIG
    and 'implicitPolicyTarget = if config.kumutuk.host.usbguardMode == "enforce" then "block" else "allow";' in CONFIG
    and 'presentDevicePolicy = "keep";' in CONFIG
    and 'default = "audit";' in HOST_SETTINGS
    and "audit-safe" in README,
    "USBGuard must stay in the audit-safe allow/keep mode with the README enforcement roadmap",
)
CACHE_WORKFLOW = (ROOT / ".github/workflows/cache.yml").read_text(encoding="utf-8")
MAIN_KERNEL_CACHE_WORKFLOW = (ROOT / ".github/workflows/cache-main-kernel.yml").read_text(encoding="utf-8")
CACHE_URL = "https://kumutuk-nixos-hyprland-vfio.cachix.org"
CACHE_KEY = (
    "kumutuk-nixos-hyprland-vfio.cachix.org-1:"
    "wgWsd619A9+2Mj+iEDABPbnIB1YqJnVJWt2D7Bv9JTQ="
)
cache_doc_requirements = [
    ("README maintainer-cache heading", "Maintainer binary cache (Cachix) activation" in README),
    ("README write-token reference", "CACHIX_AUTH_TOKEN" in README),
    ("README manual EAC cache workflow", "CachyOS EAC kernel binary cache (manual)" in README),
    ("publisher cachix-action", "cachix-action" in CACHE_WORKFLOW),
    ("publisher token secret", "secrets.CACHIX_AUTH_TOKEN" in CACHE_WORKFLOW),
    ("publisher official-artifact description", "official CachyOS EAC artifacts" in CACHE_WORKFLOW),
    ("publisher pinned EAC version", "EXPECTED_EAC_VERSION: 7.3.7-2" in CACHE_WORKFLOW),
    ("publisher pinned EAC kernel filename", "EXPECTED_KERNEL_FILENAME: linux-cachyos-eac-7.3.7-2-x86_64.pkg.tar.zst" in CACHE_WORKFLOW),
    ("publisher pinned EAC headers filename", "EXPECTED_HEADERS_FILENAME: linux-cachyos-eac-headers-7.3.7-2-x86_64.pkg.tar.zst" in CACHE_WORKFLOW),
    ("publisher pinned EAC kernel SHA-256", "EXPECTED_KERNEL_HASH: sha256-F0tSYYjsobYz0JxiVoXHLpS7inQElZCSAFJGyK2CUT8=" in CACHE_WORKFLOW),
    ("publisher pinned EAC headers SHA-256", "EXPECTED_HEADERS_HASH: sha256-KTaJTo9D6PPK6Am0BeDYnh1IfO2i34+rwHSuJUw6U4I=" in CACHE_WORKFLOW),
    ("publisher upstream CachyOS updater User-Agent", 'user_agent = "https://github.com/xddxdd/nix-cachyos-kernel updater"' in CACHE_WORKFLOW),
    ("publisher uses official CachyOS archive for pinned EAC kernel/header packages", 'repo_url = "https://archive.cachyos.org/archive/cachyos"' in CACHE_WORKFLOW),
    ("publisher rejects HTML and validates both Zstandard archives", 'response.headers.get_content_type()' in CACHE_WORKFLOW and '120 * 1024 * 1024' in CACHE_WORKFLOW and '16 * 1024 * 1024' in CACHE_WORKFLOW and '128 * 1024 * 1024' in CACHE_WORKFLOW and 'magic=b' in CACHE_WORKFLOW),
    ("publisher verifies both detached signatures before comparing hashes", 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_KERNEL_FILENAME.sig"' in CACHE_WORKFLOW and 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"' in CACHE_WORKFLOW and CACHE_WORKFLOW.index('gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"') < CACHE_WORKFLOW.index('actual_kernel_hash="$(cat "$RUNNER_TEMP/cachyos-eac-kernel.sha256")"')),
    ("publisher validates authenticated kernel hash", "Authentic CachyOS EAC kernel archive hash differs from the pinned Nix hash" in CACHE_WORKFLOW),
    ("publisher validates authenticated headers hash", "Authentic CachyOS EAC headers archive hash differs from the pinned Nix hash" in CACHE_WORKFLOW),
    ("publisher does not depend on mutable CachyOS package database", "cachyos.db" not in CACHE_WORKFLOW),
    (
        "read-only EAC verification workflow uses the same pinned header gate",
        "EXPECTED_EAC_VERSION: 7.3.7-2" in KERNEL_BUILD
        and "EXPECTED_KERNEL_HASH: sha256-F0tSYYjsobYz0JxiVoXHLpS7inQElZCSAFJGyK2CUT8=" in KERNEL_BUILD
        and "EXPECTED_HEADERS_HASH: sha256-KTaJTo9D6PPK6Am0BeDYnh1IfO2i34+rwHSuJUw6U4I=" in KERNEL_BUILD
        and 'user_agent = "https://github.com/xddxdd/nix-cachyos-kernel updater"' in KERNEL_BUILD
        and 'repo_url = "https://archive.cachyos.org/archive/cachyos"' in KERNEL_BUILD
        and 'response.headers.get_content_type()' in KERNEL_BUILD
        and '16 * 1024 * 1024' in KERNEL_BUILD
        and '128 * 1024 * 1024' in KERNEL_BUILD
        and "Authentic CachyOS EAC kernel archive hash differs from the pinned Nix hash" in KERNEL_BUILD
        and "Authentic CachyOS EAC headers archive hash differs from the pinned Nix hash" in KERNEL_BUILD
        and 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_KERNEL_FILENAME.sig"' in KERNEL_BUILD
        and 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"' in KERNEL_BUILD
        and "gpg --batch --verify" in KERNEL_BUILD
        and KERNEL_BUILD.index('gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"') < KERNEL_BUILD.index('actual_kernel_hash="$(cat "$RUNNER_TEMP/cachyos-eac-kernel.sha256")"')
        and "cachyos.db" not in KERNEL_BUILD,
    ),
    ("publisher EAC kernel outputs selector", ".#cachyos-eac-kernel^*" in CACHE_WORKFLOW),
    ("publisher signed bootloader output", ".#cachyos-eac-systemd-boot" in CACHE_WORKFLOW),
    ("publisher public CA output", ".#cachyos-eac-signing-key" in CACHE_WORKFLOW),
    ("publisher EAC specialisation version", 'specialisation."eac-cachyos-signed".configuration.boot.kernelPackages.kernel.version' in CACHE_WORKFLOW),
    ("publisher linux-cachyos-eac name", "linux-cachyos-eac" in CACHE_WORKFLOW),
    ("publisher systemd-boot EFI filename", "systemd-bootx64.efi" in CACHE_WORKFLOW),
    ("publisher upstream EFI signature verification", "sbverify --cert" in CACHE_WORKFLOW),
    ("publisher kernel outputs", "kernel_outputs" in CACHE_WORKFLOW),
    ("publisher kernel paths are whitespace-separated", "paste -sd ' ' -" in CACHE_WORKFLOW and "kernel_outputs=%s\\n" in CACHE_WORKFLOW and "kernel_outputs<<EOF" not in CACHE_WORKFLOW),
    (
        "publisher verifies every EAC path after Cachix post-push",
        "verify-cache:" in CACHE_WORKFLOW
        and "needs: push-kernel" in CACHE_WORKFLOW
        and "KERNEL_OUTPUTS: ${{ needs.push-kernel.outputs.kernel_outputs }}" in CACHE_WORKFLOW
        and "nix path-info --store" in CACHE_WORKFLOW,
    ),
    ("publisher pathsToPush", "pathsToPush" in CACHE_WORKFLOW),
    ("verification workflow read-only Cachix", "Cachix EAC cache (read-only)" in KERNEL_BUILD),
    ("README EAC_KERNEL command", "EAC_KERNEL" in README),
    ("README EAC_BOOT command", "EAC_BOOT" in README),
    ("README EAC_CA command", "EAC_CA" in README),
    ("README EAC specialisation", 'specialisation."eac-cachyos-signed"' in README),
    ("Cachix guide EAC package", "linux-cachyos-eac" in CACHE_GUIDE),
    ("Cachix guide daily kernel", "daily kernel" in CACHE_GUIDE),
    ("Cachix guide primary/default kernel", "primary/default kernel" in CACHE_GUIDE),
    ("Cachix guide EAC version", "7.3.7-2" in CACHE_GUIDE),
    ("Cachix guide EFI signature verification", "sbverify --cert" in CACHE_GUIDE),
    ("Cachix guide documents separate main-kernel publisher", "CachyOS main kernel binary cache (manual)" in CACHE_GUIDE and "cache-main-kernel.yml" in CACHE_GUIDE),
    ("Cachix guide documents the EAC-only publisher boundary", "build or publish the primary daily kernel" in CACHE_GUIDE),
    ("Cachix store-path signature explanation", "Cachix signatures authenticate Nix store paths only" in CACHE_GUIDE),
    ("README read-only Nix build command", "nix build --no-link --print-out-paths" in README),
    ("publisher Cachix URL", CACHE_URL in CACHE_WORKFLOW),
    ("publisher Cachix store signing key", CACHE_KEY in CACHE_WORKFLOW),
    ("main-kernel publisher workflow is manual", "workflow_dispatch:" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher uses the default kernel output", ".#cachyos-main-kernel" in MAIN_KERNEL_CACHE_WORKFLOW and ".#cachyos-main-kernel^*" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher falls back to local builds for cache misses", MAIN_KERNEL_CACHE_WORKFLOW.count("nix --accept-flake-config build --fallback") == 2),
    ("main-kernel publisher accepts configured Cachix substituters", MAIN_KERNEL_CACHE_WORKFLOW.count("--accept-flake-config") == 6),
    ("main-kernel alias directly tracks the NixOS-selected kernel", "self," in FLAKE and "cachyos-main-kernel = self.nixosConfigurations.nixos.config.boot.kernelPackages.kernel;" in FLAKE),
    ("main-kernel publisher proves it matches the evaluated default derivation", "cache_drv" in MAIN_KERNEL_CACHE_WORKFLOW and "selected_drv" in MAIN_KERNEL_CACHE_WORKFLOW and 'if [[ "$cache_drv" != "$selected_drv" ]]' in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher pins the expected profile identity", "linux-cachyos-rt-bore-lto-scx-test" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher checks all three kernel outputs", '"${#kernel_output_paths[@]}" -ne 3' in MAIN_KERNEL_CACHE_WORKFLOW and "paste -sd ' ' -" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher excludes EAC and firmware artifacts", "cachyos-eac" not in MAIN_KERNEL_CACHE_WORKFLOW and "systemd-boot" not in MAIN_KERNEL_CACHE_WORKFLOW and "sbverify" not in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher excludes full system build", "config.system.build.toplevel" not in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher uses the configured Cachix token", "secrets.CACHIX_AUTH_TOKEN" in MAIN_KERNEL_CACHE_WORKFLOW and "cachix-action" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher verifies paths after the Cachix post-push", "verify-cache:" in MAIN_KERNEL_CACHE_WORKFLOW and "needs: push-kernel" in MAIN_KERNEL_CACHE_WORKFLOW and "nix path-info --store" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher protects flake.lock", "git diff --quiet -- nixos/flake.lock" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("publisher manual workflow label", "CachyOS EAC kernel binary cache (manual)" in CACHE_WORKFLOW),
    ("publisher excludes full system toplevel", "config.system.build.toplevel" not in CACHE_WORKFLOW),
    ("publisher excludes LSFG-VK", "lsfg-vk-v2" not in CACHE_WORKFLOW),
    ("publisher excludes MAKO", "mako-renderer" not in CACHE_WORKFLOW),
    ("changelog kernel-only publisher scope", "Cachix kernel-only push re-scope" in CHANGELOG),
    ("changelog cache activation", "Cachix kernel cache activated" in CHANGELOG),
    ("README Cachix URL", CACHE_URL in README),
    ("Flake Cachix URL", CACHE_URL in FLAKE),
    ("NixOS daemon Cachix URL", CACHE_URL in CONFIG),
    ("README daemon-owned trusted-public-keys", "trusted-public-keys" in README),
    ("Flake does not own Cachix signing trust", CACHE_KEY not in FLAKE),
    ("Flake does not set restricted extra-trusted-public-keys", "extra-trusted-public-keys" not in FLAKE),
    ("NixOS daemon owns Cachix signing key", CACHE_KEY in CONFIG),
    ("verification workflow Cachix URL", CACHE_URL in KERNEL_BUILD),
    ("verification workflow Cachix signing key", CACHE_KEY in KERNEL_BUILD),
    ("full-system workflow Cachix URL", CACHE_URL in FULL_SYSTEM_WORKFLOW),
    ("full-system workflow Cachix signing key", CACHE_KEY in FULL_SYSTEM_WORKFLOW),
    ("verification workflow exact read-only cache label", "Cachix EAC cache (read-only)" in KERNEL_BUILD),
    ("full-system workflow read-only main-kernel cache consumption", "Consume the project's Cachix main-kernel cache (read-only)" in FULL_SYSTEM_WORKFLOW and "cache-main-kernel.yml" in FULL_SYSTEM_WORKFLOW),
    ("changelog read-only CI cache note", "CI read-only kernel cache consumption" in CHANGELOG),
]
cache_doc_failures = [name for name, passed in cache_doc_requirements if not passed]
if cache_doc_failures:
    print(
        "DEBUG: failed Cachix/EAC documentation conditions: "
        + "; ".join(cache_doc_failures),
        file=sys.stderr,
    )
require(
    not cache_doc_failures,
    "the README and Cachix guide must describe official prebuilt EAC binaries, verify upstream EFI signatures before publishing, exclude the daily kernel, and preserve daemon-owned Cachix trust plus read-only CI consumption",
)

kernel_summary = next(
    (line for line in README.splitlines() if line.startswith("| Kernel |")),
    "",
)
validation_cache_note = next(
    (
        line
        for line in README.splitlines()
        if "Main RT-Bore-LTO kernel, official CachyOS EAC binary selection, and active Flake lock" in line
    ),
    "",
)
require(
    "linux-cachyos-rt-bore-lto-scx-test" in kernel_summary
    and "NR_CPUS=128" in kernel_summary
    and "primary/default kernel" in kernel_summary
    and "eac-cachyos-signed" in kernel_summary
    and "Bpfland 1.1.5" in validation_cache_note
    and "retried" in validation_cache_note
    and "official upstream prebuilt" in validation_cache_note
    and "Secure Boot key enrollment" in validation_cache_note,
    "README kernel summary and current validation note must identify the boot-tested primary kernel and distinguish its host smoke test from the still-pending EAC build/cache",
)
require(
    "### Windows 11 template and Windows VirtIOFS shares" in README
    and "Windows 11 template" in INSTALLATION
    and "win11.qcow2" in INSTALLATION
    and "Windows 11 template" in GAMING_DOC
    and "baf3246e-2397-416f-836c-6c34dd219060" in UUID_DOC,
    "README, INSTALLATION, GAMING, and the UUID document must cover the Windows 11 template",
)
require(
    "### Windows 11 template, virtiofs share, and USBGuard wave — 2026-11-24" in CHANGELOG,
    "the 2026-11-24 fourth feature wave must stay recorded in the Unreleased changelog",
)

home_packages_match = re.search(
    r"(?ms)^  home\.packages = with pkgs; \[(.*?)^  \];",
    HOME_NIX,
)
require(
    home_packages_match is not None
    and re.search(r"(?m)^\s*eza\s*$", home_packages_match.group(1)) is None
    and re.search(r"(?m)^    eza = \{\s*\n      enable = true;", HOME_NIX) is not None,
    "eza must be owned by programs.eza.enable and must not be repeated in home.packages",
)
require(
    "fzf, git, and Kitty intentionally remain available in the system profile too" in HOME_NIX,
    "the system-profile fzf/git/Kitty entries must remain explicitly intentional",
)
require(
    "records for audits 1–4 are not retained" in CHANGELOG
    and "intentionally unnumbered" in CHANGELOG,
    "CHANGELOG must explain the retained audit-numbering gap and unnumbered 3 November cross-check",
)

require("docs/OPTISCALER.md" in README and "OptiScaler" in README, "README must link the optional OptiScaler Proton guide")
require("docs/OPTISCALER.md" in INSTALLATION, "installation guide must point to the optional per-game OptiScaler instructions")
require("OptiScaler v0.9.4" in OPTISCALER_DOC and "575cb4df866116093df75af607e37fd70e10f5163e0f23fd5c804142e80ef0ad" in OPTISCALER_DOC, "OptiScaler guide must pin the official stable release asset and SHA-256")
require('WINEDLLOVERRIDES="dxgi=n,b" %command%' in OPTISCALER_DOC, "OptiScaler guide must include the official Proton DXGI override")
require("RX 6700 XT" in OPTISCALER_DOC and "RDNA2" in OPTISCALER_DOC and "FSR 4.1.1" in OPTISCALER_DOC, "OptiScaler guide must explain the target GPU FSR 4.1.1 limitation")
require("anti-cheat" in OPTISCALER_DOC.lower() and "do not use" in OPTISCALER_DOC.lower(), "OptiScaler guide must retain the upstream anti-cheat warning")
require("LSFG-VK" in OPTISCALER_DOC and "simultaneously" in OPTISCALER_DOC.lower(), "OptiScaler guide must warn against stacking frame-generation paths")
require("OptiScaler" not in CONFIG and "OptiScaler" not in HOME_NIX, "OptiScaler must remain an optional game-local tool, not a global NixOS/Home Manager injection")
require("docs/OPTISCALER-MANAGER.md" in README and "OptiScaler Manager" in README, "README must link the optional OptiScaler manager guide")
require("docs/OPTISCALER-MANAGER.md" in INSTALLATION and "scripts/optiscaler_manager.py" in OPTISCALER_MANAGER_DOC, "installation and manager guides must point to the optional helper")
require("scripts/optiscaler_manager.py" in OPTISCALER_MANAGER_DOC and "scripts/test-optiscaler-manager.py" in OPTISCALER_MANAGER_DOC, "manager guide must document the helper and its offline test")
require("releases/latest" in OPTISCALER_MANAGER_SCRIPT and "prerelease" in OPTISCALER_MANAGER_SCRIPT.lower() and "draft" in OPTISCALER_MANAGER_SCRIPT.lower(), "OptiScaler manager must query only the official stable-release endpoint")
require("PINNED_SHA256" in OPTISCALER_MANAGER_SCRIPT and "575cb4df866116093df75af607e37fd70e10f5163e0f23fd5c804142e80ef0ad" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must retain the pinned v0.9.4 SHA-256")
require("validate_archive_member" in OPTISCALER_MANAGER_SCRIPT and "MAX_EXTRACTED_BYTES" in OPTISCALER_MANAGER_SCRIPT and "total_size" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must validate archive paths and preflight the extracted-size limit")
require("require_regular_backup" in OPTISCALER_MANAGER_SCRIPT and "safe_backup_path" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must validate backup files and reject unsafe backup paths before mutation")
require("def game_operation_lock" in OPTISCALER_MANAGER_SCRIPT and "fcntl.flock" in OPTISCALER_MANAGER_SCRIPT and "LOCK_EX | fcntl.LOCK_NB" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler must use a fail-fast per-game file lock")
for command_name in ("command_install", "command_status", "command_rollback", "command_remove"):
    command_match = re.search(rf"(?ms)^def {command_name}\(.*?(?=^def |\Z)", OPTISCALER_MANAGER_SCRIPT)
    require(command_match is not None and "with game_operation_lock(game_dir):" in command_match.group(0),
            f"OptiScaler {command_name} must hold the per-game operation lock")
require("Could not preserve original game-file backup" in OPTISCALER_MANAGER_SCRIPT and
        OPTISCALER_MANAGER_SCRIPT.index("Could not preserve original game-file backup") <
        OPTISCALER_MANAGER_SCRIPT.index('old_rollback = backup_dir / ".rollback-previous"'),
        "OptiScaler must finish original-file backups before rotating the previous rollback")
require("automatic restoration was " in OPTISCALER_MANAGER_SCRIPT and "incomplete" in OPTISCALER_MANAGER_SCRIPT and "remove-transaction-" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must retain recovery data and roll back partial install/removal failures")
require("--confirm-offline-singleplayer" in OPTISCALER_MANAGER_SCRIPT and "Type INSTALL" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must require explicit offline-game and interactive install confirmation")
require("--replace-existing" in OPTISCALER_MANAGER_SCRIPT and "rollback_available" in OPTISCALER_MANAGER_SCRIPT and "remove_installation" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must require explicit conflict replacement and provide rollback/removal")
require("scripts/test-optiscaler-manager.py" in CONTRIBUTING and "scripts/test-optiscaler-manager.py" in CHECK_WORKFLOW, "OptiScaler manager regression tests must be documented and run in normal CI")
require("python3 scripts/test-optiscaler-manager.py" in README, "README full validation sequence must run the OptiScaler manager regression suite")
require("independent, nonofficial third-party helper" in OPTISCALER_DOC and "not developed by or affiliated with OptiScaler upstream" in OPTISCALER_DOC, "OptiScaler guide must identify the repository manager as independent and nonofficial")
require("symbolic links, hard links, reparse points" in OPTISCALER_MANAGER_DOC and "Unix special files" in OPTISCALER_MANAGER_DOC and "state JSON root" in OPTISCALER_MANAGER_DOC, "manager guide must document pre-extraction member types and state validation")
require("def parse_archive_listing" in OPTISCALER_MANAGER_SCRIPT and '"Symbolic Link"' in OPTISCALER_MANAGER_SCRIPT and '"Hard Link"' in OPTISCALER_MANAGER_SCRIPT and '"Reparse Point"' in OPTISCALER_MANAGER_SCRIPT and "def validate_state_document" in OPTISCALER_MANAGER_SCRIPT, "manager must preflight archive links and validate state")
require(
    "tempfile.NamedTemporaryFile" in OPTISCALER_MANAGER_SCRIPT
    and "dir=destination_dir" in OPTISCALER_MANAGER_SCRIPT
    and "os.replace(partial, destination)" in OPTISCALER_MANAGER_SCRIPT
    and "test_concurrent_release_downloads_use_distinct_temporary_files" in OPTISCALER_MANAGER_TEST,
    "OptiScaler downloads must use per-transfer cache temp files and a concurrent regression test",
)
require(all(name in OPTISCALER_MANAGER_TEST for name in ("test_archive_links_and_special_files_are_rejected_before_extraction", "test_load_state_rejects_non_object_json_roots", "test_load_state_validates_nested_schema_paths_hashes_and_flags")), "manager tests must cover archive entry types and malformed state JSON")
require("def pci_class_code" in VM_XML_SYNC and "lspci" in VM_XML_SYNC and '"0300", "0302", "0380"' in VM_XML_SYNC and '"0401", "0403"' in VM_XML_SYNC and "same PCI domain:bus:slot" in VM_XML_SYNC, "manual VM XML sync must verify PCI classes and same-slot pairing")
require('cat > "$MOCK_BIN/lspci"' in MANUAL_VM_BOOTSTRAP_TEST and "class=0300" in MANUAL_VM_BOOTSTRAP_TEST and "class=0403" in MANUAL_VM_BOOTSTRAP_TEST, "manual VM bootstrap regression must mock lspci after the sync helper gained PCI-class checks")
require("different physical slots" in VM_XML_SYNC_TEST and "gpu_class=gpu_class" in VM_XML_SYNC_TEST and "audio_class=audio_class" in VM_XML_SYNC_TEST, "VM XML sync tests must reject wrong PCI classes and different slots")
require("scripts/sync-vm-xml.py" in RELEASING and "scripts/test-vm-xml-sync.py" in RELEASING and "scripts/sync-vm-xml.py" in RELEASE_WORKFLOW and "scripts/test-vm-xml-sync.py" in RELEASE_WORKFLOW, "release policy must document the out-of-flake VM XML sync helper and test allowlist")
manual_attestation_input = RELEASE_WORKFLOW.partition("      target_host_validated:")[2].partition("\npermissions:")[0]
release_guard = RELEASE_WORKFLOW.partition("- name: Require successful CI and a current-enough full-system build")[2].partition("- name: Find previous version tag")[0]
require(
    "target_host_validated:" in RELEASE_WORKFLOW
    and "type: boolean" in manual_attestation_input
    and "default: false" in manual_attestation_input
    and "TARGET_HOST_VALIDATED: ${{ inputs.target_host_validated }}" in RELEASE_WORKFLOW
    and "GITHUB_REF" in release_guard
    and '"refs/heads/main"' in release_guard
    and 'TARGET_HOST_VALIDATED" == "true"' in release_guard
    and "manual target-host validation attestation" in release_guard
    and "including install.sh when changed" in manual_attestation_input
    and "including an `install.sh` change" in RELEASING
    and "non-allowlisted post-build changed-path" in RELEASING
    and release_guard.index("--workflow check.yml") < release_guard.index('if [[ -z "$build_sha" ]]')
    and release_guard.index('if [[ -z "$build_sha" ]]') < release_guard.index("manual_host_attestation=0")
    and "target_host_validated" in RELEASING
    and "Tag-triggered releases cannot" in RELEASING,
    "manual target-host attestation must be explicit, main-only, and must not bypass exact CI or the successful ancestor build baseline",
)
vm_xml_input = RELEASE_WORKFLOW.partition("      vm_xml_validated:")[2].partition("\n\npermissions:")[0]
vm_xml_guard = RELEASE_WORKFLOW.partition("- name: Require separate VM XML validation when the template changed")[2].partition("- name: Generate release notes with git-cliff")[0]
require(
    "vm_xml_validated:" in RELEASE_WORKFLOW
    and "default: false" in vm_xml_input
    and "VM_XML_VALIDATED: ${{ inputs.vm_xml_validated }}" in vm_xml_guard
    and "PREVIOUS_TAG: ${{ steps.previous.outputs.tag }}" in vm_xml_guard
    and 'git diff --quiet "$PREVIOUS_TAG" "$GITHUB_SHA" -- vm-xml' in vm_xml_guard
    and 'GITHUB_EVENT_NAME" != "workflow_dispatch"' in vm_xml_guard
    and 'GITHUB_REF" != "refs/heads/main"' in vm_xml_guard
    and 'VM_XML_VALIDATED" != "true"' in vm_xml_guard
    and "Tag-triggered releases cannot use this exception" in RELEASING
    and "vm_xml_validated=true" in RELEASING
    and "vm-xml/win10.xml" not in documented_release_paths
    and "vm-xml/win11.xml" not in documented_release_paths,
    "VM XML changes must require a separate manual-main attestation and remain outside the ancestor-build allowlist",
)
require(
    "B5 exact-CI finding is resolved" in CHANGELOG
    and "Normal CI #1609" in CHANGELOG
    and "Normal CI #1619" in CHANGELOG
    and "Normal CI #1643" in CHANGELOG
    and "Full-system Build #21" in CHANGELOG
    and "45 commits and 23 changed paths" in CHANGELOG,
    "current-source release/CI records and the corrected Build #20 scope must remain documented",
)
require(
    "docs/BTRFS-AND-KERNEL-MANAGEMENT.md" in README
    and "docs/BTRFS-AND-KERNEL-MANAGEMENT.md" in RELEASING
    and "docs/BTRFS-AND-KERNEL-MANAGEMENT.md" in RELEASE_WORKFLOW
    and "docs/BTRFS-AND-KERNEL-MANAGEMENT.md" in verification_metadata_paths
    and "docs/CACHIX-BINARY-CACHE.md" in README
    and "docs/CACHIX-BINARY-CACHE.md" in RELEASING
    and "docs/CACHIX-BINARY-CACHE.md" in RELEASE_WORKFLOW
    and "docs/CACHIX-BINARY-CACHE.md" in verification_metadata_paths
    and "docs/EAC-RT-BORE-LTO.md" in README
    and "docs/EAC-RT-BORE-LTO.md" in RELEASING
    and "docs/EAC-RT-BORE-LTO.md" in RELEASE_WORKFLOW
    and "docs/EAC-RT-BORE-LTO.md" in verification_metadata_paths,
    "Btrfs/kernel, Cachix, and EAC guides must be reflected in README and both matching documentation-only allowlists",
)
require(
    "nixosKernelManager = pkgs.callPackage ../../kernel-manager.nix { };" in HOME_NIX
    and 'xdg.desktopEntries."nixos-kernel-manager"' in HOME_NIX
    and 'icon = "nixos-kernel-manager";' in HOME_NIX,
    "Home Manager must install the native Qt Kernel Manager and expose its desktop entry",
)

require(
    'specialisation."eac-cachyos-signed".configuration' in FLAKE
    and 'cachyosEacPackages = cachyosPkgs.callPackage "${cachyos-kernel}/eac/default.nix" {' in FLAKE
    and 'cachyosEacVersion = "7.3.7-2";' in FLAKE
    and 'cachyosEacKernelHash = "sha256-F0tSYYjsobYz0JxiVoXHLpS7inQElZCSAFJGyK2CUT8=";' in FLAKE
    and 'cachyosEacHeadersHash = "sha256-KTaJTo9D6PPK6Am0BeDYnh1IfO2i34+rwHSuJUw6U4I=";' in FLAKE
    and 'cachyosEacLib =' in FLAKE
    and 'sourceVersions."linux-cachyos-eac"' in FLAKE
    and 'sourceVersions."linux-cachyos-eac-headers"' in FLAKE
    and 'cachyosEacKernelPackages = cachyosEacPackages.linuxPackages-cachyos-eac;' in FLAKE
    and 'boot.kernelPackages = lib.mkForce cachyosEacKernelPackages;' in FLAKE
    and 'boot.kernelPatches = lib.mkForce [ ];' in FLAKE
    and 'systemd-boot-cachyos-signed' in FLAKE
    and 'cachyos-eac-signing-key' in FLAKE
    and 'boot.loader.systemd-boot.extraInstallCommands' in FLAKE
    and 'EFI/systemd/systemd-bootx64.efi' in FLAKE
    and 'EFI/BOOT/BOOTX64.EFI' in FLAKE
    and 'system.activationScripts.cachyosEacSbctlCustomCA' in FLAKE
    and '/var/lib/sbctl/keys/custom/db/cachyos-eac-ca.der' in FLAKE
    and 'install" -D -m 0644' in FLAKE
    and 'ln" -sfn' not in FLAKE
    and 'sbctl" sign "$kernel_image"' in FLAKE
    and 'sbverify" --cert "$db_cert" "$kernel_image"' in FLAKE
    and 'sbverify" --cert "$eac_ca_pem" "$signed_loader"' in FLAKE
    and 'sbverify" --cert "$eac_ca_pem" "$kernel_image"' in FLAKE
    and 'if [[ "$kernel_image" == *-eac-* ]]' in FLAKE
    and 'nix_bin="${config.nix.package}/bin/nix"' in FLAKE
    and 'flake_source="${self.outPath}"' in FLAKE
    and '"$nix_bin" build --no-link --no-update-lock-file --print-out-paths' in FLAKE
    and '"$flake_source#nixosConfigurations.nixos.config.system.build.uki"' in FLAKE
    and 'eac_toplevel_store="$("$nix_bin" build --no-link --no-update-lock-file --print-out-paths' in FLAKE
    and 'configuration.system.build.toplevel' in FLAKE
    and 'eac_kernel_source="$eac_toplevel_store/kernel"' in FLAKE
    and 'eac_initrd_source="$eac_toplevel_store/initrd"' in FLAKE
    and 'eac_kernel_params="$("${pkgs.coreutils}/bin/cat" "$eac_toplevel_store/kernel-params")"' in FLAKE
    and '${config.system.build.uki}' not in FLAKE
    and 'eac_uki_store' not in FLAKE
    and 'eac_uki_source' not in FLAKE
    and 'daily_uki_source="$daily_uki_store/${config.system.boot.loader.ukiFile}"' in FLAKE
    and 'eac_kernel_name="nixos-cachyos-eac-${cachyosEacVersion}-vmlinuz"' in FLAKE
    and 'eac_initrd_name="nixos-cachyos-eac-${cachyosEacVersion}-initrd"' in FLAKE
    and 'eac_entry_target="$esp/loader/entries/nixos-cachyos-eac.conf"' in FLAKE
    and 'cleanup_eac_bootstrap()' in FLAKE
    and 'if [[ ! -s "$eac_entry_tmp" ]]' in FLAKE
    and 'EAC Type #1 entry failed validation' in FLAKE
    and 'grep" -Fq intel_iommu=on "$eac_entry_tmp"' in FLAKE
    and 'sbverify" --cert "$eac_ca_pem" "$eac_kernel_source"' in FLAKE
    and 'sbverify" --cert "$eac_ca_pem" "$eac_kernel_target"' in FLAKE
    and 'sbctl" sign --save "$daily_uki_target"' in FLAKE
    and 'sbctl" sign --save "$eac_kernel_target"' not in FLAKE
    and 'sbctl" remove-file "$tracked_file"' in FLAKE
    and 'boot.initrd.secrets == { };' in FLAKE
    and 'bootctl" --esp-path="$esp" set-default "$daily_uki_name"' in FLAKE
    and "EAC kernel/initrd copies owned by this integration" in EAC_KERNEL_GUIDE
    and 'EFI/Linux/nixos-cachyos-scx-test-' in EAC_KERNEL_GUIDE
    and 'EFI/Linux/nixos-cachyos-eac-' in EAC_KERNEL_GUIDE
    and 'Measured UKI: yes' in EAC_KERNEL_GUIDE
    and 'Measured OS: yes' in EAC_KERNEL_GUIDE
    and 'daily SCX UKI was separately' in EAC_KERNEL_GUIDE
    and 'confirmed to boot correctly' in EAC_KERNEL_GUIDE
    and 'CachyOS EAC CA' in EAC_KERNEL_GUIDE
    and 'NixOS Type #1 generation' in EAC_KERNEL_GUIDE
    and 'recovery choices' in EAC_KERNEL_GUIDE
    and 'direct Type #1 systemd-boot entry' in README
    and 'Fortnite launched successfully on the reference host on 2026-12-05' in README
    and 'EAC selection is one-shot' in README
    and 'EFI/cachyos-eac/systemd-bootx64.efi' not in FLAKE
    and '"module.sig_enforce=1"' in FLAKE
    and '"lockdown=integrity"' in FLAKE
    and '"lsm=landlock,lockdown,yama,integrity,bpf"' in FLAKE
    and FLAKE.count('"intel_iommu=on"') == 2
    and '`intel_iommu=on`' in EAC_KERNEL_GUIDE
    and "both AMD and Intel hosts" in EAC_KERNEL_GUIDE
    and "Boot selection and daily-default behavior" in EAC_KERNEL_GUIDE
    and "sudo bootctl set-oneshot nixos-cachyos-eac.conf" in EAC_KERNEL_GUIDE
    and "The one-shot selection is consumed by the next boot" in EAC_KERNEL_GUIDE
    and "Fortnite launched successfully" in EAC_KERNEL_GUIDE
    and "generation-specific Type #1" in EAC_KERNEL_GUIDE
    and "entry created by the current post-install hook" in EAC_KERNEL_GUIDE
    and 'rtBoreLtoV3EacKernelFor' not in FLAKE
    and 'eacKernelStructuredExtraConfig' not in FLAKE
    and "docs/EAC-RT-BORE-LTO.md" in README
    and 'specialisation."eac-cachyos-signed"' in KERNEL_BUILD
    and 'specialisation."eac-cachyos-signed"' in CACHE_WORKFLOW
    and 'specialisation."eac-rt-bore-lto"' not in KERNEL_BUILD
    and 'specialisation."eac-rt-bore-lto"' not in CACHE_WORKFLOW
    and ".#cachyos-eac-kernel^*" in KERNEL_BUILD
    and ".#cachyos-eac-systemd-boot" in KERNEL_BUILD
    and "sbverify --cert" in KERNEL_BUILD
    and "sbverify --cert" in CACHE_WORKFLOW
    and "Verify the official CachyOS EAC kernel and headers package signatures" in CACHE_WORKFLOW
    and "Verify the official CachyOS EAC kernel and headers package signatures" in KERNEL_BUILD
    and "EXPECTED_EAC_VERSION: 7.3.7-2" in CACHE_WORKFLOW
    and "EXPECTED_EAC_VERSION: 7.3.7-2" in KERNEL_BUILD
    and "Authentic CachyOS EAC kernel archive hash differs from the pinned Nix hash" in CACHE_WORKFLOW
    and "Authentic CachyOS EAC headers archive hash differs from the pinned Nix hash" in CACHE_WORKFLOW
        and "Authentic CachyOS EAC kernel archive hash differs from the pinned Nix hash" in KERNEL_BUILD
    and "Authentic CachyOS EAC headers archive hash differs from the pinned Nix hash" in KERNEL_BUILD
        and 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_KERNEL_FILENAME.sig"' in KERNEL_BUILD
        and 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"' in KERNEL_BUILD
    and CACHE_WORKFLOW.index('gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"') < CACHE_WORKFLOW.index('actual_kernel_hash="$(cat "$RUNNER_TEMP/cachyos-eac-kernel.sha256")"')
        and KERNEL_BUILD.index('gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"') < KERNEL_BUILD.index('actual_kernel_hash="$(cat "$RUNNER_TEMP/cachyos-eac-kernel.sha256")"')
    and "cachyos.db" not in CACHE_WORKFLOW
    and "cachyos.db" not in KERNEL_BUILD
    and 'cachyosEacMirrorRepo = "https://cdn77.cachyos.org/repo/x86_64/cachyos/"' in FLAKE
    and 'cachyosEacArchiveRepo = "https://archive.cachyos.org/archive/cachyos/"' in FLAKE
    and 'url = "${cachyosEacArchiveRepo}linux-cachyos-eac-${cachyosEacVersion}-x86_64.pkg.tar.zst";' in FLAKE
    and 'url = "${cachyosEacArchiveRepo}linux-cachyos-eac-headers-${cachyosEacVersion}-x86_64.pkg.tar.zst";' in FLAKE
    and "if args ? urls then" in FLAKE
    and "urls = map mapCachyosEacUrl args.urls;" in FLAKE
    and "else if args ? url then" in FLAKE
    and "url = mapCachyosEacUrl args.url;" in FLAKE
    and 'CACHYOS_PACKAGE_SIGNING_FINGERPRINT: 882DCFE48E2051D48E2562ABF3B607488DB35A47' in CACHE_WORKFLOW
    and 'CACHYOS_PACKAGE_SIGNING_FINGERPRINT: 882DCFE48E2051D48E2562ABF3B607488DB35A47' in KERNEL_BUILD
    and "gpg --batch --verify" in CACHE_WORKFLOW
    and "gpg --batch --verify" in KERNEL_BUILD
    and "CachyOS EAC CA" in EAC_KERNEL_GUIDE
    and "7.3.7-2" in EAC_KERNEL_GUIDE
    and "Do not enable Secure Boot" in EAC_KERNEL_GUIDE
    and "sbctl enroll-keys --microsoft --custom" in EAC_KERNEL_GUIDE
    and "ASUS-specific rule" in EAC_KERNEL_GUIDE
    and "EFI/BOOT/BOOTX64.EFI" in EAC_KERNEL_GUIDE
    and "sign/re-sign either binary" in EAC_KERNEL_GUIDE
    and "does not compile a custom EAC kernel" in EAC_KERNEL_GUIDE
    and "does not enroll" in EAC_KERNEL_GUIDE
    and "linux-cachyos-rt-bore-lto-scx-test" in EAC_KERNEL_GUIDE
    and "build or publish the primary daily kernel" in CACHE_GUIDE
    and "Cachix signatures authenticate Nix store paths only" in CACHE_GUIDE,
    "the EAC profile must use the official pinned CachyOS signed kernel/bootloader/CA artifacts, install the signed loader at the standard paths, sign normal kernels with the local DB key, preserve the EAC signature, and keep firmware enrollment as an explicit host-side step",
)

require(
    "Optional Secure Boot and EAC direct-kernel boot" in INSTALLATION
    and "the host does not yet have its own sbctl DB key pair" in INSTALLATION
    and "skips the daily UKI and EAC" in INSTALLATION
    and "BACKUP_MOUNT" in INSTALLATION
    and "PK`, `KEK`, `db`, and `dbx`" in INSTALLATION
    and "sudo sbctl create-keys" in INSTALLATION
    and "sudo sbctl enroll-keys --microsoft --custom" in INSTALLATION
    and "--firmware-builtin" in INSTALLATION
    and "bootctl set-oneshot nixos-cachyos-eac.conf" in INSTALLATION
    and "nixos-cachyos-scx-test-*.efi" in INSTALLATION
    and "nixos-cachyos-eac-7.3.7-2-vmlinuz" in INSTALLATION
    and "Type #1 entry" in INSTALLATION
    and "boot.initrd.secrets" in INSTALLATION
    and "Measured OS: yes" in INSTALLATION
    and "The one-shot selection is consumed by that boot" in INSTALLATION
    and "both `iommu.passthrough=0` and `intel_iommu=on`" in INSTALLATION
    and "generation-specific `(eac-cachyos-signed)` Type #1 entry" in INSTALLATION
    and "Fortnite launched successfully" in INSTALLATION
    and "do not restore factory keys" in INSTALLATION.lower()
    and "Optional Secure Boot on a fresh install" in README
    and "first boot uses the normal NixOS generation entry" in README,
    "the clean-install guide must document the two-stage first boot, ESP/UEFI/local-key backups, ASUS-safe enrollment, daily UKI plus direct EAC kernel/initrd install, signature and one-shot boot tests, Secure Boot activation, and recovery",
)

require(
    'fallback_loader="$esp/EFI/systemd/systemd-boot-fallbackx64.efi"' in FLAKE
    and 'sbctl" sign "$fallback_loader"' in FLAKE
    and 'sbverify" --cert "$db_cert" "$fallback_loader"' in FLAKE
    and 'sbverify" --cert "$eac_ca_pem" "$fallback_loader"' in FLAKE
    and "systemd-boot-fallbackx64.efi" in EAC_KERNEL_GUIDE
    and "previous-loader recovery copy" in EAC_KERNEL_GUIDE
    and "EFI/BOOT/BOOTX64.EFI" in EAC_KERNEL_GUIDE,
    "the retained systemd-boot recovery copy must be preserved and locally signed without replacing the CachyOS loader or removable-media fallback",
)


# Audit remediation: keep release history, live lock provenance, and UI labels in sync.
serpantinum_node_name = root_inputs.get("serpantinum")
serpantinum_node = lock_nodes.get(serpantinum_node_name, {}) if isinstance(serpantinum_node_name, str) else {}
serpantinum_inputs = serpantinum_node.get("inputs", {})


def locked_input_revision(node_name: object) -> str | None:
    if not isinstance(node_name, str):
        return None
    return lock_nodes.get(node_name, {}).get("locked", {}).get("rev")


serpantinum_revisions = {
    "source": serpantinum_node.get("locked", {}).get("rev"),
    "nixpkgs": locked_input_revision(serpantinum_inputs.get("nixpkgs")),
    "ski": locked_input_revision(serpantinum_inputs.get("ski")),
    "wallpapers": locked_input_revision(serpantinum_inputs.get("serpantinum-wallpapers")),
}
require(
    'serpantinumBasePackage = serpantinum.packages.${system}.default;' in FLAKE
    and 'cargoHash = "sha256-Pm/Y38SiYvKLRLNJkzmhPFvm+zlK0uRZMvxG+nSIIOs=";' in FLAKE
    and 'serpantinumPackage = serpantinumBasePackage.override {' in FLAKE
    and 'inherit serpantinum serpantinumPackage;' in FLAKE
    and 'serpantinumPackage ? null' in HOME_NIX
    and 'package = lib.mkIf (serpantinumPackage != null) serpantinumPackage;' in HOME_NIX,
    "the pinned Serpantinum package must use the verified Gamma vendor hash through Home Manager",
)

require(
    all(isinstance(revision, str) and revision in SERPANTINUM_DOC for revision in serpantinum_revisions.values())
    and all(stale not in SERPANTINUM_DOC for stale in (
        "39664d3a6e974c60466c3d4b39320ea105cc8d0f",
        "e713fda5ec9fad59317d86214b1ee646a11896ea",
        "da86be971132601ab1ac3ea39600fc4c002dac2d",
    )),
    "Serpantinum guide must match its source, nested Nixpkgs, Ski, and wallpaper revisions in flake.lock",
)

require(
    "rtBoreLtoV3ScxTestKernelPackagesFor config.kumutuk.host.kernelKcfi" in KERNEL_MANAGER_GUI
    and "rtBoreLtoV3ScxTestKernelPackagesFor" in KERNEL_MANAGER_SCRIPT
    and "rtBoreLtoV3KernelPackagesFor" not in KERNEL_MANAGER_GUI
    and "rtBoreLtoV3KernelPackagesFor" not in KERNEL_MANAGER_SCRIPT,
    "Qt and terminal Kernel Manager profile detection must match the active Flake kernel expression",
)
require(
    "return kDefaultFlake;" in KERNEL_MANAGER_GUI
    and "NIXOS_CONFIG_FLAKE" not in KERNEL_MANAGER_GUI
    and 'allowed_flake="/etc/nixos/nixos"' in KERNEL_MANAGER_PACKAGE,
    "Kernel Manager GUI and privileged Polkit helper must inspect/update the same fixed deployed Flake",
)
require(
    'if [ "$GUEST" = "win11" ]; then' in VFIO_HOOK
    and "prepare|restore)" in VFIO_HOOK
    and "Refusing $ACTION for win11" in VFIO_HOOK
    and "Do not define or start this as a GPU-passthrough VM" in README
    and "do not define or start this template as a GPU-passthrough VM" in INSTALLATION,
    "the unbooted Win11 template must remain blocked from the Win10-only VFIO hook and be documented as experimental",
)

test_files = sorted(path for path in (ROOT / "scripts").glob("test-*") if path.is_file())
test_files_in_normal_ci = [
    path for path in test_files
    if path.relative_to(ROOT).as_posix() in CHECK_WORKFLOW
]
require(
    len(test_files) == 26
    and len(test_files_in_normal_ci) == len(test_files)
    and "**63 matching unique literal paths**" in MIGRATION_GUIDE
    and f"the {len(test_files)} `scripts/test-*` files run by normal" in MIGRATION_GUIDE,
    "Migration guide must report the 63-path release allowlist and the complete normal-CI regression-test count",
)

require(
    'specialisation."eac-cachyos-signed"' in BTRFS_KERNEL_GUIDE
    and "eac-rt-bore-lto" not in BTRFS_KERNEL_GUIDE,
    "Btrfs/kernel guide must name the current official signed EAC specialisation, not its removed predecessor",
)

kernel_workflow_name = next(
    (line.split(":", 1)[1].strip() for line in KERNEL_BUILD.splitlines() if line.startswith("name:")),
    "",
)
require(
    kernel_workflow_name == "CachyOS EAC kernel verification (manual)"
    and kernel_workflow_name in EAC_KERNEL_GUIDE
    and kernel_workflow_name in CACHE_GUIDE
    and "CachyOS Kernel Build (manual)" not in EAC_KERNEL_GUIDE
    and "CachyOS Kernel Build (manual)" not in CACHE_GUIDE,
    "EAC and Cachix guides must use the actual kernel-build.yml display name",
)

require(
    "serpantinum msg toggle settings" in HOME_NIX
    and "volume slider / settings overlay" in README
    and "volume slider / settings overlay" in SERPANTINUM_DOC
    and "keybind cheat sheet" not in README
    and "keybind cheat sheet" not in SERPANTINUM_DOC,
    "SUPER+T documentation must describe the settings overlay bound in Home Manager",
)

require(
    "### Current hypridle thresholds — 2026-12-04" in CHANGELOG
    and all(f"{seconds} seconds" in CHANGELOG for seconds in (600, 1200, 1205, 3600))
    and "300/305-second lock/DPMS values; it is historical" in CHANGELOG,
    "Changelog must distinguish current 600/1200/1205/3600-second hypridle values from the historical 300/305-second note",
)

require(
    "hyprlandMonitorMode" not in HOME_NIX
    and "hyprlandMonitorMode" not in HOST_SETTINGS
    and "monitorMode" in HOST_SETTINGS,
    "Host settings and Home Manager must use the current monitorMode option/local name consistently",
)

require(
    "Both profiles inherit the" not in EAC_KERNEL_GUIDE,
    "EAC UKI guide must not contain the truncated 'Both profiles inherit the' sentence",
)

historical_audit_phrase = "Historical audit comparison (superseded by subsequent main commits and releases)"
require(
    all(historical_audit_phrase in document for document in (INSTALLATION, CONTRIBUTING, DISCLAIMER, MIGRATION_GUIDE)),
    "Repeated six-commit/15-path installer comparison must be clearly labelled as a historical audit snapshot",
)

latest_release_line = next(
    (line for line in INSTALLATION.splitlines() if line.startswith("> **Latest published release:**")),
    "",
)
require(
    "/releases/latest" in latest_release_line
    and "v1." not in latest_release_line,
    "Installation guide must link to the live latest release instead of hard-coding a stale tag",
)

expected_release_records = {
    "v1.7.3": ("181404f16e11b8b742f7933bcd48bc4b01c18acd", "ce5af67b05905828580cd0320959b85683a7345344b5dc82daba985bdc3649c8"),
    "v1.7.2": ("8894a8480044c28e331a1816e8589a2e95b076e4", "1993ae57680b3b338737e3e17ad3bc2bf2f959a084c9b2fc0f73c657ceba75c0"),
    "v1.7.1": ("8a3efc1aa5a56cb3f6c5875e2f4546a496f544b6", "06a45d40238c65029553cb85a813848a6afe4656376585f1c5eb8beafa404b86"),
    "v1.7.0": ("e2dd90d025312c4467728e40cb55a750b8dcb6db", "b1bfa96dfbecada0b2f992d96fe8f436fa33405a1ab9d3764a05f9b4a3bb21e6"),
    "v1.6.9": ("201270316be6bd393a524f42945f010c94bfbcdb", "22db8e4e24882ca9f7383c7964860360cacb449e481e0bea74bb57e9a64a1d1c"),
    "v1.6.8": ("ba9481f7617fd97f62624b33bc68d8295fe89593", "4b989936e24a0af09abbd52303cc7b53a5156f030404d80058127f0dbe524e7a"),
    "v1.6.7": ("fe263dcf5cf5435c10ea0b0debfa15c8b1605a2e", "25ec9b80f89770af6a3f483004395b81a0311cfc43eba67b31ecb74488c82a5a"),
    "v1.6.6": ("9756540f7fc8f33915e4eb7df576ded7580514fb", "7d3af2e83e986ebe223ac1267455315ac42112f79124084302cfb7a80bc74e49"),
    "v1.6.5": ("4d8f2fad6a6a058a9afd2d67c465749e54b0424d", "ea49cc61f77ce4655aed9924096e3ea456d5d3fb6b5c5be06cd42c6ffa8f3ed1"),
    "v1.6.4": ("b0e33d963ce4996104e1414cdce60c57fdebeebf", "f3d634da6d8f53c1c8f74126764a7fe5bcc64292505140387e235bf168960719"),
}
# Runs #88 and #89 published and removed earlier v1.7.3 instances.
# Release run #90 re-published the currently active tag/release; validate its
# exact source commit and GitHub-reported source ZIP digest below.
release_index = CHANGELOG.find("## [v1.7.3] - 2026-12-04")
older_release_index = CHANGELOG.find("## [v1.6.3] - 2026-11-26")
require(
    release_index >= 0
    and older_release_index > release_index
    and all(f"## [{version}]" in CHANGELOG and source_sha in CHANGELOG and zip_sha in CHANGELOG
            for version, (source_sha, zip_sha) in expected_release_records.items()),
    "Changelog must include exact provenance for every published release from v1.6.4 through v1.7.3",
)

published_section = CHANGELOG[release_index:CHANGELOG.find("## [v1.7.2] - 2026-12-04")]
require(
    "Release run #90" in published_section
    and "469531435" in published_section
    and expected_release_records["v1.7.3"][0] in published_section
    and expected_release_records["v1.7.3"][1] in published_section
    and "517,282 bytes" in published_section,
    "The active v1.7.3 section must record Release #90 and its exact source/ZIP provenance",
)

require(
    "The latest published release is" not in RELEASING
    and "Release ID `469531435`" in RELEASING
    and expected_release_records["v1.7.3"][0] in RELEASING
    and expected_release_records["v1.7.3"][1] in RELEASING,
    "RELEASING must use the dynamic latest-release link and document the active v1.7.3 provenance",
)


# Guard against release records that reference tags the repository does not actually have.
# Skipped in archive-only runs (for example the extracted source-ZIP regression), which
# have no .git directory; CI runs from a full checkout with fetch-depth 0.
def _local_git_tags():
    try:
        result = subprocess.run(
            ["git", "-C", str(ROOT), "tag", "--list", "v[0-9]*"],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return set(result.stdout.split())

if (ROOT / ".git").exists():
    _tags = _local_git_tags()
    if _tags is not None:
        require(
            all(version in _tags for version in expected_release_records),
            "Every published-release changelog record must reference an existing local Git tag",
        )

require(
    CHANGELOG.startswith("# Changelog")
    and CHANGELOG.find("## [Unreleased]") < CHANGELOG.find("### Break the daily/EAC UKI derivation cycle")
    and CHANGELOG.find("### Fix EAC specialisation boot failure — 2026-12-03")
        < CHANGELOG.find("### Experimental EAC RT-Bore-LTO kernel profile — 2026-12-02"),
    "Changelog event notes must remain beneath [Unreleased] and retain descending chronology",
)

fix_event_start = CHANGELOG.find("### Fix EAC specialisation boot failure — 2026-12-03")
next_event_start = CHANGELOG.find("### Weekly flake lock refresh — 2026-12-03", fix_event_start)
require(
    fix_event_start >= 0
    and next_event_start > fix_event_start
    and "- Stop forcing module-signature enforcement" in CHANGELOG[fix_event_start:next_event_start],
    "The EAC specialisation boot-failure worklog entry must retain its complete bullet content after chronological relocation",
)

if __name__ == "__main__":
    test_error_exit_contract()
    exit_on_errors(errors)
, HOST_SETTINGS)
require(wallpaper is not None and wallpaper.group(1).split("/")[-1] in INSTALLATION, "INSTALLATION wallpaper default must match the exact host-settings.nix filename")
require("installer backups are not automatically pruned" in CHANGELOG, "CHANGELOG must describe current backup retention rather than the historical five-backup policy")
require("verified current kernel defaults" in CHANGELOG and "0c035b2c" in CHANGELOG and "91c4d58e" in CHANGELOG, "CHANGELOG must distinguish current kernel parameters and record the historical IOMMU transition")
require(
    "7.3.3" in CONFIG
    and "historical" in CONFIG
    and "current version is determined by nixos/flake.lock" in CONFIG
    and "current flake.lock resolves 7.3.4" not in CONFIG,
    "kernel comments must distinguish the historical 7.3.3 BTF failure from the current lock-derived version",
)
require("amdgpu.ppfeaturemask" in CHANGELOG and "amdgpu.featuremask" not in CHANGELOG, "CHANGELOG must use the documented amdgpu.ppfeaturemask parameter name")
require("older `[1.2.0]` archive entry" in CHANGELOG and "`2a7a:8a47` is absent" in CHANGELOG and "f46b8ac8" in CHANGELOG and "fbd105c8" in CHANGELOG, "CHANGELOG must state current USB passthrough IDs and trace their history")
latency_vars = re.search(r"environment\.sessionVariables\s*=\s*\{(.*?)\};", CONFIG, re.DOTALL)
require(latency_vars is not None and re.search(r'(?m)^\s*LOW_LATENCY_LAYER\s*=\s*"1";', latency_vars.group(1)), "current configuration must opt in to low_latency_layer v0.2.0")
require(latency_vars is not None and not re.search(r"(?m)^\s*LOW_LATENCY_LAYER_REFLEX\s*=", latency_vars.group(1)), "Reflex must remain unset globally")

require("services.input-remapper.enable = true" in README and "input-remapper" in CONFIG and "services.input-remapper.enable" not in CONFIG, "README must disclose that input-remapper is installed but its daemon is not enabled")
require("Inspect active layers with:" in README and README.find("VK_LOADER_DEBUG=layer vulkaninfo") > README.find("Inspect active layers with:") and README.find("**CS2 / Source 2 note:**") > README.find("VK_LOADER_DEBUG=layer vulkaninfo"), "README layer-inspection command must follow its introduction before the separate CS2 note")
require("[0-9]+x[0-9]+(@[0-9.]+)?" in HOME_NIX, "WuWa monitor parser must accept resolutions with or without a refresh-rate suffix")
mpvpaper_service = (
    HOME_NIX.partition('mpvpaper = lib.mkIf (monitorOutput != "") {')[2]
    .partition('mpvpaper-watchdog = lib.mkIf (monitorOutput != "") {')[0]
)
require(
    re.search(r'"-l"\s+"bottom"', mpvpaper_service) is not None and '"-p"' in mpvpaper_service,
    "mpvpaper must use layer-shell bottom above Serpantinum's background wallpaper surface while retaining auto-pause",
)
require(
    'Description = "Stop the live wallpaper while Brave, Helium, or GameMode is active."' in HOME_NIX
    and 'Description = "Send GameMode state changes through the desktop notification service."' in HOME_NIX,
    "mpvpaper and GameMode unit descriptions must match the active Brave/Helium and desktop-notification integrations",
)
wuwa_auto_script = (
    HOME_NIX.partition('"hypr/scripts/wuwa-auto.sh" = {')[2]
    .partition('"hypr/scripts/auto-translate.sh" = {')[0]
)
auto_translate_script = (
    HOME_NIX.partition('"hypr/scripts/auto-translate.sh" = {')[2]
    .partition('home.file.".local/bin/waybar-temperature.sh" = {')[0]
)
require(
    'CloseNotification u "$notification_id"' in wuwa_auto_script
    and 'NOTIF_MAIN_ID=$(notify-send --print-id --replace-id "$NOTIF_MAIN_ID"' in wuwa_auto_script
    and 'NOTIF_CHOICE_ID=$(notify-send --print-id --replace-id "$NOTIF_CHOICE_ID"' in wuwa_auto_script
    and "dunstctl close" not in wuwa_auto_script
    and 'NOTIF_ID=$(notify-send --print-id --replace-id "$NOTIF_ID"' in auto_translate_script,
    "desktop notification scripts must use server-returned Freedesktop IDs, not Dunst-only commands or hard-coded IDs",
)
gamemode_notify_script = (
    HOME_NIX.partition('gamemodeNotifyScript = pkgs.writeShellScriptBin "gamemode-notify"')[2]
    .partition("'';")[0]
)
require(
    "GameRegistered" in gamemode_notify_script
    and "GameUnregistered" in gamemode_notify_script
    and gamemode_notify_script.count("refresh_wallpaper_watchdog") == 3
    and 'if [[ -n ${lib.escapeShellArg monitorOutput} ]]; then' in gamemode_notify_script
    and "--no-block restart mpvpaper-watchdog.service" in gamemode_notify_script,
    "GameMode D-Bus transitions must asynchronously refresh the live-wallpaper watchdog only when a monitor is configured",
)
hypridle_start = HOME_NIX.index("listener = [")
hypridle_end = HOME_NIX.index("\n  */", hypridle_start)
hypridle_listeners = HOME_NIX[hypridle_start:hypridle_end]


def hypridle_listener_timeout(command: str) -> tuple[int, int] | None:
    """Return the listener position and timeout for one exact action."""
    matches: list[tuple[int, int]] = []
    for listener in re.finditer(r"(?ms)^\s*\{\s*(.*?)^\s*\}", hypridle_listeners):
        body = listener.group(1)
        if command not in body:
            continue
        timeout = re.search(r"(?m)^\s*timeout\s*=\s*(\d+)\s*;", body)
        if timeout is not None:
            matches.append((listener.start(), int(timeout.group(1))))
    return matches[0] if len(matches) == 1 else None


brightness_listener = hypridle_listener_timeout(
    "${pkgs.brightnessctl}/bin/brightnessctl -s set 70%"
)
lock_listener = hypridle_listener_timeout(
    'on-timeout = "${pkgs.hyprlock}/bin/hyprlock";'
)
dpms_listener = hypridle_listener_timeout(
    'on-timeout = "${pkgs.hyprland}/bin/hyprctl dispatch dpms off";'
)
suspend_listener = hypridle_listener_timeout(
    'on-timeout = "${pkgs.systemd}/bin/systemctl suspend";'
)
require(
    brightness_listener is not None and lock_listener is not None
    and dpms_listener is not None and suspend_listener is not None
    and brightness_listener[0] < lock_listener[0] < dpms_listener[0] < suspend_listener[0]
    and brightness_listener[1] < lock_listener[1] < dpms_listener[1] < suspend_listener[1],
    "Hypridle must dim, lock, power off, and suspend in strictly increasing timeout order",
)
require(
    "gpu_device = 1;" in CONFIG and "gpu_device = 1" in CONTRIBUTING
    and "/sys/class/drm/card[0-9]*" in CONTRIBUTING and "cardN" in CONTRIBUTING,
    "GameMode's target-host DRM card index must stay documented and be verified on the target host before changing it",
)
require(
    'name = "scratchterm-float"' in HOME_NIX
    and 'match = { class = "^(pypr-term)$" }' in HOME_NIX
    and 'command = "kitty --class pypr-term"' in HOME_NIX
    and 'class = "pypr-term"' in HOME_NIX,
    "Pypr terminal floating rule must match the configured scratchpad window class",
)
require(
    'XCURSOR_THEME = "Plus-Cursor";' in CONFIG
    and 'XCURSOR_THEME = "Plus-Cursor";' in HOME_NIX
    and 'hl.exec_cmd("hyprctl setcursor Plus-Cursor 20")' in HOME_NIX,
    "system, Home Manager, and Hyprland startup cursor themes must agree",
)
plus_cursor_start = HOME_NIX.find('  plusCursorTheme = pkgs.stdenvNoCC.mkDerivation {')
plus_cursor_end = HOME_NIX.find("\n\n  pywal16Fixed", plus_cursor_start)
plus_cursor_definition = (
    HOME_NIX[plus_cursor_start:plus_cursor_end]
    if plus_cursor_start >= 0 and plus_cursor_end > plus_cursor_start
    else ""
)
require(
    'pkgs.librsvg' in plus_cursor_definition
    and 'pkgs.xcursorgen' in plus_cursor_definition
    and '<path fill="#FFFFFF"' in plus_cursor_definition
    and 'stroke=' not in plus_cursor_definition
    and 'rsvg-convert -w "$size" -h "$size" "$work/plus.svg"' in plus_cursor_definition
    and 'xcursorgen "$work/plus.conf" "$theme/cursors/plus"' in plus_cursor_definition
    and 'ln -sfn plus "$theme/cursors/$alias"' in plus_cursor_definition
    and "Name=Plus-Cursor" in plus_cursor_definition
    and 'name = "Plus-Cursor";' in HOME_NIX
    and 'package = plusCursorTheme;' in HOME_NIX
    and "gtk.enable = true;" in HOME_NIX
    and "x11.enable = true;" in HOME_NIX
    and "pkgs.clickgen" not in plus_cursor_definition,
    "every cursor state must use the same transparent, single-color white plus XCursor without Clickgen",
)
gamemode_renice_match = re.search(r"(?m)^\s*renice\s*=\s*(-?\d+);", CONFIG)
gamemode_comment_start = CONFIG.find("# Three components can change CPU scheduling/priority")
gamemode_comment_end = CONFIG.find("networking.hostName", gamemode_comment_start)
gamemode_comment_raw = (
    CONFIG[gamemode_comment_start:gamemode_comment_end]
    if gamemode_comment_start >= 0 and gamemode_comment_end > gamemode_comment_start
    else ""
)
# Join wrapped comment lines before checking the semantic description; source formatting
# should not make the regression depend on where a comment happens to wrap.
gamemode_comment = " ".join(
    re.sub(r"^\s*#\s?", "", line).strip()
    for line in gamemode_comment_raw.splitlines()
)
if gamemode_renice_match:
    gamemode_renice = int(gamemode_renice_match.group(1))
    applied_nice = -gamemode_renice
    nice_direction = (
        "lowering CPU scheduling priority" if applied_nice > 0
        else "raising CPU scheduling priority" if applied_nice < 0
        else "leaving CPU scheduling priority unchanged"
    )
    expected_nice = f"nice value ({applied_nice:+d})"
else:
    nice_direction = expected_nice = ""
require(
    gamemode_renice_match is not None
    and expected_nice in gamemode_comment
    and nice_direction in gamemode_comment,
    "GameMode comment must match the configured renice value and its CPU-priority direction",
)

package_start = CONFIG.find("environment.systemPackages = with pkgs; [")
package_end = CONFIG.find("\n  ];", package_start)
require(package_start >= 0 and package_end > package_start, "system package list must remain discoverable for the Steam ownership check")
if package_start >= 0 and package_end > package_start:
    require("\n    steam\n" not in CONFIG[package_start:package_end], "Steam must not be redundantly listed in environment.systemPackages")
    require("\n    bibata-cursors\n" not in CONFIG[package_start:package_end], "the original Bibata theme must not be separately exposed as a system cursor choice")
require("programs.steam.enable = true;" in CONFIG, "Steam must remain enabled through programs.steam.enable")

# 2026-11-24 host gaming and maintenance feature wave: pin the new settings so
# later edits cannot silently regress them.
require(
    '"ntsync"' in CONFIG and 'KERNEL=="ntsync"' in CONFIG,
    "NTSync kernel-module loading and its udev permission rule must remain enabled together",
)
require(
    'MESA_SHADER_CACHE_MAX_SIZE = "12G";' in CONFIG,
    "the Mesa shader-cache ceiling must stay pinned at 12G",
)
require(
    "boot.loader.systemd-boot.configurationLimit = 20;" in CONFIG,
    "the systemd-boot entry limit must stay bounded at 20",
)
require(
    "services.smartd.enable = true;" in CONFIG
    and "notifications.mail.enable = false;" in CONFIG,
    "S.M.A.R.T. monitoring must stay enabled with journal-only notifications",
)
require("services.fwupd.enable = true;" in CONFIG, "fwupd must stay enabled for LVFS firmware updates")
require(
    "programs.steam.extraCompatPackages = [ pkgs.proton-ge-bin ];" in CONFIG,
    "GE Proton must stay pinned declaratively through programs.steam.extraCompatPackages",
)
require(
    "### Host gaming and maintenance feature wave — 2026-11-24" in CHANGELOG,
    "the 2026-11-24 feature wave must stay recorded in the Unreleased changelog",
)
require(
    "workflow_dispatch:" in FULL_SYSTEM_WORKFLOW and "cron: '0 5 * * 2'" in FULL_SYSTEM_WORKFLOW,
    "the full-system build workflow must keep manual dispatch and the weekly Tuesday 05:00 UTC schedule",
)
require(
    ".github/workflows/full-system-build.yml" in RELEASING,
    "the full-system build workflow must be documented in the release allowlist",
)

# 2026-11-24 second feature wave: gamescope session, GameMode/PPD wrapper,
# BBR3, I/O scheduler rules, wlsunset, VM backup, and the gaming guide.
# Keep the unused LTS recovery specialisation out of the default system build.
require(
    "specialisation.lts-kernel.configuration" not in CONFIG
    and "linuxPackages-cachyos-lts" not in CONFIG,
    "the unnecessary CachyOS LTS recovery kernel specialisation must stay removed",
)
require(
    "bbr3 = true;" in FLAKE
    and '"tcp_bbr"' not in CONFIG
    and '"net.ipv4.tcp_congestion_control" = "bbr";' in CONFIG
    and '"net.core.default_qdisc" = "fq";' in CONFIG,
    "BBRv3 must be built in by the pinned CachyOS derivation and selected with fq",
)
require(
    "kernelKcfi = lib.mkOption" in HOST_SETTINGS
    and "default = false;" in HOST_SETTINGS
    and "inherit kcfi;" in FLAKE,
    "KCFI must be opt-in while AutoFDO remains disabled",
)
require(
    'ATTR{queue/rotational}=="1", ATTR{queue/scheduler}="bfq"' in CONFIG
    and 'ATTR{queue/rotational}=="0", ATTR{queue/scheduler}="${config.kumutuk.host.nvmeScheduler}"' in CONFIG
    and 'default = "none";' in HOST_SETTINGS
    and '"adios"' in HOST_SETTINGS,
    "NVMe must default to none while exposing the compiled ADIOS option",
)
require(
    "programs.steam.gamescopeSession" in CONFIG and '"--immediate-flips"' in CONFIG,
    "the Gamescope Steam session must remain an additional greetd session entry",
)
require(
    "host-profile game-start" in CONFIG
    and "host-profile game-end" in CONFIG
    and "scxctl restore" in HOST_PROFILE
    and "scxctl switch --mode gaming" in HOST_PROFILE
    and "scxctl switch --mode lowlatency" in HOST_PROFILE
    and "scxctl switch --mode server" in HOST_PROFILE
    and "both the PPD profile and sched_ext policy" in CONFIG
    and "game-start" in HOST_PROFILE_TEST
    and "game-end" in HOST_PROFILE_TEST,
    "GameMode must delegate to the tested shared PPD/scx-loader profile manager",
)
require(
    '"priority.session" = 2200;' in CONFIG
    and '"priority.session" = 1000;' in CONFIG
    and "52-headphone-default-priority" in CONFIG
    and "wpctl clear-default" in GAMING_DOC,
    "WirePlumber must prefer analog headphones while preserving the monitor no-suspend rule",
)
require("nix-output-monitor" in CONFIG, "nix-output-monitor must remain in the system profile")
require(
    "services.wlsunset" in HOME_NIX
    and "enable = false;" in HOME_NIX
    and "temperature.night = 4000;" in HOME_NIX
    and "Night-colour shifting is intentionally disabled" in HOME_NIX,
    "the wlsunset declaration must remain disabled while retaining its documented opt-in values",
)
require(
    "### LTS recovery kernel, gamescope session, and VM backup wave — 2026-11-24" in CHANGELOG,
    "the 2026-11-24 second feature wave must stay recorded in the Unreleased changelog",
)
require(
    "# Gaming guide" in GAMING_DOC
    and "PROTON_NO_NTSYNC=1 %command%" in GAMING_DOC
    and "programs.steam.extraCompatPackages = [ pkgs.proton-ge-bin ]" in GAMING_DOC,
    "the gaming guide must keep the NTSync per-game opt-out and the declarative GE Proton reference",
)
require(
    "scripts/backup-vm.sh" in GAMING_DOC
    and "qemu-img check" in (ROOT / "scripts/backup-vm.sh").read_text(encoding="utf-8")
    and "sha256sum -c" in (ROOT / "scripts/backup-vm.sh").read_text(encoding="utf-8")
    and "BACKUP_RETENTION_COUNT" in (ROOT / "scripts/backup-vm.sh").read_text(encoding="utf-8")
    and "findmnt" in AUTOMATED_VM_BACKUP
    and "BACKUP_TARGET_UUID" in AUTOMATED_VM_BACKUP
    and "test-automated-vm-backup.sh" in CHECK_WORKFLOW
    and 'OnCalendar = "Sun 04:00";' in CONFIG,
    "VM backup must verify offline qcow2 data and external disk identity before rotating copies",
)
require(
    "benchmark-capture.sh" in GAMING_DOC
    and "benchmark-report.py" in GAMING_DOC
    and "frametime_p99_ms" in BENCHMARK_REPORT
    and "one_percent_low_fps" in BENCHMARK_REPORT
    and "python3 scripts/test-benchmark-report.py" in CHECK_WORKFLOW,
    "benchmark capture and MangoHud FPS/1% low/frametime report must remain tested",
)

# 2026-11-24 third feature wave: VFIO health script, sched_ext policy option,
# clipboard menu, and pre-commit hooks. Pin the wiring so later edits cannot
# silently regress it.
require(
    "scripts/vfio-health.sh" in GAMING_DOC,
    "the gaming guide must reference the VFIO health script",
)
require(
    "sched_ext policy scx-loader starts by default" in HOST_SETTINGS
    and '"scx_lavd"' in HOST_SETTINGS
    and '"scx_cake"' in HOST_SETTINGS
    and '"scx_p2pq"' in HOST_SETTINGS,
    "the host-settings scheduler enum must keep the rustscheds policy names",
)
require(
    "VFIO_HEALTH_SYS_ROOT" in VFIO_HEALTH
    and "restoring the GPU to the host" in VFIO_HEALTH
    and 'virsh domstate "$VM_NAME"' in VFIO_HEALTH
    and 'elif [ "$vm_state" != "shut off" ]; then' in VFIO_HEALTH
    and "qemu-img check skipped because VM" in VFIO_HEALTH
    and "run_health running" in VFIO_HEALTH_TEST
    and "run_health query-error" in VFIO_HEALTH_TEST
    and "qemu-img must never inspect a disk while its VM is running" in VFIO_HEALTH_TEST,
    "the VFIO health script must inspect qcow2 files only after virsh confirms the VM is shut off, with running/unknown-state regressions",
)
require(
    # 2026-11-25 Serpantinum integration: the clipboard overlay replaced the
    # Rofi cliphist picker; the same cliphist history is fed by the dual
    # text/image wl-paste watchers the shell itself deploys.
    'mainMod .. " + B"' in HOME_NIX
    and "serpantinum msg toggle clipboard" in HOME_NIX
    and "wl-paste --type text --watch cliphist store" in HOME_NIX
    and "wl-paste --type image --watch cliphist store" in HOME_NIX
    and "cliphist list | rofi" not in HOME_NIX,
    "the Serpantinum clipboard overlay must stay bound (mainMod + B) with the dual cliphist watchers",
)
require(
    "pre-commit run --all-files" in PRE_COMMIT_CONFIG
    and "nixfmt" in PRE_COMMIT_CONFIG
    and "shellcheck" in PRE_COMMIT_CONFIG
    and "statix" in PRE_COMMIT_CONFIG
    and 'for file; do bash -n "$file" || exit; done' in PRE_COMMIT_CONFIG,
    "the pre-commit config must keep the dev-shell hook set",
)
require(
    "### VFIO health, scheduler option, and pre-commit wave — 2026-11-24" in CHANGELOG,
    "the 2026-11-24 third feature wave must stay recorded in the Unreleased changelog",
)

# 2026-11-24 fourth feature wave: Windows 11 template, read-only virtiofs share,
# audit-safe USBGuard, and the Cachix activation path. Pin the wiring so later
# edits cannot silently regress it.
WIN11_XML_TEXT = (ROOT / "vm-xml/win11.xml").read_text(encoding="utf-8")
win11_root = ET.parse(ROOT / "vm-xml/win11.xml").getroot()
require(
    (ROOT / "vm-xml/win11.xml").is_file()
    and win11_root.findtext("name") == "win11"
    and "baf3246e-2397-416f-836c-6c34dd219060" in WIN11_XML_TEXT
    and "microsoft.com/win/11" in WIN11_XML_TEXT
    and "edk2-x86_64-secure-code.fd" in WIN11_XML_TEXT
    and "win11_VARS.fd" in WIN11_XML_TEXT
    and "<smm state='on'/>" in WIN11_XML_TEXT
    and "name='secure-boot'" in WIN11_XML_TEXT
    and "Win11_24H2_English_x64.iso" in WIN11_XML_TEXT
    and "win11.qcow2" in WIN11_XML_TEXT
    and "win10.xml" not in WIN11_XML_TEXT.replace("win11", ""),
    "the Windows 11 template must keep its distinct identity, Secure Boot firmware, SMM, and its own disk/ISO paths",
)
win10_xml_root = ET.fromstring(VM_XML_TEXT)
win10_share_policy = {
    filesystem.find("target").get("dir"): (
        filesystem.find("source").get("dir"),
        filesystem.find("readonly") is not None,
    )
    for filesystem in win10_xml_root.findall("./devices/filesystem[@type='mount']")
}
win11_share_policy = {
    filesystem.find("target").get("dir"): (
        filesystem.find("source").get("dir"),
        filesystem.find("readonly") is not None,
    )
    for filesystem in win11_root.findall("./devices/filesystem[@type='mount']")
}
expected_win10_share_policy = {
    "host-share": ("/mnt/media/win-share", False),
    "home-localhost": ("/home/localhost", False),
    "etc-root": ("/etc", True),
    "etc-nixos": ("/etc/nixos", False),
    "nix-store": ("/nix/store", True),
}
require(
    win10_share_policy == expected_win10_share_policy
    and win11_share_policy == {"host-share": ("/mnt/media/win-share", True)}
    and "virtualisation.libvirtd.qemu.vhostUserPackages = [" in CONFIG
    and "pkgs.virtiofsd" in CONFIG
    and '"d /mnt/media/win-share 0755 root root -"' in CONFIG
    and "home-localhost" in README
    and "etc-nixos" in README
    and "nix-store" in README
    and "read-write" in README
    and "read-only" in README
    and "virtualisation.libvirtd.qemu.vhostUserPackages" in README
    and "/mnt/media/win-share" in GAMING_DOC,
    "Win10 five-share and Win11 read-only VirtIOFS contracts must match the host daemon configuration and docs",
)
require(
    "services.usbguard = {" in CONFIG
    and 'implicitPolicyTarget = if config.kumutuk.host.usbguardMode == "enforce" then "block" else "allow";' in CONFIG
    and 'presentDevicePolicy = "keep";' in CONFIG
    and 'default = "audit";' in HOST_SETTINGS
    and "audit-safe" in README,
    "USBGuard must stay in the audit-safe allow/keep mode with the README enforcement roadmap",
)
CACHE_WORKFLOW = (ROOT / ".github/workflows/cache.yml").read_text(encoding="utf-8")
MAIN_KERNEL_CACHE_WORKFLOW = (ROOT / ".github/workflows/cache-main-kernel.yml").read_text(encoding="utf-8")
CACHE_URL = "https://kumutuk-nixos-hyprland-vfio.cachix.org"
CACHE_KEY = (
    "kumutuk-nixos-hyprland-vfio.cachix.org-1:"
    "wgWsd619A9+2Mj+iEDABPbnIB1YqJnVJWt2D7Bv9JTQ="
)
cache_doc_requirements = [
    ("README maintainer-cache heading", "Maintainer binary cache (Cachix) activation" in README),
    ("README write-token reference", "CACHIX_AUTH_TOKEN" in README),
    ("README manual EAC cache workflow", "CachyOS EAC kernel binary cache (manual)" in README),
    ("publisher cachix-action", "cachix-action" in CACHE_WORKFLOW),
    ("publisher token secret", "secrets.CACHIX_AUTH_TOKEN" in CACHE_WORKFLOW),
    ("publisher official-artifact description", "official CachyOS EAC artifacts" in CACHE_WORKFLOW),
    ("publisher pinned EAC version", "EXPECTED_EAC_VERSION: 7.3.7-2" in CACHE_WORKFLOW),
    ("publisher pinned EAC kernel filename", "EXPECTED_KERNEL_FILENAME: linux-cachyos-eac-7.3.7-2-x86_64.pkg.tar.zst" in CACHE_WORKFLOW),
    ("publisher pinned EAC headers filename", "EXPECTED_HEADERS_FILENAME: linux-cachyos-eac-headers-7.3.7-2-x86_64.pkg.tar.zst" in CACHE_WORKFLOW),
    ("publisher pinned EAC kernel SHA-256", "EXPECTED_KERNEL_HASH: sha256-F0tSYYjsobYz0JxiVoXHLpS7inQElZCSAFJGyK2CUT8=" in CACHE_WORKFLOW),
    ("publisher pinned EAC headers SHA-256", "EXPECTED_HEADERS_HASH: sha256-KTaJTo9D6PPK6Am0BeDYnh1IfO2i34+rwHSuJUw6U4I=" in CACHE_WORKFLOW),
    ("publisher upstream CachyOS updater User-Agent", 'user_agent = "https://github.com/xddxdd/nix-cachyos-kernel updater"' in CACHE_WORKFLOW),
    ("publisher uses official CachyOS archive for pinned EAC kernel/header packages", 'repo_url = "https://archive.cachyos.org/archive/cachyos"' in CACHE_WORKFLOW),
    ("publisher rejects HTML and validates both Zstandard archives", 'response.headers.get_content_type()' in CACHE_WORKFLOW and '120 * 1024 * 1024' in CACHE_WORKFLOW and '16 * 1024 * 1024' in CACHE_WORKFLOW and '128 * 1024 * 1024' in CACHE_WORKFLOW and 'magic=b' in CACHE_WORKFLOW),
    ("publisher verifies both detached signatures before comparing hashes", 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_KERNEL_FILENAME.sig"' in CACHE_WORKFLOW and 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"' in CACHE_WORKFLOW and CACHE_WORKFLOW.index('gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"') < CACHE_WORKFLOW.index('actual_kernel_hash="$(cat "$RUNNER_TEMP/cachyos-eac-kernel.sha256")"')),
    ("publisher validates authenticated kernel hash", "Authentic CachyOS EAC kernel archive hash differs from the pinned Nix hash" in CACHE_WORKFLOW),
    ("publisher validates authenticated headers hash", "Authentic CachyOS EAC headers archive hash differs from the pinned Nix hash" in CACHE_WORKFLOW),
    ("publisher does not depend on mutable CachyOS package database", "cachyos.db" not in CACHE_WORKFLOW),
    (
        "read-only EAC verification workflow uses the same pinned header gate",
        "EXPECTED_EAC_VERSION: 7.3.7-2" in KERNEL_BUILD
        and "EXPECTED_KERNEL_HASH: sha256-F0tSYYjsobYz0JxiVoXHLpS7inQElZCSAFJGyK2CUT8=" in KERNEL_BUILD
        and "EXPECTED_HEADERS_HASH: sha256-KTaJTo9D6PPK6Am0BeDYnh1IfO2i34+rwHSuJUw6U4I=" in KERNEL_BUILD
        and 'user_agent = "https://github.com/xddxdd/nix-cachyos-kernel updater"' in KERNEL_BUILD
        and 'repo_url = "https://archive.cachyos.org/archive/cachyos"' in KERNEL_BUILD
        and 'response.headers.get_content_type()' in KERNEL_BUILD
        and '16 * 1024 * 1024' in KERNEL_BUILD
        and '128 * 1024 * 1024' in KERNEL_BUILD
        and "Authentic CachyOS EAC kernel archive hash differs from the pinned Nix hash" in KERNEL_BUILD
        and "Authentic CachyOS EAC headers archive hash differs from the pinned Nix hash" in KERNEL_BUILD
        and 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_KERNEL_FILENAME.sig"' in KERNEL_BUILD
        and 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"' in KERNEL_BUILD
        and "gpg --batch --verify" in KERNEL_BUILD
        and KERNEL_BUILD.index('gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"') < KERNEL_BUILD.index('actual_kernel_hash="$(cat "$RUNNER_TEMP/cachyos-eac-kernel.sha256")"')
        and "cachyos.db" not in KERNEL_BUILD,
    ),
    ("publisher EAC kernel outputs selector", ".#cachyos-eac-kernel^*" in CACHE_WORKFLOW),
    ("publisher signed bootloader output", ".#cachyos-eac-systemd-boot" in CACHE_WORKFLOW),
    ("publisher public CA output", ".#cachyos-eac-signing-key" in CACHE_WORKFLOW),
    ("publisher EAC specialisation version", 'specialisation."eac-cachyos-signed".configuration.boot.kernelPackages.kernel.version' in CACHE_WORKFLOW),
    ("publisher linux-cachyos-eac name", "linux-cachyos-eac" in CACHE_WORKFLOW),
    ("publisher systemd-boot EFI filename", "systemd-bootx64.efi" in CACHE_WORKFLOW),
    ("publisher upstream EFI signature verification", "sbverify --cert" in CACHE_WORKFLOW),
    ("publisher kernel outputs", "kernel_outputs" in CACHE_WORKFLOW),
    ("publisher kernel paths are whitespace-separated", "paste -sd ' ' -" in CACHE_WORKFLOW and "kernel_outputs=%s\\n" in CACHE_WORKFLOW and "kernel_outputs<<EOF" not in CACHE_WORKFLOW),
    (
        "publisher verifies every EAC path after Cachix post-push",
        "verify-cache:" in CACHE_WORKFLOW
        and "needs: push-kernel" in CACHE_WORKFLOW
        and "KERNEL_OUTPUTS: ${{ needs.push-kernel.outputs.kernel_outputs }}" in CACHE_WORKFLOW
        and "nix path-info --store" in CACHE_WORKFLOW,
    ),
    ("publisher pathsToPush", "pathsToPush" in CACHE_WORKFLOW),
    ("verification workflow read-only Cachix", "Cachix EAC cache (read-only)" in KERNEL_BUILD),
    ("README EAC_KERNEL command", "EAC_KERNEL" in README),
    ("README EAC_BOOT command", "EAC_BOOT" in README),
    ("README EAC_CA command", "EAC_CA" in README),
    ("README EAC specialisation", 'specialisation."eac-cachyos-signed"' in README),
    ("Cachix guide EAC package", "linux-cachyos-eac" in CACHE_GUIDE),
    ("Cachix guide daily kernel", "daily kernel" in CACHE_GUIDE),
    ("Cachix guide primary/default kernel", "primary/default kernel" in CACHE_GUIDE),
    ("Cachix guide EAC version", "7.3.7-2" in CACHE_GUIDE),
    ("Cachix guide EFI signature verification", "sbverify --cert" in CACHE_GUIDE),
    ("Cachix guide documents separate main-kernel publisher", "CachyOS main kernel binary cache (manual)" in CACHE_GUIDE and "cache-main-kernel.yml" in CACHE_GUIDE),
    ("Cachix guide documents the EAC-only publisher boundary", "build or publish the primary daily kernel" in CACHE_GUIDE),
    ("Cachix store-path signature explanation", "Cachix signatures authenticate Nix store paths only" in CACHE_GUIDE),
    ("README read-only Nix build command", "nix build --no-link --print-out-paths" in README),
    ("publisher Cachix URL", CACHE_URL in CACHE_WORKFLOW),
    ("publisher Cachix store signing key", CACHE_KEY in CACHE_WORKFLOW),
    ("main-kernel publisher workflow is manual", "workflow_dispatch:" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher uses the default kernel output", ".#cachyos-main-kernel" in MAIN_KERNEL_CACHE_WORKFLOW and ".#cachyos-main-kernel^*" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher falls back to local builds for cache misses", MAIN_KERNEL_CACHE_WORKFLOW.count("nix --accept-flake-config build --fallback") == 2),
    ("main-kernel publisher accepts configured Cachix substituters", MAIN_KERNEL_CACHE_WORKFLOW.count("--accept-flake-config") == 6),
    ("main-kernel alias directly tracks the NixOS-selected kernel", "self," in FLAKE and "cachyos-main-kernel = self.nixosConfigurations.nixos.config.boot.kernelPackages.kernel;" in FLAKE),
    ("main-kernel publisher proves it matches the evaluated default derivation", "cache_drv" in MAIN_KERNEL_CACHE_WORKFLOW and "selected_drv" in MAIN_KERNEL_CACHE_WORKFLOW and 'if [[ "$cache_drv" != "$selected_drv" ]]' in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher pins the expected profile identity", "linux-cachyos-rt-bore-lto-scx-test" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher checks all three kernel outputs", '"${#kernel_output_paths[@]}" -ne 3' in MAIN_KERNEL_CACHE_WORKFLOW and "paste -sd ' ' -" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher excludes EAC and firmware artifacts", "cachyos-eac" not in MAIN_KERNEL_CACHE_WORKFLOW and "systemd-boot" not in MAIN_KERNEL_CACHE_WORKFLOW and "sbverify" not in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher excludes full system build", "config.system.build.toplevel" not in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher uses the configured Cachix token", "secrets.CACHIX_AUTH_TOKEN" in MAIN_KERNEL_CACHE_WORKFLOW and "cachix-action" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher verifies paths after the Cachix post-push", "verify-cache:" in MAIN_KERNEL_CACHE_WORKFLOW and "needs: push-kernel" in MAIN_KERNEL_CACHE_WORKFLOW and "nix path-info --store" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher protects flake.lock", "git diff --quiet -- nixos/flake.lock" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("publisher manual workflow label", "CachyOS EAC kernel binary cache (manual)" in CACHE_WORKFLOW),
    ("publisher excludes full system toplevel", "config.system.build.toplevel" not in CACHE_WORKFLOW),
    ("publisher excludes LSFG-VK", "lsfg-vk-v2" not in CACHE_WORKFLOW),
    ("publisher excludes MAKO", "mako-renderer" not in CACHE_WORKFLOW),
    ("changelog kernel-only publisher scope", "Cachix kernel-only push re-scope" in CHANGELOG),
    ("changelog cache activation", "Cachix kernel cache activated" in CHANGELOG),
    ("README Cachix URL", CACHE_URL in README),
    ("Flake Cachix URL", CACHE_URL in FLAKE),
    ("NixOS daemon Cachix URL", CACHE_URL in CONFIG),
    ("README daemon-owned trusted-public-keys", "trusted-public-keys" in README),
    ("Flake does not own Cachix signing trust", CACHE_KEY not in FLAKE),
    ("Flake does not set restricted extra-trusted-public-keys", "extra-trusted-public-keys" not in FLAKE),
    ("NixOS daemon owns Cachix signing key", CACHE_KEY in CONFIG),
    ("verification workflow Cachix URL", CACHE_URL in KERNEL_BUILD),
    ("verification workflow Cachix signing key", CACHE_KEY in KERNEL_BUILD),
    ("full-system workflow Cachix URL", CACHE_URL in FULL_SYSTEM_WORKFLOW),
    ("full-system workflow Cachix signing key", CACHE_KEY in FULL_SYSTEM_WORKFLOW),
    ("verification workflow exact read-only cache label", "Cachix EAC cache (read-only)" in KERNEL_BUILD),
    ("full-system workflow read-only main-kernel cache consumption", "Consume the project's Cachix main-kernel cache (read-only)" in FULL_SYSTEM_WORKFLOW and "cache-main-kernel.yml" in FULL_SYSTEM_WORKFLOW),
    ("changelog read-only CI cache note", "CI read-only kernel cache consumption" in CHANGELOG),
]
cache_doc_failures = [name for name, passed in cache_doc_requirements if not passed]
if cache_doc_failures:
    print(
        "DEBUG: failed Cachix/EAC documentation conditions: "
        + "; ".join(cache_doc_failures),
        file=sys.stderr,
    )
require(
    not cache_doc_failures,
    "the README and Cachix guide must describe official prebuilt EAC binaries, verify upstream EFI signatures before publishing, exclude the daily kernel, and preserve daemon-owned Cachix trust plus read-only CI consumption",
)

kernel_summary = next(
    (line for line in README.splitlines() if line.startswith("| Kernel |")),
    "",
)
validation_cache_note = next(
    (
        line
        for line in README.splitlines()
        if "Main RT-Bore-LTO kernel, official CachyOS EAC binary selection, and active Flake lock" in line
    ),
    "",
)
require(
    "linux-cachyos-rt-bore-lto-scx-test" in kernel_summary
    and "NR_CPUS=128" in kernel_summary
    and "primary/default kernel" in kernel_summary
    and "eac-cachyos-signed" in kernel_summary
    and "Bpfland 1.1.5" in validation_cache_note
    and "retried" in validation_cache_note
    and "official upstream prebuilt" in validation_cache_note
    and "Secure Boot key enrollment" in validation_cache_note,
    "README kernel summary and current validation note must identify the boot-tested primary kernel and distinguish its host smoke test from the still-pending EAC build/cache",
)
require(
    "### Windows 11 template and Windows VirtIOFS shares" in README
    and "Windows 11 template" in INSTALLATION
    and "win11.qcow2" in INSTALLATION
    and "Windows 11 template" in GAMING_DOC
    and "baf3246e-2397-416f-836c-6c34dd219060" in UUID_DOC,
    "README, INSTALLATION, GAMING, and the UUID document must cover the Windows 11 template",
)
require(
    "### Windows 11 template, virtiofs share, and USBGuard wave — 2026-11-24" in CHANGELOG,
    "the 2026-11-24 fourth feature wave must stay recorded in the Unreleased changelog",
)

home_packages_match = re.search(
    r"(?ms)^  home\.packages = with pkgs; \[(.*?)^  \];",
    HOME_NIX,
)
require(
    home_packages_match is not None
    and re.search(r"(?m)^\s*eza\s*$", home_packages_match.group(1)) is None
    and re.search(r"(?m)^    eza = \{\s*\n      enable = true;", HOME_NIX) is not None,
    "eza must be owned by programs.eza.enable and must not be repeated in home.packages",
)
require(
    "fzf, git, and Kitty intentionally remain available in the system profile too" in HOME_NIX,
    "the system-profile fzf/git/Kitty entries must remain explicitly intentional",
)
require(
    "records for audits 1–4 are not retained" in CHANGELOG
    and "intentionally unnumbered" in CHANGELOG,
    "CHANGELOG must explain the retained audit-numbering gap and unnumbered 3 November cross-check",
)

require("docs/OPTISCALER.md" in README and "OptiScaler" in README, "README must link the optional OptiScaler Proton guide")
require("docs/OPTISCALER.md" in INSTALLATION, "installation guide must point to the optional per-game OptiScaler instructions")
require("OptiScaler v0.9.4" in OPTISCALER_DOC and "575cb4df866116093df75af607e37fd70e10f5163e0f23fd5c804142e80ef0ad" in OPTISCALER_DOC, "OptiScaler guide must pin the official stable release asset and SHA-256")
require('WINEDLLOVERRIDES="dxgi=n,b" %command%' in OPTISCALER_DOC, "OptiScaler guide must include the official Proton DXGI override")
require("RX 6700 XT" in OPTISCALER_DOC and "RDNA2" in OPTISCALER_DOC and "FSR 4.1.1" in OPTISCALER_DOC, "OptiScaler guide must explain the target GPU FSR 4.1.1 limitation")
require("anti-cheat" in OPTISCALER_DOC.lower() and "do not use" in OPTISCALER_DOC.lower(), "OptiScaler guide must retain the upstream anti-cheat warning")
require("LSFG-VK" in OPTISCALER_DOC and "simultaneously" in OPTISCALER_DOC.lower(), "OptiScaler guide must warn against stacking frame-generation paths")
require("OptiScaler" not in CONFIG and "OptiScaler" not in HOME_NIX, "OptiScaler must remain an optional game-local tool, not a global NixOS/Home Manager injection")
require("docs/OPTISCALER-MANAGER.md" in README and "OptiScaler Manager" in README, "README must link the optional OptiScaler manager guide")
require("docs/OPTISCALER-MANAGER.md" in INSTALLATION and "scripts/optiscaler_manager.py" in OPTISCALER_MANAGER_DOC, "installation and manager guides must point to the optional helper")
require("scripts/optiscaler_manager.py" in OPTISCALER_MANAGER_DOC and "scripts/test-optiscaler-manager.py" in OPTISCALER_MANAGER_DOC, "manager guide must document the helper and its offline test")
require("releases/latest" in OPTISCALER_MANAGER_SCRIPT and "prerelease" in OPTISCALER_MANAGER_SCRIPT.lower() and "draft" in OPTISCALER_MANAGER_SCRIPT.lower(), "OptiScaler manager must query only the official stable-release endpoint")
require("PINNED_SHA256" in OPTISCALER_MANAGER_SCRIPT and "575cb4df866116093df75af607e37fd70e10f5163e0f23fd5c804142e80ef0ad" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must retain the pinned v0.9.4 SHA-256")
require("validate_archive_member" in OPTISCALER_MANAGER_SCRIPT and "MAX_EXTRACTED_BYTES" in OPTISCALER_MANAGER_SCRIPT and "total_size" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must validate archive paths and preflight the extracted-size limit")
require("require_regular_backup" in OPTISCALER_MANAGER_SCRIPT and "safe_backup_path" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must validate backup files and reject unsafe backup paths before mutation")
require("def game_operation_lock" in OPTISCALER_MANAGER_SCRIPT and "fcntl.flock" in OPTISCALER_MANAGER_SCRIPT and "LOCK_EX | fcntl.LOCK_NB" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler must use a fail-fast per-game file lock")
for command_name in ("command_install", "command_status", "command_rollback", "command_remove"):
    command_match = re.search(rf"(?ms)^def {command_name}\(.*?(?=^def |\Z)", OPTISCALER_MANAGER_SCRIPT)
    require(command_match is not None and "with game_operation_lock(game_dir):" in command_match.group(0),
            f"OptiScaler {command_name} must hold the per-game operation lock")
require("Could not preserve original game-file backup" in OPTISCALER_MANAGER_SCRIPT and
        OPTISCALER_MANAGER_SCRIPT.index("Could not preserve original game-file backup") <
        OPTISCALER_MANAGER_SCRIPT.index('old_rollback = backup_dir / ".rollback-previous"'),
        "OptiScaler must finish original-file backups before rotating the previous rollback")
require("automatic restoration was " in OPTISCALER_MANAGER_SCRIPT and "incomplete" in OPTISCALER_MANAGER_SCRIPT and "remove-transaction-" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must retain recovery data and roll back partial install/removal failures")
require("--confirm-offline-singleplayer" in OPTISCALER_MANAGER_SCRIPT and "Type INSTALL" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must require explicit offline-game and interactive install confirmation")
require("--replace-existing" in OPTISCALER_MANAGER_SCRIPT and "rollback_available" in OPTISCALER_MANAGER_SCRIPT and "remove_installation" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must require explicit conflict replacement and provide rollback/removal")
require("scripts/test-optiscaler-manager.py" in CONTRIBUTING and "scripts/test-optiscaler-manager.py" in CHECK_WORKFLOW, "OptiScaler manager regression tests must be documented and run in normal CI")
require("python3 scripts/test-optiscaler-manager.py" in README, "README full validation sequence must run the OptiScaler manager regression suite")
require("independent, nonofficial third-party helper" in OPTISCALER_DOC and "not developed by or affiliated with OptiScaler upstream" in OPTISCALER_DOC, "OptiScaler guide must identify the repository manager as independent and nonofficial")
require("symbolic links, hard links, reparse points" in OPTISCALER_MANAGER_DOC and "Unix special files" in OPTISCALER_MANAGER_DOC and "state JSON root" in OPTISCALER_MANAGER_DOC, "manager guide must document pre-extraction member types and state validation")
require("def parse_archive_listing" in OPTISCALER_MANAGER_SCRIPT and '"Symbolic Link"' in OPTISCALER_MANAGER_SCRIPT and '"Hard Link"' in OPTISCALER_MANAGER_SCRIPT and '"Reparse Point"' in OPTISCALER_MANAGER_SCRIPT and "def validate_state_document" in OPTISCALER_MANAGER_SCRIPT, "manager must preflight archive links and validate state")
require(
    "tempfile.NamedTemporaryFile" in OPTISCALER_MANAGER_SCRIPT
    and "dir=destination_dir" in OPTISCALER_MANAGER_SCRIPT
    and "os.replace(partial, destination)" in OPTISCALER_MANAGER_SCRIPT
    and "test_concurrent_release_downloads_use_distinct_temporary_files" in OPTISCALER_MANAGER_TEST,
    "OptiScaler downloads must use per-transfer cache temp files and a concurrent regression test",
)
require(all(name in OPTISCALER_MANAGER_TEST for name in ("test_archive_links_and_special_files_are_rejected_before_extraction", "test_load_state_rejects_non_object_json_roots", "test_load_state_validates_nested_schema_paths_hashes_and_flags")), "manager tests must cover archive entry types and malformed state JSON")
require("def pci_class_code" in VM_XML_SYNC and "lspci" in VM_XML_SYNC and '"0300", "0302", "0380"' in VM_XML_SYNC and '"0401", "0403"' in VM_XML_SYNC and "same PCI domain:bus:slot" in VM_XML_SYNC, "manual VM XML sync must verify PCI classes and same-slot pairing")
require('cat > "$MOCK_BIN/lspci"' in MANUAL_VM_BOOTSTRAP_TEST and "class=0300" in MANUAL_VM_BOOTSTRAP_TEST and "class=0403" in MANUAL_VM_BOOTSTRAP_TEST, "manual VM bootstrap regression must mock lspci after the sync helper gained PCI-class checks")
require("different physical slots" in VM_XML_SYNC_TEST and "gpu_class=gpu_class" in VM_XML_SYNC_TEST and "audio_class=audio_class" in VM_XML_SYNC_TEST, "VM XML sync tests must reject wrong PCI classes and different slots")
require("scripts/sync-vm-xml.py" in RELEASING and "scripts/test-vm-xml-sync.py" in RELEASING and "scripts/sync-vm-xml.py" in RELEASE_WORKFLOW and "scripts/test-vm-xml-sync.py" in RELEASE_WORKFLOW, "release policy must document the out-of-flake VM XML sync helper and test allowlist")
manual_attestation_input = RELEASE_WORKFLOW.partition("      target_host_validated:")[2].partition("\npermissions:")[0]
release_guard = RELEASE_WORKFLOW.partition("- name: Require successful CI and a current-enough full-system build")[2].partition("- name: Find previous version tag")[0]
require(
    "target_host_validated:" in RELEASE_WORKFLOW
    and "type: boolean" in manual_attestation_input
    and "default: false" in manual_attestation_input
    and "TARGET_HOST_VALIDATED: ${{ inputs.target_host_validated }}" in RELEASE_WORKFLOW
    and "GITHUB_REF" in release_guard
    and '"refs/heads/main"' in release_guard
    and 'TARGET_HOST_VALIDATED" == "true"' in release_guard
    and "manual target-host validation attestation" in release_guard
    and "including install.sh when changed" in manual_attestation_input
    and "including an `install.sh` change" in RELEASING
    and "non-allowlisted post-build changed-path" in RELEASING
    and release_guard.index("--workflow check.yml") < release_guard.index('if [[ -z "$build_sha" ]]')
    and release_guard.index('if [[ -z "$build_sha" ]]') < release_guard.index("manual_host_attestation=0")
    and "target_host_validated" in RELEASING
    and "Tag-triggered releases cannot" in RELEASING,
    "manual target-host attestation must be explicit, main-only, and must not bypass exact CI or the successful ancestor build baseline",
)
vm_xml_input = RELEASE_WORKFLOW.partition("      vm_xml_validated:")[2].partition("\n\npermissions:")[0]
vm_xml_guard = RELEASE_WORKFLOW.partition("- name: Require separate VM XML validation when the template changed")[2].partition("- name: Generate release notes with git-cliff")[0]
require(
    "vm_xml_validated:" in RELEASE_WORKFLOW
    and "default: false" in vm_xml_input
    and "VM_XML_VALIDATED: ${{ inputs.vm_xml_validated }}" in vm_xml_guard
    and "PREVIOUS_TAG: ${{ steps.previous.outputs.tag }}" in vm_xml_guard
    and 'git diff --quiet "$PREVIOUS_TAG" "$GITHUB_SHA" -- vm-xml' in vm_xml_guard
    and 'GITHUB_EVENT_NAME" != "workflow_dispatch"' in vm_xml_guard
    and 'GITHUB_REF" != "refs/heads/main"' in vm_xml_guard
    and 'VM_XML_VALIDATED" != "true"' in vm_xml_guard
    and "Tag-triggered releases cannot use this exception" in RELEASING
    and "vm_xml_validated=true" in RELEASING
    and "vm-xml/win10.xml" not in documented_release_paths
    and "vm-xml/win11.xml" not in documented_release_paths,
    "VM XML changes must require a separate manual-main attestation and remain outside the ancestor-build allowlist",
)
require(
    "B5 exact-CI finding is resolved" in CHANGELOG
    and "Normal CI #1609" in CHANGELOG
    and "Normal CI #1619" in CHANGELOG
    and "Normal CI #1643" in CHANGELOG
    and "Full-system Build #21" in CHANGELOG
    and "45 commits and 23 changed paths" in CHANGELOG,
    "current-source release/CI records and the corrected Build #20 scope must remain documented",
)
require(
    "docs/BTRFS-AND-KERNEL-MANAGEMENT.md" in README
    and "docs/BTRFS-AND-KERNEL-MANAGEMENT.md" in RELEASING
    and "docs/BTRFS-AND-KERNEL-MANAGEMENT.md" in RELEASE_WORKFLOW
    and "docs/BTRFS-AND-KERNEL-MANAGEMENT.md" in verification_metadata_paths
    and "docs/CACHIX-BINARY-CACHE.md" in README
    and "docs/CACHIX-BINARY-CACHE.md" in RELEASING
    and "docs/CACHIX-BINARY-CACHE.md" in RELEASE_WORKFLOW
    and "docs/CACHIX-BINARY-CACHE.md" in verification_metadata_paths
    and "docs/EAC-RT-BORE-LTO.md" in README
    and "docs/EAC-RT-BORE-LTO.md" in RELEASING
    and "docs/EAC-RT-BORE-LTO.md" in RELEASE_WORKFLOW
    and "docs/EAC-RT-BORE-LTO.md" in verification_metadata_paths,
    "Btrfs/kernel, Cachix, and EAC guides must be reflected in README and both matching documentation-only allowlists",
)
require(
    "nixosKernelManager = pkgs.callPackage ../../kernel-manager.nix { };" in HOME_NIX
    and 'xdg.desktopEntries."nixos-kernel-manager"' in HOME_NIX
    and 'icon = "nixos-kernel-manager";' in HOME_NIX,
    "Home Manager must install the native Qt Kernel Manager and expose its desktop entry",
)

require(
    'specialisation."eac-cachyos-signed".configuration' in FLAKE
    and 'cachyosEacPackages = cachyosPkgs.callPackage "${cachyos-kernel}/eac/default.nix" {' in FLAKE
    and 'cachyosEacVersion = "7.3.7-2";' in FLAKE
    and 'cachyosEacKernelHash = "sha256-F0tSYYjsobYz0JxiVoXHLpS7inQElZCSAFJGyK2CUT8=";' in FLAKE
    and 'cachyosEacHeadersHash = "sha256-KTaJTo9D6PPK6Am0BeDYnh1IfO2i34+rwHSuJUw6U4I=";' in FLAKE
    and 'cachyosEacLib =' in FLAKE
    and 'sourceVersions."linux-cachyos-eac"' in FLAKE
    and 'sourceVersions."linux-cachyos-eac-headers"' in FLAKE
    and 'cachyosEacKernelPackages = cachyosEacPackages.linuxPackages-cachyos-eac;' in FLAKE
    and 'boot.kernelPackages = lib.mkForce cachyosEacKernelPackages;' in FLAKE
    and 'boot.kernelPatches = lib.mkForce [ ];' in FLAKE
    and 'systemd-boot-cachyos-signed' in FLAKE
    and 'cachyos-eac-signing-key' in FLAKE
    and 'boot.loader.systemd-boot.extraInstallCommands' in FLAKE
    and 'EFI/systemd/systemd-bootx64.efi' in FLAKE
    and 'EFI/BOOT/BOOTX64.EFI' in FLAKE
    and 'system.activationScripts.cachyosEacSbctlCustomCA' in FLAKE
    and '/var/lib/sbctl/keys/custom/db/cachyos-eac-ca.der' in FLAKE
    and 'install" -D -m 0644' in FLAKE
    and 'ln" -sfn' not in FLAKE
    and 'sbctl" sign "$kernel_image"' in FLAKE
    and 'sbverify" --cert "$db_cert" "$kernel_image"' in FLAKE
    and 'sbverify" --cert "$eac_ca_pem" "$signed_loader"' in FLAKE
    and 'sbverify" --cert "$eac_ca_pem" "$kernel_image"' in FLAKE
    and 'if [[ "$kernel_image" == *-eac-* ]]' in FLAKE
    and 'nix_bin="${config.nix.package}/bin/nix"' in FLAKE
    and 'flake_source="${self.outPath}"' in FLAKE
    and '"$nix_bin" build --no-link --no-update-lock-file --print-out-paths' in FLAKE
    and '"$flake_source#nixosConfigurations.nixos.config.system.build.uki"' in FLAKE
    and 'eac_toplevel_store="$("$nix_bin" build --no-link --no-update-lock-file --print-out-paths' in FLAKE
    and 'configuration.system.build.toplevel' in FLAKE
    and 'eac_kernel_source="$eac_toplevel_store/kernel"' in FLAKE
    and 'eac_initrd_source="$eac_toplevel_store/initrd"' in FLAKE
    and 'eac_kernel_params="$("${pkgs.coreutils}/bin/cat" "$eac_toplevel_store/kernel-params")"' in FLAKE
    and '${config.system.build.uki}' not in FLAKE
    and 'eac_uki_store' not in FLAKE
    and 'eac_uki_source' not in FLAKE
    and 'daily_uki_source="$daily_uki_store/${config.system.boot.loader.ukiFile}"' in FLAKE
    and 'eac_kernel_name="nixos-cachyos-eac-${cachyosEacVersion}-vmlinuz"' in FLAKE
    and 'eac_initrd_name="nixos-cachyos-eac-${cachyosEacVersion}-initrd"' in FLAKE
    and 'eac_entry_target="$esp/loader/entries/nixos-cachyos-eac.conf"' in FLAKE
    and 'cleanup_eac_bootstrap()' in FLAKE
    and 'if [[ ! -s "$eac_entry_tmp" ]]' in FLAKE
    and 'EAC Type #1 entry failed validation' in FLAKE
    and 'grep" -Fq intel_iommu=on "$eac_entry_tmp"' in FLAKE
    and 'sbverify" --cert "$eac_ca_pem" "$eac_kernel_source"' in FLAKE
    and 'sbverify" --cert "$eac_ca_pem" "$eac_kernel_target"' in FLAKE
    and 'sbctl" sign --save "$daily_uki_target"' in FLAKE
    and 'sbctl" sign --save "$eac_kernel_target"' not in FLAKE
    and 'sbctl" remove-file "$tracked_file"' in FLAKE
    and 'boot.initrd.secrets == { };' in FLAKE
    and 'bootctl" --esp-path="$esp" set-default "$daily_uki_name"' in FLAKE
    and "EAC kernel/initrd copies owned by this integration" in EAC_KERNEL_GUIDE
    and 'EFI/Linux/nixos-cachyos-scx-test-' in EAC_KERNEL_GUIDE
    and 'EFI/Linux/nixos-cachyos-eac-' in EAC_KERNEL_GUIDE
    and 'Measured UKI: yes' in EAC_KERNEL_GUIDE
    and 'Measured OS: yes' in EAC_KERNEL_GUIDE
    and 'daily SCX UKI was separately' in EAC_KERNEL_GUIDE
    and 'confirmed to boot correctly' in EAC_KERNEL_GUIDE
    and 'CachyOS EAC CA' in EAC_KERNEL_GUIDE
    and 'NixOS Type #1 generation' in EAC_KERNEL_GUIDE
    and 'recovery choices' in EAC_KERNEL_GUIDE
    and 'direct Type #1 systemd-boot entry' in README
    and 'Fortnite launched successfully on the reference host on 2026-12-05' in README
    and 'EAC selection is one-shot' in README
    and 'EFI/cachyos-eac/systemd-bootx64.efi' not in FLAKE
    and '"module.sig_enforce=1"' in FLAKE
    and '"lockdown=integrity"' in FLAKE
    and '"lsm=landlock,lockdown,yama,integrity,bpf"' in FLAKE
    and FLAKE.count('"intel_iommu=on"') == 2
    and '`intel_iommu=on`' in EAC_KERNEL_GUIDE
    and "both AMD and Intel hosts" in EAC_KERNEL_GUIDE
    and "Boot selection and daily-default behavior" in EAC_KERNEL_GUIDE
    and "sudo bootctl set-oneshot nixos-cachyos-eac.conf" in EAC_KERNEL_GUIDE
    and "The one-shot selection is consumed by the next boot" in EAC_KERNEL_GUIDE
    and "Fortnite launched successfully" in EAC_KERNEL_GUIDE
    and "generation-specific Type #1" in EAC_KERNEL_GUIDE
    and "entry created by the current post-install hook" in EAC_KERNEL_GUIDE
    and 'rtBoreLtoV3EacKernelFor' not in FLAKE
    and 'eacKernelStructuredExtraConfig' not in FLAKE
    and "docs/EAC-RT-BORE-LTO.md" in README
    and 'specialisation."eac-cachyos-signed"' in KERNEL_BUILD
    and 'specialisation."eac-cachyos-signed"' in CACHE_WORKFLOW
    and 'specialisation."eac-rt-bore-lto"' not in KERNEL_BUILD
    and 'specialisation."eac-rt-bore-lto"' not in CACHE_WORKFLOW
    and ".#cachyos-eac-kernel^*" in KERNEL_BUILD
    and ".#cachyos-eac-systemd-boot" in KERNEL_BUILD
    and "sbverify --cert" in KERNEL_BUILD
    and "sbverify --cert" in CACHE_WORKFLOW
    and "Verify the official CachyOS EAC kernel and headers package signatures" in CACHE_WORKFLOW
    and "Verify the official CachyOS EAC kernel and headers package signatures" in KERNEL_BUILD
    and "EXPECTED_EAC_VERSION: 7.3.7-2" in CACHE_WORKFLOW
    and "EXPECTED_EAC_VERSION: 7.3.7-2" in KERNEL_BUILD
    and "Authentic CachyOS EAC kernel archive hash differs from the pinned Nix hash" in CACHE_WORKFLOW
    and "Authentic CachyOS EAC headers archive hash differs from the pinned Nix hash" in CACHE_WORKFLOW
        and "Authentic CachyOS EAC kernel archive hash differs from the pinned Nix hash" in KERNEL_BUILD
    and "Authentic CachyOS EAC headers archive hash differs from the pinned Nix hash" in KERNEL_BUILD
        and 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_KERNEL_FILENAME.sig"' in KERNEL_BUILD
        and 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"' in KERNEL_BUILD
    and CACHE_WORKFLOW.index('gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"') < CACHE_WORKFLOW.index('actual_kernel_hash="$(cat "$RUNNER_TEMP/cachyos-eac-kernel.sha256")"')
        and KERNEL_BUILD.index('gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"') < KERNEL_BUILD.index('actual_kernel_hash="$(cat "$RUNNER_TEMP/cachyos-eac-kernel.sha256")"')
    and "cachyos.db" not in CACHE_WORKFLOW
    and "cachyos.db" not in KERNEL_BUILD
    and 'cachyosEacMirrorRepo = "https://cdn77.cachyos.org/repo/x86_64/cachyos/"' in FLAKE
    and 'cachyosEacArchiveRepo = "https://archive.cachyos.org/archive/cachyos/"' in FLAKE
    and 'url = "${cachyosEacArchiveRepo}linux-cachyos-eac-${cachyosEacVersion}-x86_64.pkg.tar.zst";' in FLAKE
    and 'url = "${cachyosEacArchiveRepo}linux-cachyos-eac-headers-${cachyosEacVersion}-x86_64.pkg.tar.zst";' in FLAKE
    and "if args ? urls then" in FLAKE
    and "urls = map mapCachyosEacUrl args.urls;" in FLAKE
    and "else if args ? url then" in FLAKE
    and "url = mapCachyosEacUrl args.url;" in FLAKE
    and 'CACHYOS_PACKAGE_SIGNING_FINGERPRINT: 882DCFE48E2051D48E2562ABF3B607488DB35A47' in CACHE_WORKFLOW
    and 'CACHYOS_PACKAGE_SIGNING_FINGERPRINT: 882DCFE48E2051D48E2562ABF3B607488DB35A47' in KERNEL_BUILD
    and "gpg --batch --verify" in CACHE_WORKFLOW
    and "gpg --batch --verify" in KERNEL_BUILD
    and "CachyOS EAC CA" in EAC_KERNEL_GUIDE
    and "7.3.7-2" in EAC_KERNEL_GUIDE
    and "Do not enable Secure Boot" in EAC_KERNEL_GUIDE
    and "sbctl enroll-keys --microsoft --custom" in EAC_KERNEL_GUIDE
    and "ASUS-specific rule" in EAC_KERNEL_GUIDE
    and "EFI/BOOT/BOOTX64.EFI" in EAC_KERNEL_GUIDE
    and "sign/re-sign either binary" in EAC_KERNEL_GUIDE
    and "does not compile a custom EAC kernel" in EAC_KERNEL_GUIDE
    and "does not enroll" in EAC_KERNEL_GUIDE
    and "linux-cachyos-rt-bore-lto-scx-test" in EAC_KERNEL_GUIDE
    and "build or publish the primary daily kernel" in CACHE_GUIDE
    and "Cachix signatures authenticate Nix store paths only" in CACHE_GUIDE,
    "the EAC profile must use the official pinned CachyOS signed kernel/bootloader/CA artifacts, install the signed loader at the standard paths, sign normal kernels with the local DB key, preserve the EAC signature, and keep firmware enrollment as an explicit host-side step",
)

require(
    "Optional Secure Boot and EAC direct-kernel boot" in INSTALLATION
    and "the host does not yet have its own sbctl DB key pair" in INSTALLATION
    and "skips the daily UKI and EAC" in INSTALLATION
    and "BACKUP_MOUNT" in INSTALLATION
    and "PK`, `KEK`, `db`, and `dbx`" in INSTALLATION
    and "sudo sbctl create-keys" in INSTALLATION
    and "sudo sbctl enroll-keys --microsoft --custom" in INSTALLATION
    and "--firmware-builtin" in INSTALLATION
    and "bootctl set-oneshot nixos-cachyos-eac.conf" in INSTALLATION
    and "nixos-cachyos-scx-test-*.efi" in INSTALLATION
    and "nixos-cachyos-eac-7.3.7-2-vmlinuz" in INSTALLATION
    and "Type #1 entry" in INSTALLATION
    and "boot.initrd.secrets" in INSTALLATION
    and "Measured OS: yes" in INSTALLATION
    and "The one-shot selection is consumed by that boot" in INSTALLATION
    and "both `iommu.passthrough=0` and `intel_iommu=on`" in INSTALLATION
    and "generation-specific `(eac-cachyos-signed)` Type #1 entry" in INSTALLATION
    and "Fortnite launched successfully" in INSTALLATION
    and "do not restore factory keys" in INSTALLATION.lower()
    and "Optional Secure Boot on a fresh install" in README
    and "first boot uses the normal NixOS generation entry" in README,
    "the clean-install guide must document the two-stage first boot, ESP/UEFI/local-key backups, ASUS-safe enrollment, daily UKI plus direct EAC kernel/initrd install, signature and one-shot boot tests, Secure Boot activation, and recovery",
)

require(
    'fallback_loader="$esp/EFI/systemd/systemd-boot-fallbackx64.efi"' in FLAKE
    and 'sbctl" sign "$fallback_loader"' in FLAKE
    and 'sbverify" --cert "$db_cert" "$fallback_loader"' in FLAKE
    and 'sbverify" --cert "$eac_ca_pem" "$fallback_loader"' in FLAKE
    and "systemd-boot-fallbackx64.efi" in EAC_KERNEL_GUIDE
    and "previous-loader recovery copy" in EAC_KERNEL_GUIDE
    and "EFI/BOOT/BOOTX64.EFI" in EAC_KERNEL_GUIDE,
    "the retained systemd-boot recovery copy must be preserved and locally signed without replacing the CachyOS loader or removable-media fallback",
)


# Audit remediation: keep release history, live lock provenance, and UI labels in sync.
serpantinum_node_name = root_inputs.get("serpantinum")
serpantinum_node = lock_nodes.get(serpantinum_node_name, {}) if isinstance(serpantinum_node_name, str) else {}
serpantinum_inputs = serpantinum_node.get("inputs", {})


def locked_input_revision(node_name: object) -> str | None:
    if not isinstance(node_name, str):
        return None
    return lock_nodes.get(node_name, {}).get("locked", {}).get("rev")


serpantinum_revisions = {
    "source": serpantinum_node.get("locked", {}).get("rev"),
    "nixpkgs": locked_input_revision(serpantinum_inputs.get("nixpkgs")),
    "ski": locked_input_revision(serpantinum_inputs.get("ski")),
    "wallpapers": locked_input_revision(serpantinum_inputs.get("serpantinum-wallpapers")),
}
require(
    'serpantinumBasePackage = serpantinum.packages.${system}.default;' in FLAKE
    and 'cargoHash = "sha256-Pm/Y38SiYvKLRLNJkzmhPFvm+zlK0uRZMvxG+nSIIOs=";' in FLAKE
    and 'serpantinumPackage = serpantinumBasePackage.override {' in FLAKE
    and 'inherit serpantinum serpantinumPackage;' in FLAKE
    and 'serpantinumPackage ? null' in HOME_NIX
    and 'package = lib.mkIf (serpantinumPackage != null) serpantinumPackage;' in HOME_NIX,
    "the pinned Serpantinum package must use the verified Gamma vendor hash through Home Manager",
)

require(
    all(isinstance(revision, str) and revision in SERPANTINUM_DOC for revision in serpantinum_revisions.values())
    and all(stale not in SERPANTINUM_DOC for stale in (
        "39664d3a6e974c60466c3d4b39320ea105cc8d0f",
        "e713fda5ec9fad59317d86214b1ee646a11896ea",
        "da86be971132601ab1ac3ea39600fc4c002dac2d",
    )),
    "Serpantinum guide must match its source, nested Nixpkgs, Ski, and wallpaper revisions in flake.lock",
)

require(
    "rtBoreLtoV3ScxTestKernelPackagesFor config.kumutuk.host.kernelKcfi" in KERNEL_MANAGER_GUI
    and "rtBoreLtoV3ScxTestKernelPackagesFor" in KERNEL_MANAGER_SCRIPT
    and "rtBoreLtoV3KernelPackagesFor" not in KERNEL_MANAGER_GUI
    and "rtBoreLtoV3KernelPackagesFor" not in KERNEL_MANAGER_SCRIPT,
    "Qt and terminal Kernel Manager profile detection must match the active Flake kernel expression",
)
require(
    "return kDefaultFlake;" in KERNEL_MANAGER_GUI
    and "NIXOS_CONFIG_FLAKE" not in KERNEL_MANAGER_GUI
    and 'allowed_flake="/etc/nixos/nixos"' in KERNEL_MANAGER_PACKAGE,
    "Kernel Manager GUI and privileged Polkit helper must inspect/update the same fixed deployed Flake",
)
require(
    'if [ "$GUEST" = "win11" ]; then' in VFIO_HOOK
    and "prepare|restore)" in VFIO_HOOK
    and "Refusing $ACTION for win11" in VFIO_HOOK
    and "Do not define or start this as a GPU-passthrough VM" in README
    and "do not define or start this template as a GPU-passthrough VM" in INSTALLATION,
    "the unbooted Win11 template must remain blocked from the Win10-only VFIO hook and be documented as experimental",
)

test_files = sorted(path for path in (ROOT / "scripts").glob("test-*") if path.is_file())
test_files_in_normal_ci = [
    path for path in test_files
    if path.relative_to(ROOT).as_posix() in CHECK_WORKFLOW
]
require(
    len(test_files) == 26
    and len(test_files_in_normal_ci) == len(test_files)
    and "**63 matching unique literal paths**" in MIGRATION_GUIDE
    and f"the {len(test_files)} `scripts/test-*` files run by normal" in MIGRATION_GUIDE,
    "Migration guide must report the 63-path release allowlist and the complete normal-CI regression-test count",
)

require(
    'specialisation."eac-cachyos-signed"' in BTRFS_KERNEL_GUIDE
    and "eac-rt-bore-lto" not in BTRFS_KERNEL_GUIDE,
    "Btrfs/kernel guide must name the current official signed EAC specialisation, not its removed predecessor",
)

kernel_workflow_name = next(
    (line.split(":", 1)[1].strip() for line in KERNEL_BUILD.splitlines() if line.startswith("name:")),
    "",
)
require(
    kernel_workflow_name == "CachyOS EAC kernel verification (manual)"
    and kernel_workflow_name in EAC_KERNEL_GUIDE
    and kernel_workflow_name in CACHE_GUIDE
    and "CachyOS Kernel Build (manual)" not in EAC_KERNEL_GUIDE
    and "CachyOS Kernel Build (manual)" not in CACHE_GUIDE,
    "EAC and Cachix guides must use the actual kernel-build.yml display name",
)

require(
    "serpantinum msg toggle settings" in HOME_NIX
    and "volume slider / settings overlay" in README
    and "volume slider / settings overlay" in SERPANTINUM_DOC
    and "keybind cheat sheet" not in README
    and "keybind cheat sheet" not in SERPANTINUM_DOC,
    "SUPER+T documentation must describe the settings overlay bound in Home Manager",
)

require(
    "### Current hypridle thresholds — 2026-12-04" in CHANGELOG
    and all(f"{seconds} seconds" in CHANGELOG for seconds in (600, 1200, 1205, 3600))
    and "300/305-second lock/DPMS values; it is historical" in CHANGELOG,
    "Changelog must distinguish current 600/1200/1205/3600-second hypridle values from the historical 300/305-second note",
)

require(
    "hyprlandMonitorMode" not in HOME_NIX
    and "hyprlandMonitorMode" not in HOST_SETTINGS
    and "monitorMode" in HOST_SETTINGS,
    "Host settings and Home Manager must use the current monitorMode option/local name consistently",
)

require(
    "Both profiles inherit the" not in EAC_KERNEL_GUIDE,
    "EAC UKI guide must not contain the truncated 'Both profiles inherit the' sentence",
)

historical_audit_phrase = "Historical audit comparison (superseded by subsequent main commits and releases)"
require(
    all(historical_audit_phrase in document for document in (INSTALLATION, CONTRIBUTING, DISCLAIMER, MIGRATION_GUIDE)),
    "Repeated six-commit/15-path installer comparison must be clearly labelled as a historical audit snapshot",
)

latest_release_line = next(
    (line for line in INSTALLATION.splitlines() if line.startswith("> **Latest published release:**")),
    "",
)
require(
    "/releases/latest" in latest_release_line
    and "v1." not in latest_release_line,
    "Installation guide must link to the live latest release instead of hard-coding a stale tag",
)

expected_release_records = {
    "v1.7.3": ("181404f16e11b8b742f7933bcd48bc4b01c18acd", "ce5af67b05905828580cd0320959b85683a7345344b5dc82daba985bdc3649c8"),
    "v1.7.2": ("8894a8480044c28e331a1816e8589a2e95b076e4", "1993ae57680b3b338737e3e17ad3bc2bf2f959a084c9b2fc0f73c657ceba75c0"),
    "v1.7.1": ("8a3efc1aa5a56cb3f6c5875e2f4546a496f544b6", "06a45d40238c65029553cb85a813848a6afe4656376585f1c5eb8beafa404b86"),
    "v1.7.0": ("e2dd90d025312c4467728e40cb55a750b8dcb6db", "b1bfa96dfbecada0b2f992d96fe8f436fa33405a1ab9d3764a05f9b4a3bb21e6"),
    "v1.6.9": ("201270316be6bd393a524f42945f010c94bfbcdb", "22db8e4e24882ca9f7383c7964860360cacb449e481e0bea74bb57e9a64a1d1c"),
    "v1.6.8": ("ba9481f7617fd97f62624b33bc68d8295fe89593", "4b989936e24a0af09abbd52303cc7b53a5156f030404d80058127f0dbe524e7a"),
    "v1.6.7": ("fe263dcf5cf5435c10ea0b0debfa15c8b1605a2e", "25ec9b80f89770af6a3f483004395b81a0311cfc43eba67b31ecb74488c82a5a"),
    "v1.6.6": ("9756540f7fc8f33915e4eb7df576ded7580514fb", "7d3af2e83e986ebe223ac1267455315ac42112f79124084302cfb7a80bc74e49"),
    "v1.6.5": ("4d8f2fad6a6a058a9afd2d67c465749e54b0424d", "ea49cc61f77ce4655aed9924096e3ea456d5d3fb6b5c5be06cd42c6ffa8f3ed1"),
    "v1.6.4": ("b0e33d963ce4996104e1414cdce60c57fdebeebf", "f3d634da6d8f53c1c8f74126764a7fe5bcc64292505140387e235bf168960719"),
}
# Runs #88 and #89 published and removed earlier v1.7.3 instances.
# Release run #90 re-published the currently active tag/release; validate its
# exact source commit and GitHub-reported source ZIP digest below.
release_index = CHANGELOG.find("## [v1.7.3] - 2026-12-04")
older_release_index = CHANGELOG.find("## [v1.6.3] - 2026-11-26")
require(
    release_index >= 0
    and older_release_index > release_index
    and all(f"## [{version}]" in CHANGELOG and source_sha in CHANGELOG and zip_sha in CHANGELOG
            for version, (source_sha, zip_sha) in expected_release_records.items()),
    "Changelog must include exact provenance for every published release from v1.6.4 through v1.7.3",
)

published_section = CHANGELOG[release_index:CHANGELOG.find("## [v1.7.2] - 2026-12-04")]
require(
    "Release run #90" in published_section
    and "469531435" in published_section
    and expected_release_records["v1.7.3"][0] in published_section
    and expected_release_records["v1.7.3"][1] in published_section
    and "517,282 bytes" in published_section,
    "The active v1.7.3 section must record Release #90 and its exact source/ZIP provenance",
)

require(
    "The latest published release is" not in RELEASING
    and "Release ID `469531435`" in RELEASING
    and expected_release_records["v1.7.3"][0] in RELEASING
    and expected_release_records["v1.7.3"][1] in RELEASING,
    "RELEASING must use the dynamic latest-release link and document the active v1.7.3 provenance",
)


# Guard against release records that reference tags the repository does not actually have.
# Skipped in archive-only runs (for example the extracted source-ZIP regression), which
# have no .git directory; CI runs from a full checkout with fetch-depth 0.
def _local_git_tags():
    try:
        result = subprocess.run(
            ["git", "-C", str(ROOT), "tag", "--list", "v[0-9]*"],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return set(result.stdout.split())

if (ROOT / ".git").exists():
    _tags = _local_git_tags()
    if _tags is not None:
        require(
            all(version in _tags for version in expected_release_records),
            "Every published-release changelog record must reference an existing local Git tag",
        )

require(
    CHANGELOG.startswith("# Changelog")
    and CHANGELOG.find("## [Unreleased]") < CHANGELOG.find("### Break the daily/EAC UKI derivation cycle")
    and CHANGELOG.find("### Fix EAC specialisation boot failure — 2026-12-03")
        < CHANGELOG.find("### Experimental EAC RT-Bore-LTO kernel profile — 2026-12-02"),
    "Changelog event notes must remain beneath [Unreleased] and retain descending chronology",
)

fix_event_start = CHANGELOG.find("### Fix EAC specialisation boot failure — 2026-12-03")
next_event_start = CHANGELOG.find("### Weekly flake lock refresh — 2026-12-03", fix_event_start)
require(
    fix_event_start >= 0
    and next_event_start > fix_event_start
    and "- Stop forcing module-signature enforcement" in CHANGELOG[fix_event_start:next_event_start],
    "The EAC specialisation boot-failure worklog entry must retain its complete bullet content after chronological relocation",
)

if __name__ == "__main__":
    test_error_exit_contract()
    exit_on_errors(errors)
 and "easyanticheat-eos-module.nix easyanticheat-eos-package.nix" in README and "copy all twelve required Nix/flake and native application source files" not in README and "copy all eight required Nix/flake files" not in README and "copy all seven required Nix/flake files" not in README and "copy all six required Nix/flake files" not in README and "copy all five required Nix/flake files" not in README and "four flake files" not in README, "README must describe the thirteen-source migration accurately (hosts/ layout, Qt applications, RADV package, and the two local EAC module sources)")
require("host-settings.nix" in INSTALLATION, "INSTALLATION must point to the host-settings.nix customization module")
require(
    "scriptsDir =" in CONFIG
    and "builtins.pathExists ../../scripts" in CONFIG
    and 'builtins.readFile "${scriptsDir}/host-profile.sh"' in CONFIG
    and 'builtins.readFile "${scriptsDir}/automated-vm-backup.sh"' in CONFIG
    and '"${scriptsDir}/backup-vm.sh"' in CONFIG,
    "embedded NixOS scripts must resolve from either the deployed flake-local copy or the full repository checkout",
)
require(
    "homeScriptsDir =" in HOME_NIX
    and "builtins.pathExists ../../scripts" in HOME_NIX
    and "../../../scripts" in HOME_NIX
    and 'builtins.readFile "${homeScriptsDir}/waybar-amdgpu.sh"' in HOME_NIX,
    "Home Manager's AMDGPU reader must resolve from either the deployed flake-local scripts copy or the repository-root scripts directory",
)
require(
    'sudo cp -a "$REPO/scripts/." /etc/nixos/nixos/scripts/' in README
    and "/etc/nixos/vm-xml/" in README
    and "sudo cp -a /tmp/repo/scripts/. /mnt/etc/nixos/nixos/scripts/" in INSTALLATION
    and "/mnt/etc/nixos/vm-xml/" in INSTALLATION
    and "/etc/nixos/nixos/scripts/" in MIGRATION_GUIDE
    and "/etc/nixos/nixos/vm-xml/" not in MIGRATION_GUIDE,
    "installation and migration documentation must distinguish flake scripts from repository-level VM XML templates",
)
require(
    f"text = {chr(0xF023)};" in HOME_NIX
    and "N I X O S   /   K I N G   G R E Y" not in HOME_NIX
    and "ENTER PASSWORD TO UNLOCK" not in HOME_NIX
    and "text =   $USER" not in HOME_NIX
    and "path = screenshot" in HOME_NIX
    and "blur_passes = 3" in HOME_NIX
    and "blur_size = 7" in HOME_NIX
    and "brightness = 0.72" in HOME_NIX
    and "size = 480, 340" not in HOME_NIX
    and "position = 0, 72" in HOME_NIX
    and "valign = bottom" in HOME_NIX
    and re.search(r'(?m)^\s*text\s*=\s*;', HOME_NIX) is None,
    "Fullscreen Hyprlock must use a blurred screenshot, omit the center card and place the password field at the bottom",
)
require(
    "The helper synchronizes `/var/lib/libvirt/win10.xml` only when `win10` is registered" in README
    and "if neither condition is met, it writes no VM XML" in README
    and "Fresh XML generation is deferred to the documented post-install VM-preparation flow" in README,
    "README must distinguish existing VM synchronization from deferred new-VM XML generation",
)
require(
    "On a new VM, it starts from the repository template." not in README
    and "only a genuinely new, unregistered VM starts from the reviewed template." not in README,
    "README retains a stale claim that install.sh creates XML from the template for a new VM",
)
require(
    "For a new, unregistered VM with no deployed XML, the helper writes no VM XML." in DISCLAIMER
    and "Fresh XML generation is deferred to the documented post-install VM-preparation flow" in DISCLAIMER
    and "For a new domain, the repository XML template is used." not in DISCLAIMER,
    "DISCLAIMER must describe deferred new-VM XML generation rather than the old template behavior",
)
require(
    'assertion = lib.versionAtLeast config.programs.hyprland.package.version "0.55.0";' in CONFIG,
    "configuration must enforce the Hyprland Lua API minimum during evaluation",
)
require(
    'hl.curve("windowSpring", { type = "spring", mass = 1, stiffness = 160, damping = 24 })' in HOME_NIX
    and 'hl.curve("panelSpring", { type = "spring", mass = 1, stiffness = 190, damping = 27 })' in HOME_NIX
    and 'leaf = "windowsIn"' in HOME_NIX
    and 'leaf = "windowsOut"' in HOME_NIX
    and 'style = "popin 92%"' in HOME_NIX
    and 'style = "slidevert"' in HOME_NIX
    and 'style = "slidefadevert 12%"' in HOME_NIX
    and 'leaf = "fadeSwitch"' in HOME_NIX
    and 'leaf = "fadePopupsIn"' in HOME_NIX
    and 'leaf = "specialWorkspaceIn"' in HOME_NIX
    and 'leaf = "windowsMove"' in HOME_NIX
    and 'style = "loop"' not in HOME_NIX,
    "Hyprland motion profile must cover windows, focus fades, layers, workspaces, and special workspaces without perpetual loops",
)
require(
    "four Nix source files required at the time" in CHANGELOG
    and "fifth required source file" in CHANGELOG
    and "sixth" in CHANGELOG
    and "current preflight and regression coverage require all six" in CHANGELOG
    and "current preflight and regression coverage require all five" not in CHANGELOG,
    "CHANGELOG must distinguish the historical four/five-file preflight from the six-source preflight that preceded host-settings.nix",
)
require(
    "cp /mnt/etc/nixos/hardware-configuration.nix /tmp/repo/nixos/hosts/nixos/hardware-configuration.nix" in README
    and "cp /mnt/etc/nixos/hosts/nixos/hardware-configuration.nix" not in README
    and "`nixos-generate-config` already creates `/mnt/etc/nixos/configuration.nix`" in INSTALLATION
    and "/mnt/etc/nixos/hosts/nixos/configuration.nix" not in INSTALLATION,
    "manual install guides must copy the generated hardware configuration from /mnt/etc/nixos and must not claim nixos-generate-config writes a hosts/ subtree",
)


require("### Earlier unreleased work (2026-10-28)" not in CHANGELOG, "CHANGELOG still has an empty same-level group heading")
require("### Eighth audit follow-up — 2026-10-30" in CHANGELOG, "CHANGELOG must record the eighth audit follow-up")
require("### Ninth audit follow-up — 2026-10-30" in CHANGELOG, "CHANGELOG must record the ninth audit follow-up")
require("Historical pre-v2 design note (superseded 2026-10-29)" in CHANGELOG and "That statement no longer describes the current configuration" in CHANGELOG, "CHANGELOG must clearly supersede the old LSFG-VK v1 decision")
require(
    "formerly retained below a dated status preface" in CHANGELOG
    and "was removed from the current tree on 15 November 2026" in CHANGELOG,
    "CHANGELOG must identify the Turkish archive as a retired historical source",
)
require("kumutuk.host" in INSTALLATION and "approximately lines" not in INSTALLATION, "INSTALLATION must point to the current host-settings.nix kumutuk.host block")
wallpaper = re.search(r'(?m)^\s*wallpaperVideo\s*=\s*"([^"]+/Downloads/[^"]+)"\s*;', HOME_NIX) or re.search(r'(?m)^\s*default\s*=\s*"([^"]*Downloads/[^"]+)";\s*$', HOST_SETTINGS)
require(wallpaper is not None and wallpaper.group(1).split("/")[-1] in INSTALLATION, "INSTALLATION wallpaper default must match the exact host-settings.nix filename")
require("installer backups are not automatically pruned" in CHANGELOG, "CHANGELOG must describe current backup retention rather than the historical five-backup policy")
require("verified current kernel defaults" in CHANGELOG and "0c035b2c" in CHANGELOG and "91c4d58e" in CHANGELOG, "CHANGELOG must distinguish current kernel parameters and record the historical IOMMU transition")
require(
    "7.3.3" in CONFIG
    and "historical" in CONFIG
    and "current version is determined by nixos/flake.lock" in CONFIG
    and "current flake.lock resolves 7.3.4" not in CONFIG,
    "kernel comments must distinguish the historical 7.3.3 BTF failure from the current lock-derived version",
)
require("amdgpu.ppfeaturemask" in CHANGELOG and "amdgpu.featuremask" not in CHANGELOG, "CHANGELOG must use the documented amdgpu.ppfeaturemask parameter name")
require("older `[1.2.0]` archive entry" in CHANGELOG and "`2a7a:8a47` is absent" in CHANGELOG and "f46b8ac8" in CHANGELOG and "fbd105c8" in CHANGELOG, "CHANGELOG must state current USB passthrough IDs and trace their history")
latency_vars = re.search(r"environment\.sessionVariables\s*=\s*\{(.*?)\};", CONFIG, re.DOTALL)
require(latency_vars is not None and re.search(r'(?m)^\s*LOW_LATENCY_LAYER\s*=\s*"1";', latency_vars.group(1)), "current configuration must opt in to low_latency_layer v0.2.0")
require(latency_vars is not None and not re.search(r"(?m)^\s*LOW_LATENCY_LAYER_REFLEX\s*=", latency_vars.group(1)), "Reflex must remain unset globally")

require("services.input-remapper.enable = true" in README and "input-remapper" in CONFIG and "services.input-remapper.enable" not in CONFIG, "README must disclose that input-remapper is installed but its daemon is not enabled")
require("Inspect active layers with:" in README and README.find("VK_LOADER_DEBUG=layer vulkaninfo") > README.find("Inspect active layers with:") and README.find("**CS2 / Source 2 note:**") > README.find("VK_LOADER_DEBUG=layer vulkaninfo"), "README layer-inspection command must follow its introduction before the separate CS2 note")
require("[0-9]+x[0-9]+(@[0-9.]+)?" in HOME_NIX, "WuWa monitor parser must accept resolutions with or without a refresh-rate suffix")
mpvpaper_service = (
    HOME_NIX.partition('mpvpaper = lib.mkIf (monitorOutput != "") {')[2]
    .partition('mpvpaper-watchdog = lib.mkIf (monitorOutput != "") {')[0]
)
require(
    re.search(r'"-l"\s+"bottom"', mpvpaper_service) is not None and '"-p"' in mpvpaper_service,
    "mpvpaper must use layer-shell bottom above Serpantinum's background wallpaper surface while retaining auto-pause",
)
require(
    'Description = "Stop the live wallpaper while Brave, Helium, or GameMode is active."' in HOME_NIX
    and 'Description = "Send GameMode state changes through the desktop notification service."' in HOME_NIX,
    "mpvpaper and GameMode unit descriptions must match the active Brave/Helium and desktop-notification integrations",
)
wuwa_auto_script = (
    HOME_NIX.partition('"hypr/scripts/wuwa-auto.sh" = {')[2]
    .partition('"hypr/scripts/auto-translate.sh" = {')[0]
)
auto_translate_script = (
    HOME_NIX.partition('"hypr/scripts/auto-translate.sh" = {')[2]
    .partition('home.file.".local/bin/waybar-temperature.sh" = {')[0]
)
require(
    'CloseNotification u "$notification_id"' in wuwa_auto_script
    and 'NOTIF_MAIN_ID=$(notify-send --print-id --replace-id "$NOTIF_MAIN_ID"' in wuwa_auto_script
    and 'NOTIF_CHOICE_ID=$(notify-send --print-id --replace-id "$NOTIF_CHOICE_ID"' in wuwa_auto_script
    and "dunstctl close" not in wuwa_auto_script
    and 'NOTIF_ID=$(notify-send --print-id --replace-id "$NOTIF_ID"' in auto_translate_script,
    "desktop notification scripts must use server-returned Freedesktop IDs, not Dunst-only commands or hard-coded IDs",
)
gamemode_notify_script = (
    HOME_NIX.partition('gamemodeNotifyScript = pkgs.writeShellScriptBin "gamemode-notify"')[2]
    .partition("'';")[0]
)
require(
    "GameRegistered" in gamemode_notify_script
    and "GameUnregistered" in gamemode_notify_script
    and gamemode_notify_script.count("refresh_wallpaper_watchdog") == 3
    and 'if [[ -n ${lib.escapeShellArg monitorOutput} ]]; then' in gamemode_notify_script
    and "--no-block restart mpvpaper-watchdog.service" in gamemode_notify_script,
    "GameMode D-Bus transitions must asynchronously refresh the live-wallpaper watchdog only when a monitor is configured",
)
hypridle_start = HOME_NIX.index("listener = [")
hypridle_end = HOME_NIX.index("\n  */", hypridle_start)
hypridle_listeners = HOME_NIX[hypridle_start:hypridle_end]


def hypridle_listener_timeout(command: str) -> tuple[int, int] | None:
    """Return the listener position and timeout for one exact action."""
    matches: list[tuple[int, int]] = []
    for listener in re.finditer(r"(?ms)^\s*\{\s*(.*?)^\s*\}", hypridle_listeners):
        body = listener.group(1)
        if command not in body:
            continue
        timeout = re.search(r"(?m)^\s*timeout\s*=\s*(\d+)\s*;", body)
        if timeout is not None:
            matches.append((listener.start(), int(timeout.group(1))))
    return matches[0] if len(matches) == 1 else None


brightness_listener = hypridle_listener_timeout(
    "${pkgs.brightnessctl}/bin/brightnessctl -s set 70%"
)
lock_listener = hypridle_listener_timeout(
    'on-timeout = "${pkgs.hyprlock}/bin/hyprlock";'
)
dpms_listener = hypridle_listener_timeout(
    'on-timeout = "${pkgs.hyprland}/bin/hyprctl dispatch dpms off";'
)
suspend_listener = hypridle_listener_timeout(
    'on-timeout = "${pkgs.systemd}/bin/systemctl suspend";'
)
require(
    brightness_listener is not None and lock_listener is not None
    and dpms_listener is not None and suspend_listener is not None
    and brightness_listener[0] < lock_listener[0] < dpms_listener[0] < suspend_listener[0]
    and brightness_listener[1] < lock_listener[1] < dpms_listener[1] < suspend_listener[1],
    "Hypridle must dim, lock, power off, and suspend in strictly increasing timeout order",
)
require(
    "gpu_device = 1;" in CONFIG and "gpu_device = 1" in CONTRIBUTING
    and "/sys/class/drm/card[0-9]*" in CONTRIBUTING and "cardN" in CONTRIBUTING,
    "GameMode's target-host DRM card index must stay documented and be verified on the target host before changing it",
)
require(
    'name = "scratchterm-float"' in HOME_NIX
    and 'match = { class = "^(pypr-term)$" }' in HOME_NIX
    and 'command = "kitty --class pypr-term"' in HOME_NIX
    and 'class = "pypr-term"' in HOME_NIX,
    "Pypr terminal floating rule must match the configured scratchpad window class",
)
require(
    'XCURSOR_THEME = "Plus-Cursor";' in CONFIG
    and 'XCURSOR_THEME = "Plus-Cursor";' in HOME_NIX
    and 'hl.exec_cmd("hyprctl setcursor Plus-Cursor 20")' in HOME_NIX,
    "system, Home Manager, and Hyprland startup cursor themes must agree",
)
plus_cursor_start = HOME_NIX.find('  plusCursorTheme = pkgs.stdenvNoCC.mkDerivation {')
plus_cursor_end = HOME_NIX.find("\n\n  pywal16Fixed", plus_cursor_start)
plus_cursor_definition = (
    HOME_NIX[plus_cursor_start:plus_cursor_end]
    if plus_cursor_start >= 0 and plus_cursor_end > plus_cursor_start
    else ""
)
require(
    'pkgs.librsvg' in plus_cursor_definition
    and 'pkgs.xcursorgen' in plus_cursor_definition
    and '<path fill="#FFFFFF"' in plus_cursor_definition
    and 'stroke=' not in plus_cursor_definition
    and 'rsvg-convert -w "$size" -h "$size" "$work/plus.svg"' in plus_cursor_definition
    and 'xcursorgen "$work/plus.conf" "$theme/cursors/plus"' in plus_cursor_definition
    and 'ln -sfn plus "$theme/cursors/$alias"' in plus_cursor_definition
    and "Name=Plus-Cursor" in plus_cursor_definition
    and 'name = "Plus-Cursor";' in HOME_NIX
    and 'package = plusCursorTheme;' in HOME_NIX
    and "gtk.enable = true;" in HOME_NIX
    and "x11.enable = true;" in HOME_NIX
    and "pkgs.clickgen" not in plus_cursor_definition,
    "every cursor state must use the same transparent, single-color white plus XCursor without Clickgen",
)
gamemode_renice_match = re.search(r"(?m)^\s*renice\s*=\s*(-?\d+);", CONFIG)
gamemode_comment_start = CONFIG.find("# Three components can change CPU scheduling/priority")
gamemode_comment_end = CONFIG.find("networking.hostName", gamemode_comment_start)
gamemode_comment_raw = (
    CONFIG[gamemode_comment_start:gamemode_comment_end]
    if gamemode_comment_start >= 0 and gamemode_comment_end > gamemode_comment_start
    else ""
)
# Join wrapped comment lines before checking the semantic description; source formatting
# should not make the regression depend on where a comment happens to wrap.
gamemode_comment = " ".join(
    re.sub(r"^\s*#\s?", "", line).strip()
    for line in gamemode_comment_raw.splitlines()
)
if gamemode_renice_match:
    gamemode_renice = int(gamemode_renice_match.group(1))
    applied_nice = -gamemode_renice
    nice_direction = (
        "lowering CPU scheduling priority" if applied_nice > 0
        else "raising CPU scheduling priority" if applied_nice < 0
        else "leaving CPU scheduling priority unchanged"
    )
    expected_nice = f"nice value ({applied_nice:+d})"
else:
    nice_direction = expected_nice = ""
require(
    gamemode_renice_match is not None
    and expected_nice in gamemode_comment
    and nice_direction in gamemode_comment,
    "GameMode comment must match the configured renice value and its CPU-priority direction",
)

package_start = CONFIG.find("environment.systemPackages = with pkgs; [")
package_end = CONFIG.find("\n  ];", package_start)
require(package_start >= 0 and package_end > package_start, "system package list must remain discoverable for the Steam ownership check")
if package_start >= 0 and package_end > package_start:
    require("\n    steam\n" not in CONFIG[package_start:package_end], "Steam must not be redundantly listed in environment.systemPackages")
    require("\n    bibata-cursors\n" not in CONFIG[package_start:package_end], "the original Bibata theme must not be separately exposed as a system cursor choice")
require("programs.steam.enable = true;" in CONFIG, "Steam must remain enabled through programs.steam.enable")

# 2026-11-24 host gaming and maintenance feature wave: pin the new settings so
# later edits cannot silently regress them.
require(
    '"ntsync"' in CONFIG and 'KERNEL=="ntsync"' in CONFIG,
    "NTSync kernel-module loading and its udev permission rule must remain enabled together",
)
require(
    'MESA_SHADER_CACHE_MAX_SIZE = "12G";' in CONFIG,
    "the Mesa shader-cache ceiling must stay pinned at 12G",
)
require(
    "boot.loader.systemd-boot.configurationLimit = 20;" in CONFIG,
    "the systemd-boot entry limit must stay bounded at 20",
)
require(
    "services.smartd.enable = true;" in CONFIG
    and "notifications.mail.enable = false;" in CONFIG,
    "S.M.A.R.T. monitoring must stay enabled with journal-only notifications",
)
require("services.fwupd.enable = true;" in CONFIG, "fwupd must stay enabled for LVFS firmware updates")
require(
    "programs.steam.extraCompatPackages = [ pkgs.proton-ge-bin ];" in CONFIG,
    "GE Proton must stay pinned declaratively through programs.steam.extraCompatPackages",
)
require(
    "### Host gaming and maintenance feature wave — 2026-11-24" in CHANGELOG,
    "the 2026-11-24 feature wave must stay recorded in the Unreleased changelog",
)
require(
    "workflow_dispatch:" in FULL_SYSTEM_WORKFLOW and "cron: '0 5 * * 2'" in FULL_SYSTEM_WORKFLOW,
    "the full-system build workflow must keep manual dispatch and the weekly Tuesday 05:00 UTC schedule",
)
require(
    ".github/workflows/full-system-build.yml" in RELEASING,
    "the full-system build workflow must be documented in the release allowlist",
)

# 2026-11-24 second feature wave: gamescope session, GameMode/PPD wrapper,
# BBR3, I/O scheduler rules, wlsunset, VM backup, and the gaming guide.
# Keep the unused LTS recovery specialisation out of the default system build.
require(
    "specialisation.lts-kernel.configuration" not in CONFIG
    and "linuxPackages-cachyos-lts" not in CONFIG,
    "the unnecessary CachyOS LTS recovery kernel specialisation must stay removed",
)
require(
    "bbr3 = true;" in FLAKE
    and '"tcp_bbr"' not in CONFIG
    and '"net.ipv4.tcp_congestion_control" = "bbr";' in CONFIG
    and '"net.core.default_qdisc" = "fq";' in CONFIG,
    "BBRv3 must be built in by the pinned CachyOS derivation and selected with fq",
)
require(
    "kernelKcfi = lib.mkOption" in HOST_SETTINGS
    and "default = false;" in HOST_SETTINGS
    and "inherit kcfi;" in FLAKE,
    "KCFI must be opt-in while AutoFDO remains disabled",
)
require(
    'ATTR{queue/rotational}=="1", ATTR{queue/scheduler}="bfq"' in CONFIG
    and 'ATTR{queue/rotational}=="0", ATTR{queue/scheduler}="${config.kumutuk.host.nvmeScheduler}"' in CONFIG
    and 'default = "none";' in HOST_SETTINGS
    and '"adios"' in HOST_SETTINGS,
    "NVMe must default to none while exposing the compiled ADIOS option",
)
require(
    "programs.steam.gamescopeSession" in CONFIG and '"--immediate-flips"' in CONFIG,
    "the Gamescope Steam session must remain an additional greetd session entry",
)
require(
    "host-profile game-start" in CONFIG
    and "host-profile game-end" in CONFIG
    and "scxctl restore" in HOST_PROFILE
    and "scxctl switch --mode gaming" in HOST_PROFILE
    and "scxctl switch --mode lowlatency" in HOST_PROFILE
    and "scxctl switch --mode server" in HOST_PROFILE
    and "both the PPD profile and sched_ext policy" in CONFIG
    and "game-start" in HOST_PROFILE_TEST
    and "game-end" in HOST_PROFILE_TEST,
    "GameMode must delegate to the tested shared PPD/scx-loader profile manager",
)
require(
    '"priority.session" = 2200;' in CONFIG
    and '"priority.session" = 1000;' in CONFIG
    and "52-headphone-default-priority" in CONFIG
    and "wpctl clear-default" in GAMING_DOC,
    "WirePlumber must prefer analog headphones while preserving the monitor no-suspend rule",
)
require("nix-output-monitor" in CONFIG, "nix-output-monitor must remain in the system profile")
require(
    "services.wlsunset" in HOME_NIX
    and "enable = false;" in HOME_NIX
    and "temperature.night = 4000;" in HOME_NIX
    and "Night-colour shifting is intentionally disabled" in HOME_NIX,
    "the wlsunset declaration must remain disabled while retaining its documented opt-in values",
)
require(
    "### LTS recovery kernel, gamescope session, and VM backup wave — 2026-11-24" in CHANGELOG,
    "the 2026-11-24 second feature wave must stay recorded in the Unreleased changelog",
)
require(
    "# Gaming guide" in GAMING_DOC
    and "PROTON_NO_NTSYNC=1 %command%" in GAMING_DOC
    and "programs.steam.extraCompatPackages = [ pkgs.proton-ge-bin ]" in GAMING_DOC,
    "the gaming guide must keep the NTSync per-game opt-out and the declarative GE Proton reference",
)
require(
    "scripts/backup-vm.sh" in GAMING_DOC
    and "qemu-img check" in (ROOT / "scripts/backup-vm.sh").read_text(encoding="utf-8")
    and "sha256sum -c" in (ROOT / "scripts/backup-vm.sh").read_text(encoding="utf-8")
    and "BACKUP_RETENTION_COUNT" in (ROOT / "scripts/backup-vm.sh").read_text(encoding="utf-8")
    and "findmnt" in AUTOMATED_VM_BACKUP
    and "BACKUP_TARGET_UUID" in AUTOMATED_VM_BACKUP
    and "test-automated-vm-backup.sh" in CHECK_WORKFLOW
    and 'OnCalendar = "Sun 04:00";' in CONFIG,
    "VM backup must verify offline qcow2 data and external disk identity before rotating copies",
)
require(
    "benchmark-capture.sh" in GAMING_DOC
    and "benchmark-report.py" in GAMING_DOC
    and "frametime_p99_ms" in BENCHMARK_REPORT
    and "one_percent_low_fps" in BENCHMARK_REPORT
    and "python3 scripts/test-benchmark-report.py" in CHECK_WORKFLOW,
    "benchmark capture and MangoHud FPS/1% low/frametime report must remain tested",
)

# 2026-11-24 third feature wave: VFIO health script, sched_ext policy option,
# clipboard menu, and pre-commit hooks. Pin the wiring so later edits cannot
# silently regress it.
require(
    "scripts/vfio-health.sh" in GAMING_DOC,
    "the gaming guide must reference the VFIO health script",
)
require(
    "sched_ext policy scx-loader starts by default" in HOST_SETTINGS
    and '"scx_lavd"' in HOST_SETTINGS
    and '"scx_cake"' in HOST_SETTINGS
    and '"scx_p2pq"' in HOST_SETTINGS,
    "the host-settings scheduler enum must keep the rustscheds policy names",
)
require(
    "VFIO_HEALTH_SYS_ROOT" in VFIO_HEALTH
    and "restoring the GPU to the host" in VFIO_HEALTH
    and 'virsh domstate "$VM_NAME"' in VFIO_HEALTH
    and 'elif [ "$vm_state" != "shut off" ]; then' in VFIO_HEALTH
    and "qemu-img check skipped because VM" in VFIO_HEALTH
    and "run_health running" in VFIO_HEALTH_TEST
    and "run_health query-error" in VFIO_HEALTH_TEST
    and "qemu-img must never inspect a disk while its VM is running" in VFIO_HEALTH_TEST,
    "the VFIO health script must inspect qcow2 files only after virsh confirms the VM is shut off, with running/unknown-state regressions",
)
require(
    # 2026-11-25 Serpantinum integration: the clipboard overlay replaced the
    # Rofi cliphist picker; the same cliphist history is fed by the dual
    # text/image wl-paste watchers the shell itself deploys.
    'mainMod .. " + B"' in HOME_NIX
    and "serpantinum msg toggle clipboard" in HOME_NIX
    and "wl-paste --type text --watch cliphist store" in HOME_NIX
    and "wl-paste --type image --watch cliphist store" in HOME_NIX
    and "cliphist list | rofi" not in HOME_NIX,
    "the Serpantinum clipboard overlay must stay bound (mainMod + B) with the dual cliphist watchers",
)
require(
    "pre-commit run --all-files" in PRE_COMMIT_CONFIG
    and "nixfmt" in PRE_COMMIT_CONFIG
    and "shellcheck" in PRE_COMMIT_CONFIG
    and "statix" in PRE_COMMIT_CONFIG
    and 'for file; do bash -n "$file" || exit; done' in PRE_COMMIT_CONFIG,
    "the pre-commit config must keep the dev-shell hook set",
)
require(
    "### VFIO health, scheduler option, and pre-commit wave — 2026-11-24" in CHANGELOG,
    "the 2026-11-24 third feature wave must stay recorded in the Unreleased changelog",
)

# 2026-11-24 fourth feature wave: Windows 11 template, read-only virtiofs share,
# audit-safe USBGuard, and the Cachix activation path. Pin the wiring so later
# edits cannot silently regress it.
WIN11_XML_TEXT = (ROOT / "vm-xml/win11.xml").read_text(encoding="utf-8")
win11_root = ET.parse(ROOT / "vm-xml/win11.xml").getroot()
require(
    (ROOT / "vm-xml/win11.xml").is_file()
    and win11_root.findtext("name") == "win11"
    and "baf3246e-2397-416f-836c-6c34dd219060" in WIN11_XML_TEXT
    and "microsoft.com/win/11" in WIN11_XML_TEXT
    and "edk2-x86_64-secure-code.fd" in WIN11_XML_TEXT
    and "win11_VARS.fd" in WIN11_XML_TEXT
    and "<smm state='on'/>" in WIN11_XML_TEXT
    and "name='secure-boot'" in WIN11_XML_TEXT
    and "Win11_24H2_English_x64.iso" in WIN11_XML_TEXT
    and "win11.qcow2" in WIN11_XML_TEXT
    and "win10.xml" not in WIN11_XML_TEXT.replace("win11", ""),
    "the Windows 11 template must keep its distinct identity, Secure Boot firmware, SMM, and its own disk/ISO paths",
)
win10_xml_root = ET.fromstring(VM_XML_TEXT)
win10_share_policy = {
    filesystem.find("target").get("dir"): (
        filesystem.find("source").get("dir"),
        filesystem.find("readonly") is not None,
    )
    for filesystem in win10_xml_root.findall("./devices/filesystem[@type='mount']")
}
win11_share_policy = {
    filesystem.find("target").get("dir"): (
        filesystem.find("source").get("dir"),
        filesystem.find("readonly") is not None,
    )
    for filesystem in win11_root.findall("./devices/filesystem[@type='mount']")
}
expected_win10_share_policy = {
    "host-share": ("/mnt/media/win-share", False),
    "home-localhost": ("/home/localhost", False),
    "etc-root": ("/etc", True),
    "etc-nixos": ("/etc/nixos", False),
    "nix-store": ("/nix/store", True),
}
require(
    win10_share_policy == expected_win10_share_policy
    and win11_share_policy == {"host-share": ("/mnt/media/win-share", True)}
    and "virtualisation.libvirtd.qemu.vhostUserPackages = [" in CONFIG
    and "pkgs.virtiofsd" in CONFIG
    and '"d /mnt/media/win-share 0755 root root -"' in CONFIG
    and "home-localhost" in README
    and "etc-nixos" in README
    and "nix-store" in README
    and "read-write" in README
    and "read-only" in README
    and "virtualisation.libvirtd.qemu.vhostUserPackages" in README
    and "/mnt/media/win-share" in GAMING_DOC,
    "Win10 five-share and Win11 read-only VirtIOFS contracts must match the host daemon configuration and docs",
)
require(
    "services.usbguard = {" in CONFIG
    and 'implicitPolicyTarget = if config.kumutuk.host.usbguardMode == "enforce" then "block" else "allow";' in CONFIG
    and 'presentDevicePolicy = "keep";' in CONFIG
    and 'default = "audit";' in HOST_SETTINGS
    and "audit-safe" in README,
    "USBGuard must stay in the audit-safe allow/keep mode with the README enforcement roadmap",
)
CACHE_WORKFLOW = (ROOT / ".github/workflows/cache.yml").read_text(encoding="utf-8")
MAIN_KERNEL_CACHE_WORKFLOW = (ROOT / ".github/workflows/cache-main-kernel.yml").read_text(encoding="utf-8")
CACHE_URL = "https://kumutuk-nixos-hyprland-vfio.cachix.org"
CACHE_KEY = (
    "kumutuk-nixos-hyprland-vfio.cachix.org-1:"
    "wgWsd619A9+2Mj+iEDABPbnIB1YqJnVJWt2D7Bv9JTQ="
)
cache_doc_requirements = [
    ("README maintainer-cache heading", "Maintainer binary cache (Cachix) activation" in README),
    ("README write-token reference", "CACHIX_AUTH_TOKEN" in README),
    ("README manual EAC cache workflow", "CachyOS EAC kernel binary cache (manual)" in README),
    ("publisher cachix-action", "cachix-action" in CACHE_WORKFLOW),
    ("publisher token secret", "secrets.CACHIX_AUTH_TOKEN" in CACHE_WORKFLOW),
    ("publisher official-artifact description", "official CachyOS EAC artifacts" in CACHE_WORKFLOW),
    ("publisher pinned EAC version", "EXPECTED_EAC_VERSION: 7.3.7-2" in CACHE_WORKFLOW),
    ("publisher pinned EAC kernel filename", "EXPECTED_KERNEL_FILENAME: linux-cachyos-eac-7.3.7-2-x86_64.pkg.tar.zst" in CACHE_WORKFLOW),
    ("publisher pinned EAC headers filename", "EXPECTED_HEADERS_FILENAME: linux-cachyos-eac-headers-7.3.7-2-x86_64.pkg.tar.zst" in CACHE_WORKFLOW),
    ("publisher pinned EAC kernel SHA-256", "EXPECTED_KERNEL_HASH: sha256-F0tSYYjsobYz0JxiVoXHLpS7inQElZCSAFJGyK2CUT8=" in CACHE_WORKFLOW),
    ("publisher pinned EAC headers SHA-256", "EXPECTED_HEADERS_HASH: sha256-KTaJTo9D6PPK6Am0BeDYnh1IfO2i34+rwHSuJUw6U4I=" in CACHE_WORKFLOW),
    ("publisher upstream CachyOS updater User-Agent", 'user_agent = "https://github.com/xddxdd/nix-cachyos-kernel updater"' in CACHE_WORKFLOW),
    ("publisher uses official CachyOS archive for pinned EAC kernel/header packages", 'repo_url = "https://archive.cachyos.org/archive/cachyos"' in CACHE_WORKFLOW),
    ("publisher rejects HTML and validates both Zstandard archives", 'response.headers.get_content_type()' in CACHE_WORKFLOW and '120 * 1024 * 1024' in CACHE_WORKFLOW and '16 * 1024 * 1024' in CACHE_WORKFLOW and '128 * 1024 * 1024' in CACHE_WORKFLOW and 'magic=b' in CACHE_WORKFLOW),
    ("publisher verifies both detached signatures before comparing hashes", 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_KERNEL_FILENAME.sig"' in CACHE_WORKFLOW and 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"' in CACHE_WORKFLOW and CACHE_WORKFLOW.index('gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"') < CACHE_WORKFLOW.index('actual_kernel_hash="$(cat "$RUNNER_TEMP/cachyos-eac-kernel.sha256")"')),
    ("publisher validates authenticated kernel hash", "Authentic CachyOS EAC kernel archive hash differs from the pinned Nix hash" in CACHE_WORKFLOW),
    ("publisher validates authenticated headers hash", "Authentic CachyOS EAC headers archive hash differs from the pinned Nix hash" in CACHE_WORKFLOW),
    ("publisher does not depend on mutable CachyOS package database", "cachyos.db" not in CACHE_WORKFLOW),
    (
        "read-only EAC verification workflow uses the same pinned header gate",
        "EXPECTED_EAC_VERSION: 7.3.7-2" in KERNEL_BUILD
        and "EXPECTED_KERNEL_HASH: sha256-F0tSYYjsobYz0JxiVoXHLpS7inQElZCSAFJGyK2CUT8=" in KERNEL_BUILD
        and "EXPECTED_HEADERS_HASH: sha256-KTaJTo9D6PPK6Am0BeDYnh1IfO2i34+rwHSuJUw6U4I=" in KERNEL_BUILD
        and 'user_agent = "https://github.com/xddxdd/nix-cachyos-kernel updater"' in KERNEL_BUILD
        and 'repo_url = "https://archive.cachyos.org/archive/cachyos"' in KERNEL_BUILD
        and 'response.headers.get_content_type()' in KERNEL_BUILD
        and '16 * 1024 * 1024' in KERNEL_BUILD
        and '128 * 1024 * 1024' in KERNEL_BUILD
        and "Authentic CachyOS EAC kernel archive hash differs from the pinned Nix hash" in KERNEL_BUILD
        and "Authentic CachyOS EAC headers archive hash differs from the pinned Nix hash" in KERNEL_BUILD
        and 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_KERNEL_FILENAME.sig"' in KERNEL_BUILD
        and 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"' in KERNEL_BUILD
        and "gpg --batch --verify" in KERNEL_BUILD
        and KERNEL_BUILD.index('gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"') < KERNEL_BUILD.index('actual_kernel_hash="$(cat "$RUNNER_TEMP/cachyos-eac-kernel.sha256")"')
        and "cachyos.db" not in KERNEL_BUILD,
    ),
    ("publisher EAC kernel outputs selector", ".#cachyos-eac-kernel^*" in CACHE_WORKFLOW),
    ("publisher signed bootloader output", ".#cachyos-eac-systemd-boot" in CACHE_WORKFLOW),
    ("publisher public CA output", ".#cachyos-eac-signing-key" in CACHE_WORKFLOW),
    ("publisher EAC specialisation version", 'specialisation."eac-cachyos-signed".configuration.boot.kernelPackages.kernel.version' in CACHE_WORKFLOW),
    ("publisher linux-cachyos-eac name", "linux-cachyos-eac" in CACHE_WORKFLOW),
    ("publisher systemd-boot EFI filename", "systemd-bootx64.efi" in CACHE_WORKFLOW),
    ("publisher upstream EFI signature verification", "sbverify --cert" in CACHE_WORKFLOW),
    ("publisher kernel outputs", "kernel_outputs" in CACHE_WORKFLOW),
    ("publisher kernel paths are whitespace-separated", "paste -sd ' ' -" in CACHE_WORKFLOW and "kernel_outputs=%s\\n" in CACHE_WORKFLOW and "kernel_outputs<<EOF" not in CACHE_WORKFLOW),
    (
        "publisher verifies every EAC path after Cachix post-push",
        "verify-cache:" in CACHE_WORKFLOW
        and "needs: push-kernel" in CACHE_WORKFLOW
        and "KERNEL_OUTPUTS: ${{ needs.push-kernel.outputs.kernel_outputs }}" in CACHE_WORKFLOW
        and "nix path-info --store" in CACHE_WORKFLOW,
    ),
    ("publisher pathsToPush", "pathsToPush" in CACHE_WORKFLOW),
    ("verification workflow read-only Cachix", "Cachix EAC cache (read-only)" in KERNEL_BUILD),
    ("README EAC_KERNEL command", "EAC_KERNEL" in README),
    ("README EAC_BOOT command", "EAC_BOOT" in README),
    ("README EAC_CA command", "EAC_CA" in README),
    ("README EAC specialisation", 'specialisation."eac-cachyos-signed"' in README),
    ("Cachix guide EAC package", "linux-cachyos-eac" in CACHE_GUIDE),
    ("Cachix guide daily kernel", "daily kernel" in CACHE_GUIDE),
    ("Cachix guide primary/default kernel", "primary/default kernel" in CACHE_GUIDE),
    ("Cachix guide EAC version", "7.3.7-2" in CACHE_GUIDE),
    ("Cachix guide EFI signature verification", "sbverify --cert" in CACHE_GUIDE),
    ("Cachix guide documents separate main-kernel publisher", "CachyOS main kernel binary cache (manual)" in CACHE_GUIDE and "cache-main-kernel.yml" in CACHE_GUIDE),
    ("Cachix guide documents the EAC-only publisher boundary", "build or publish the primary daily kernel" in CACHE_GUIDE),
    ("Cachix store-path signature explanation", "Cachix signatures authenticate Nix store paths only" in CACHE_GUIDE),
    ("README read-only Nix build command", "nix build --no-link --print-out-paths" in README),
    ("publisher Cachix URL", CACHE_URL in CACHE_WORKFLOW),
    ("publisher Cachix store signing key", CACHE_KEY in CACHE_WORKFLOW),
    ("main-kernel publisher workflow is manual", "workflow_dispatch:" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher uses the default kernel output", ".#cachyos-main-kernel" in MAIN_KERNEL_CACHE_WORKFLOW and ".#cachyos-main-kernel^*" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher falls back to local builds for cache misses", MAIN_KERNEL_CACHE_WORKFLOW.count("nix --accept-flake-config build --fallback") == 2),
    ("main-kernel publisher accepts configured Cachix substituters", MAIN_KERNEL_CACHE_WORKFLOW.count("--accept-flake-config") == 6),
    ("main-kernel alias directly tracks the NixOS-selected kernel", "self," in FLAKE and "cachyos-main-kernel = self.nixosConfigurations.nixos.config.boot.kernelPackages.kernel;" in FLAKE),
    ("main-kernel publisher proves it matches the evaluated default derivation", "cache_drv" in MAIN_KERNEL_CACHE_WORKFLOW and "selected_drv" in MAIN_KERNEL_CACHE_WORKFLOW and 'if [[ "$cache_drv" != "$selected_drv" ]]' in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher pins the expected profile identity", "linux-cachyos-rt-bore-lto-scx-test" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher checks all three kernel outputs", '"${#kernel_output_paths[@]}" -ne 3' in MAIN_KERNEL_CACHE_WORKFLOW and "paste -sd ' ' -" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher excludes EAC and firmware artifacts", "cachyos-eac" not in MAIN_KERNEL_CACHE_WORKFLOW and "systemd-boot" not in MAIN_KERNEL_CACHE_WORKFLOW and "sbverify" not in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher excludes full system build", "config.system.build.toplevel" not in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher uses the configured Cachix token", "secrets.CACHIX_AUTH_TOKEN" in MAIN_KERNEL_CACHE_WORKFLOW and "cachix-action" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher verifies paths after the Cachix post-push", "verify-cache:" in MAIN_KERNEL_CACHE_WORKFLOW and "needs: push-kernel" in MAIN_KERNEL_CACHE_WORKFLOW and "nix path-info --store" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("main-kernel publisher protects flake.lock", "git diff --quiet -- nixos/flake.lock" in MAIN_KERNEL_CACHE_WORKFLOW),
    ("publisher manual workflow label", "CachyOS EAC kernel binary cache (manual)" in CACHE_WORKFLOW),
    ("publisher excludes full system toplevel", "config.system.build.toplevel" not in CACHE_WORKFLOW),
    ("publisher excludes LSFG-VK", "lsfg-vk-v2" not in CACHE_WORKFLOW),
    ("publisher excludes MAKO", "mako-renderer" not in CACHE_WORKFLOW),
    ("changelog kernel-only publisher scope", "Cachix kernel-only push re-scope" in CHANGELOG),
    ("changelog cache activation", "Cachix kernel cache activated" in CHANGELOG),
    ("README Cachix URL", CACHE_URL in README),
    ("Flake Cachix URL", CACHE_URL in FLAKE),
    ("NixOS daemon Cachix URL", CACHE_URL in CONFIG),
    ("README daemon-owned trusted-public-keys", "trusted-public-keys" in README),
    ("Flake does not own Cachix signing trust", CACHE_KEY not in FLAKE),
    ("Flake does not set restricted extra-trusted-public-keys", "extra-trusted-public-keys" not in FLAKE),
    ("NixOS daemon owns Cachix signing key", CACHE_KEY in CONFIG),
    ("verification workflow Cachix URL", CACHE_URL in KERNEL_BUILD),
    ("verification workflow Cachix signing key", CACHE_KEY in KERNEL_BUILD),
    ("full-system workflow Cachix URL", CACHE_URL in FULL_SYSTEM_WORKFLOW),
    ("full-system workflow Cachix signing key", CACHE_KEY in FULL_SYSTEM_WORKFLOW),
    ("verification workflow exact read-only cache label", "Cachix EAC cache (read-only)" in KERNEL_BUILD),
    ("full-system workflow read-only main-kernel cache consumption", "Consume the project's Cachix main-kernel cache (read-only)" in FULL_SYSTEM_WORKFLOW and "cache-main-kernel.yml" in FULL_SYSTEM_WORKFLOW),
    ("changelog read-only CI cache note", "CI read-only kernel cache consumption" in CHANGELOG),
]
cache_doc_failures = [name for name, passed in cache_doc_requirements if not passed]
if cache_doc_failures:
    print(
        "DEBUG: failed Cachix/EAC documentation conditions: "
        + "; ".join(cache_doc_failures),
        file=sys.stderr,
    )
require(
    not cache_doc_failures,
    "the README and Cachix guide must describe official prebuilt EAC binaries, verify upstream EFI signatures before publishing, exclude the daily kernel, and preserve daemon-owned Cachix trust plus read-only CI consumption",
)

kernel_summary = next(
    (line for line in README.splitlines() if line.startswith("| Kernel |")),
    "",
)
validation_cache_note = next(
    (
        line
        for line in README.splitlines()
        if "Main RT-Bore-LTO kernel, official CachyOS EAC binary selection, and active Flake lock" in line
    ),
    "",
)
require(
    "linux-cachyos-rt-bore-lto-scx-test" in kernel_summary
    and "NR_CPUS=128" in kernel_summary
    and "primary/default kernel" in kernel_summary
    and "eac-cachyos-signed" in kernel_summary
    and "Bpfland 1.1.5" in validation_cache_note
    and "retried" in validation_cache_note
    and "official upstream prebuilt" in validation_cache_note
    and "Secure Boot key enrollment" in validation_cache_note,
    "README kernel summary and current validation note must identify the boot-tested primary kernel and distinguish its host smoke test from the still-pending EAC build/cache",
)
require(
    "### Windows 11 template and Windows VirtIOFS shares" in README
    and "Windows 11 template" in INSTALLATION
    and "win11.qcow2" in INSTALLATION
    and "Windows 11 template" in GAMING_DOC
    and "baf3246e-2397-416f-836c-6c34dd219060" in UUID_DOC,
    "README, INSTALLATION, GAMING, and the UUID document must cover the Windows 11 template",
)
require(
    "### Windows 11 template, virtiofs share, and USBGuard wave — 2026-11-24" in CHANGELOG,
    "the 2026-11-24 fourth feature wave must stay recorded in the Unreleased changelog",
)

home_packages_match = re.search(
    r"(?ms)^  home\.packages = with pkgs; \[(.*?)^  \];",
    HOME_NIX,
)
require(
    home_packages_match is not None
    and re.search(r"(?m)^\s*eza\s*$", home_packages_match.group(1)) is None
    and re.search(r"(?m)^    eza = \{\s*\n      enable = true;", HOME_NIX) is not None,
    "eza must be owned by programs.eza.enable and must not be repeated in home.packages",
)
require(
    "fzf, git, and Kitty intentionally remain available in the system profile too" in HOME_NIX,
    "the system-profile fzf/git/Kitty entries must remain explicitly intentional",
)
require(
    "records for audits 1–4 are not retained" in CHANGELOG
    and "intentionally unnumbered" in CHANGELOG,
    "CHANGELOG must explain the retained audit-numbering gap and unnumbered 3 November cross-check",
)

require("docs/OPTISCALER.md" in README and "OptiScaler" in README, "README must link the optional OptiScaler Proton guide")
require("docs/OPTISCALER.md" in INSTALLATION, "installation guide must point to the optional per-game OptiScaler instructions")
require("OptiScaler v0.9.4" in OPTISCALER_DOC and "575cb4df866116093df75af607e37fd70e10f5163e0f23fd5c804142e80ef0ad" in OPTISCALER_DOC, "OptiScaler guide must pin the official stable release asset and SHA-256")
require('WINEDLLOVERRIDES="dxgi=n,b" %command%' in OPTISCALER_DOC, "OptiScaler guide must include the official Proton DXGI override")
require("RX 6700 XT" in OPTISCALER_DOC and "RDNA2" in OPTISCALER_DOC and "FSR 4.1.1" in OPTISCALER_DOC, "OptiScaler guide must explain the target GPU FSR 4.1.1 limitation")
require("anti-cheat" in OPTISCALER_DOC.lower() and "do not use" in OPTISCALER_DOC.lower(), "OptiScaler guide must retain the upstream anti-cheat warning")
require("LSFG-VK" in OPTISCALER_DOC and "simultaneously" in OPTISCALER_DOC.lower(), "OptiScaler guide must warn against stacking frame-generation paths")
require("OptiScaler" not in CONFIG and "OptiScaler" not in HOME_NIX, "OptiScaler must remain an optional game-local tool, not a global NixOS/Home Manager injection")
require("docs/OPTISCALER-MANAGER.md" in README and "OptiScaler Manager" in README, "README must link the optional OptiScaler manager guide")
require("docs/OPTISCALER-MANAGER.md" in INSTALLATION and "scripts/optiscaler_manager.py" in OPTISCALER_MANAGER_DOC, "installation and manager guides must point to the optional helper")
require("scripts/optiscaler_manager.py" in OPTISCALER_MANAGER_DOC and "scripts/test-optiscaler-manager.py" in OPTISCALER_MANAGER_DOC, "manager guide must document the helper and its offline test")
require("releases/latest" in OPTISCALER_MANAGER_SCRIPT and "prerelease" in OPTISCALER_MANAGER_SCRIPT.lower() and "draft" in OPTISCALER_MANAGER_SCRIPT.lower(), "OptiScaler manager must query only the official stable-release endpoint")
require("PINNED_SHA256" in OPTISCALER_MANAGER_SCRIPT and "575cb4df866116093df75af607e37fd70e10f5163e0f23fd5c804142e80ef0ad" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must retain the pinned v0.9.4 SHA-256")
require("validate_archive_member" in OPTISCALER_MANAGER_SCRIPT and "MAX_EXTRACTED_BYTES" in OPTISCALER_MANAGER_SCRIPT and "total_size" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must validate archive paths and preflight the extracted-size limit")
require("require_regular_backup" in OPTISCALER_MANAGER_SCRIPT and "safe_backup_path" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must validate backup files and reject unsafe backup paths before mutation")
require("def game_operation_lock" in OPTISCALER_MANAGER_SCRIPT and "fcntl.flock" in OPTISCALER_MANAGER_SCRIPT and "LOCK_EX | fcntl.LOCK_NB" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler must use a fail-fast per-game file lock")
for command_name in ("command_install", "command_status", "command_rollback", "command_remove"):
    command_match = re.search(rf"(?ms)^def {command_name}\(.*?(?=^def |\Z)", OPTISCALER_MANAGER_SCRIPT)
    require(command_match is not None and "with game_operation_lock(game_dir):" in command_match.group(0),
            f"OptiScaler {command_name} must hold the per-game operation lock")
require("Could not preserve original game-file backup" in OPTISCALER_MANAGER_SCRIPT and
        OPTISCALER_MANAGER_SCRIPT.index("Could not preserve original game-file backup") <
        OPTISCALER_MANAGER_SCRIPT.index('old_rollback = backup_dir / ".rollback-previous"'),
        "OptiScaler must finish original-file backups before rotating the previous rollback")
require("automatic restoration was " in OPTISCALER_MANAGER_SCRIPT and "incomplete" in OPTISCALER_MANAGER_SCRIPT and "remove-transaction-" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must retain recovery data and roll back partial install/removal failures")
require("--confirm-offline-singleplayer" in OPTISCALER_MANAGER_SCRIPT and "Type INSTALL" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must require explicit offline-game and interactive install confirmation")
require("--replace-existing" in OPTISCALER_MANAGER_SCRIPT and "rollback_available" in OPTISCALER_MANAGER_SCRIPT and "remove_installation" in OPTISCALER_MANAGER_SCRIPT, "OptiScaler manager must require explicit conflict replacement and provide rollback/removal")
require("scripts/test-optiscaler-manager.py" in CONTRIBUTING and "scripts/test-optiscaler-manager.py" in CHECK_WORKFLOW, "OptiScaler manager regression tests must be documented and run in normal CI")
require("python3 scripts/test-optiscaler-manager.py" in README, "README full validation sequence must run the OptiScaler manager regression suite")
require("independent, nonofficial third-party helper" in OPTISCALER_DOC and "not developed by or affiliated with OptiScaler upstream" in OPTISCALER_DOC, "OptiScaler guide must identify the repository manager as independent and nonofficial")
require("symbolic links, hard links, reparse points" in OPTISCALER_MANAGER_DOC and "Unix special files" in OPTISCALER_MANAGER_DOC and "state JSON root" in OPTISCALER_MANAGER_DOC, "manager guide must document pre-extraction member types and state validation")
require("def parse_archive_listing" in OPTISCALER_MANAGER_SCRIPT and '"Symbolic Link"' in OPTISCALER_MANAGER_SCRIPT and '"Hard Link"' in OPTISCALER_MANAGER_SCRIPT and '"Reparse Point"' in OPTISCALER_MANAGER_SCRIPT and "def validate_state_document" in OPTISCALER_MANAGER_SCRIPT, "manager must preflight archive links and validate state")
require(
    "tempfile.NamedTemporaryFile" in OPTISCALER_MANAGER_SCRIPT
    and "dir=destination_dir" in OPTISCALER_MANAGER_SCRIPT
    and "os.replace(partial, destination)" in OPTISCALER_MANAGER_SCRIPT
    and "test_concurrent_release_downloads_use_distinct_temporary_files" in OPTISCALER_MANAGER_TEST,
    "OptiScaler downloads must use per-transfer cache temp files and a concurrent regression test",
)
require(all(name in OPTISCALER_MANAGER_TEST for name in ("test_archive_links_and_special_files_are_rejected_before_extraction", "test_load_state_rejects_non_object_json_roots", "test_load_state_validates_nested_schema_paths_hashes_and_flags")), "manager tests must cover archive entry types and malformed state JSON")
require("def pci_class_code" in VM_XML_SYNC and "lspci" in VM_XML_SYNC and '"0300", "0302", "0380"' in VM_XML_SYNC and '"0401", "0403"' in VM_XML_SYNC and "same PCI domain:bus:slot" in VM_XML_SYNC, "manual VM XML sync must verify PCI classes and same-slot pairing")
require('cat > "$MOCK_BIN/lspci"' in MANUAL_VM_BOOTSTRAP_TEST and "class=0300" in MANUAL_VM_BOOTSTRAP_TEST and "class=0403" in MANUAL_VM_BOOTSTRAP_TEST, "manual VM bootstrap regression must mock lspci after the sync helper gained PCI-class checks")
require("different physical slots" in VM_XML_SYNC_TEST and "gpu_class=gpu_class" in VM_XML_SYNC_TEST and "audio_class=audio_class" in VM_XML_SYNC_TEST, "VM XML sync tests must reject wrong PCI classes and different slots")
require("scripts/sync-vm-xml.py" in RELEASING and "scripts/test-vm-xml-sync.py" in RELEASING and "scripts/sync-vm-xml.py" in RELEASE_WORKFLOW and "scripts/test-vm-xml-sync.py" in RELEASE_WORKFLOW, "release policy must document the out-of-flake VM XML sync helper and test allowlist")
manual_attestation_input = RELEASE_WORKFLOW.partition("      target_host_validated:")[2].partition("\npermissions:")[0]
release_guard = RELEASE_WORKFLOW.partition("- name: Require successful CI and a current-enough full-system build")[2].partition("- name: Find previous version tag")[0]
require(
    "target_host_validated:" in RELEASE_WORKFLOW
    and "type: boolean" in manual_attestation_input
    and "default: false" in manual_attestation_input
    and "TARGET_HOST_VALIDATED: ${{ inputs.target_host_validated }}" in RELEASE_WORKFLOW
    and "GITHUB_REF" in release_guard
    and '"refs/heads/main"' in release_guard
    and 'TARGET_HOST_VALIDATED" == "true"' in release_guard
    and "manual target-host validation attestation" in release_guard
    and "including install.sh when changed" in manual_attestation_input
    and "including an `install.sh` change" in RELEASING
    and "non-allowlisted post-build changed-path" in RELEASING
    and release_guard.index("--workflow check.yml") < release_guard.index('if [[ -z "$build_sha" ]]')
    and release_guard.index('if [[ -z "$build_sha" ]]') < release_guard.index("manual_host_attestation=0")
    and "target_host_validated" in RELEASING
    and "Tag-triggered releases cannot" in RELEASING,
    "manual target-host attestation must be explicit, main-only, and must not bypass exact CI or the successful ancestor build baseline",
)
vm_xml_input = RELEASE_WORKFLOW.partition("      vm_xml_validated:")[2].partition("\n\npermissions:")[0]
vm_xml_guard = RELEASE_WORKFLOW.partition("- name: Require separate VM XML validation when the template changed")[2].partition("- name: Generate release notes with git-cliff")[0]
require(
    "vm_xml_validated:" in RELEASE_WORKFLOW
    and "default: false" in vm_xml_input
    and "VM_XML_VALIDATED: ${{ inputs.vm_xml_validated }}" in vm_xml_guard
    and "PREVIOUS_TAG: ${{ steps.previous.outputs.tag }}" in vm_xml_guard
    and 'git diff --quiet "$PREVIOUS_TAG" "$GITHUB_SHA" -- vm-xml' in vm_xml_guard
    and 'GITHUB_EVENT_NAME" != "workflow_dispatch"' in vm_xml_guard
    and 'GITHUB_REF" != "refs/heads/main"' in vm_xml_guard
    and 'VM_XML_VALIDATED" != "true"' in vm_xml_guard
    and "Tag-triggered releases cannot use this exception" in RELEASING
    and "vm_xml_validated=true" in RELEASING
    and "vm-xml/win10.xml" not in documented_release_paths
    and "vm-xml/win11.xml" not in documented_release_paths,
    "VM XML changes must require a separate manual-main attestation and remain outside the ancestor-build allowlist",
)
require(
    "B5 exact-CI finding is resolved" in CHANGELOG
    and "Normal CI #1609" in CHANGELOG
    and "Normal CI #1619" in CHANGELOG
    and "Normal CI #1643" in CHANGELOG
    and "Full-system Build #21" in CHANGELOG
    and "45 commits and 23 changed paths" in CHANGELOG,
    "current-source release/CI records and the corrected Build #20 scope must remain documented",
)
require(
    "docs/BTRFS-AND-KERNEL-MANAGEMENT.md" in README
    and "docs/BTRFS-AND-KERNEL-MANAGEMENT.md" in RELEASING
    and "docs/BTRFS-AND-KERNEL-MANAGEMENT.md" in RELEASE_WORKFLOW
    and "docs/BTRFS-AND-KERNEL-MANAGEMENT.md" in verification_metadata_paths
    and "docs/CACHIX-BINARY-CACHE.md" in README
    and "docs/CACHIX-BINARY-CACHE.md" in RELEASING
    and "docs/CACHIX-BINARY-CACHE.md" in RELEASE_WORKFLOW
    and "docs/CACHIX-BINARY-CACHE.md" in verification_metadata_paths
    and "docs/EAC-RT-BORE-LTO.md" in README
    and "docs/EAC-RT-BORE-LTO.md" in RELEASING
    and "docs/EAC-RT-BORE-LTO.md" in RELEASE_WORKFLOW
    and "docs/EAC-RT-BORE-LTO.md" in verification_metadata_paths,
    "Btrfs/kernel, Cachix, and EAC guides must be reflected in README and both matching documentation-only allowlists",
)
require(
    "nixosKernelManager = pkgs.callPackage ../../kernel-manager.nix { };" in HOME_NIX
    and 'xdg.desktopEntries."nixos-kernel-manager"' in HOME_NIX
    and 'icon = "nixos-kernel-manager";' in HOME_NIX,
    "Home Manager must install the native Qt Kernel Manager and expose its desktop entry",
)

require(
    'specialisation."eac-cachyos-signed".configuration' in FLAKE
    and 'cachyosEacPackages = cachyosPkgs.callPackage "${cachyos-kernel}/eac/default.nix" {' in FLAKE
    and 'cachyosEacVersion = "7.3.7-2";' in FLAKE
    and 'cachyosEacKernelHash = "sha256-F0tSYYjsobYz0JxiVoXHLpS7inQElZCSAFJGyK2CUT8=";' in FLAKE
    and 'cachyosEacHeadersHash = "sha256-KTaJTo9D6PPK6Am0BeDYnh1IfO2i34+rwHSuJUw6U4I=";' in FLAKE
    and 'cachyosEacLib =' in FLAKE
    and 'sourceVersions."linux-cachyos-eac"' in FLAKE
    and 'sourceVersions."linux-cachyos-eac-headers"' in FLAKE
    and 'cachyosEacKernelPackages = cachyosEacPackages.linuxPackages-cachyos-eac;' in FLAKE
    and 'boot.kernelPackages = lib.mkForce cachyosEacKernelPackages;' in FLAKE
    and 'boot.kernelPatches = lib.mkForce [ ];' in FLAKE
    and 'systemd-boot-cachyos-signed' in FLAKE
    and 'cachyos-eac-signing-key' in FLAKE
    and 'boot.loader.systemd-boot.extraInstallCommands' in FLAKE
    and 'EFI/systemd/systemd-bootx64.efi' in FLAKE
    and 'EFI/BOOT/BOOTX64.EFI' in FLAKE
    and 'system.activationScripts.cachyosEacSbctlCustomCA' in FLAKE
    and '/var/lib/sbctl/keys/custom/db/cachyos-eac-ca.der' in FLAKE
    and 'install" -D -m 0644' in FLAKE
    and 'ln" -sfn' not in FLAKE
    and 'sbctl" sign "$kernel_image"' in FLAKE
    and 'sbverify" --cert "$db_cert" "$kernel_image"' in FLAKE
    and 'sbverify" --cert "$eac_ca_pem" "$signed_loader"' in FLAKE
    and 'sbverify" --cert "$eac_ca_pem" "$kernel_image"' in FLAKE
    and 'if [[ "$kernel_image" == *-eac-* ]]' in FLAKE
    and 'nix_bin="${config.nix.package}/bin/nix"' in FLAKE
    and 'flake_source="${self.outPath}"' in FLAKE
    and '"$nix_bin" build --no-link --no-update-lock-file --print-out-paths' in FLAKE
    and '"$flake_source#nixosConfigurations.nixos.config.system.build.uki"' in FLAKE
    and 'eac_toplevel_store="$("$nix_bin" build --no-link --no-update-lock-file --print-out-paths' in FLAKE
    and 'configuration.system.build.toplevel' in FLAKE
    and 'eac_kernel_source="$eac_toplevel_store/kernel"' in FLAKE
    and 'eac_initrd_source="$eac_toplevel_store/initrd"' in FLAKE
    and 'eac_kernel_params="$("${pkgs.coreutils}/bin/cat" "$eac_toplevel_store/kernel-params")"' in FLAKE
    and '${config.system.build.uki}' not in FLAKE
    and 'eac_uki_store' not in FLAKE
    and 'eac_uki_source' not in FLAKE
    and 'daily_uki_source="$daily_uki_store/${config.system.boot.loader.ukiFile}"' in FLAKE
    and 'eac_kernel_name="nixos-cachyos-eac-${cachyosEacVersion}-vmlinuz"' in FLAKE
    and 'eac_initrd_name="nixos-cachyos-eac-${cachyosEacVersion}-initrd"' in FLAKE
    and 'eac_entry_target="$esp/loader/entries/nixos-cachyos-eac.conf"' in FLAKE
    and 'cleanup_eac_bootstrap()' in FLAKE
    and 'if [[ ! -s "$eac_entry_tmp" ]]' in FLAKE
    and 'EAC Type #1 entry failed validation' in FLAKE
    and 'grep" -Fq intel_iommu=on "$eac_entry_tmp"' in FLAKE
    and 'sbverify" --cert "$eac_ca_pem" "$eac_kernel_source"' in FLAKE
    and 'sbverify" --cert "$eac_ca_pem" "$eac_kernel_target"' in FLAKE
    and 'sbctl" sign --save "$daily_uki_target"' in FLAKE
    and 'sbctl" sign --save "$eac_kernel_target"' not in FLAKE
    and 'sbctl" remove-file "$tracked_file"' in FLAKE
    and 'boot.initrd.secrets == { };' in FLAKE
    and 'bootctl" --esp-path="$esp" set-default "$daily_uki_name"' in FLAKE
    and "EAC kernel/initrd copies owned by this integration" in EAC_KERNEL_GUIDE
    and 'EFI/Linux/nixos-cachyos-scx-test-' in EAC_KERNEL_GUIDE
    and 'EFI/Linux/nixos-cachyos-eac-' in EAC_KERNEL_GUIDE
    and 'Measured UKI: yes' in EAC_KERNEL_GUIDE
    and 'Measured OS: yes' in EAC_KERNEL_GUIDE
    and 'daily SCX UKI was separately' in EAC_KERNEL_GUIDE
    and 'confirmed to boot correctly' in EAC_KERNEL_GUIDE
    and 'CachyOS EAC CA' in EAC_KERNEL_GUIDE
    and 'NixOS Type #1 generation' in EAC_KERNEL_GUIDE
    and 'recovery choices' in EAC_KERNEL_GUIDE
    and 'direct Type #1 systemd-boot entry' in README
    and 'Fortnite launched successfully on the reference host on 2026-12-05' in README
    and 'EAC selection is one-shot' in README
    and 'EFI/cachyos-eac/systemd-bootx64.efi' not in FLAKE
    and '"module.sig_enforce=1"' in FLAKE
    and '"lockdown=integrity"' in FLAKE
    and '"lsm=landlock,lockdown,yama,integrity,bpf"' in FLAKE
    and FLAKE.count('"intel_iommu=on"') == 2
    and '`intel_iommu=on`' in EAC_KERNEL_GUIDE
    and "both AMD and Intel hosts" in EAC_KERNEL_GUIDE
    and "Boot selection and daily-default behavior" in EAC_KERNEL_GUIDE
    and "sudo bootctl set-oneshot nixos-cachyos-eac.conf" in EAC_KERNEL_GUIDE
    and "The one-shot selection is consumed by the next boot" in EAC_KERNEL_GUIDE
    and "Fortnite launched successfully" in EAC_KERNEL_GUIDE
    and "generation-specific Type #1" in EAC_KERNEL_GUIDE
    and "entry created by the current post-install hook" in EAC_KERNEL_GUIDE
    and 'rtBoreLtoV3EacKernelFor' not in FLAKE
    and 'eacKernelStructuredExtraConfig' not in FLAKE
    and "docs/EAC-RT-BORE-LTO.md" in README
    and 'specialisation."eac-cachyos-signed"' in KERNEL_BUILD
    and 'specialisation."eac-cachyos-signed"' in CACHE_WORKFLOW
    and 'specialisation."eac-rt-bore-lto"' not in KERNEL_BUILD
    and 'specialisation."eac-rt-bore-lto"' not in CACHE_WORKFLOW
    and ".#cachyos-eac-kernel^*" in KERNEL_BUILD
    and ".#cachyos-eac-systemd-boot" in KERNEL_BUILD
    and "sbverify --cert" in KERNEL_BUILD
    and "sbverify --cert" in CACHE_WORKFLOW
    and "Verify the official CachyOS EAC kernel and headers package signatures" in CACHE_WORKFLOW
    and "Verify the official CachyOS EAC kernel and headers package signatures" in KERNEL_BUILD
    and "EXPECTED_EAC_VERSION: 7.3.7-2" in CACHE_WORKFLOW
    and "EXPECTED_EAC_VERSION: 7.3.7-2" in KERNEL_BUILD
    and "Authentic CachyOS EAC kernel archive hash differs from the pinned Nix hash" in CACHE_WORKFLOW
    and "Authentic CachyOS EAC headers archive hash differs from the pinned Nix hash" in CACHE_WORKFLOW
        and "Authentic CachyOS EAC kernel archive hash differs from the pinned Nix hash" in KERNEL_BUILD
    and "Authentic CachyOS EAC headers archive hash differs from the pinned Nix hash" in KERNEL_BUILD
        and 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_KERNEL_FILENAME.sig"' in KERNEL_BUILD
        and 'gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"' in KERNEL_BUILD
    and CACHE_WORKFLOW.index('gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"') < CACHE_WORKFLOW.index('actual_kernel_hash="$(cat "$RUNNER_TEMP/cachyos-eac-kernel.sha256")"')
        and KERNEL_BUILD.index('gpg --batch --verify "$RUNNER_TEMP/$EXPECTED_HEADERS_FILENAME.sig"') < KERNEL_BUILD.index('actual_kernel_hash="$(cat "$RUNNER_TEMP/cachyos-eac-kernel.sha256")"')
    and "cachyos.db" not in CACHE_WORKFLOW
    and "cachyos.db" not in KERNEL_BUILD
    and 'cachyosEacMirrorRepo = "https://cdn77.cachyos.org/repo/x86_64/cachyos/"' in FLAKE
    and 'cachyosEacArchiveRepo = "https://archive.cachyos.org/archive/cachyos/"' in FLAKE
    and 'url = "${cachyosEacArchiveRepo}linux-cachyos-eac-${cachyosEacVersion}-x86_64.pkg.tar.zst";' in FLAKE
    and 'url = "${cachyosEacArchiveRepo}linux-cachyos-eac-headers-${cachyosEacVersion}-x86_64.pkg.tar.zst";' in FLAKE
    and "if args ? urls then" in FLAKE
    and "urls = map mapCachyosEacUrl args.urls;" in FLAKE
    and "else if args ? url then" in FLAKE
    and "url = mapCachyosEacUrl args.url;" in FLAKE
    and 'CACHYOS_PACKAGE_SIGNING_FINGERPRINT: 882DCFE48E2051D48E2562ABF3B607488DB35A47' in CACHE_WORKFLOW
    and 'CACHYOS_PACKAGE_SIGNING_FINGERPRINT: 882DCFE48E2051D48E2562ABF3B607488DB35A47' in KERNEL_BUILD
    and "gpg --batch --verify" in CACHE_WORKFLOW
    and "gpg --batch --verify" in KERNEL_BUILD
    and "CachyOS EAC CA" in EAC_KERNEL_GUIDE
    and "7.3.7-2" in EAC_KERNEL_GUIDE
    and "Do not enable Secure Boot" in EAC_KERNEL_GUIDE
    and "sbctl enroll-keys --microsoft --custom" in EAC_KERNEL_GUIDE
    and "ASUS-specific rule" in EAC_KERNEL_GUIDE
    and "EFI/BOOT/BOOTX64.EFI" in EAC_KERNEL_GUIDE
    and "sign/re-sign either binary" in EAC_KERNEL_GUIDE
    and "does not compile a custom EAC kernel" in EAC_KERNEL_GUIDE
    and "does not enroll" in EAC_KERNEL_GUIDE
    and "linux-cachyos-rt-bore-lto-scx-test" in EAC_KERNEL_GUIDE
    and "build or publish the primary daily kernel" in CACHE_GUIDE
    and "Cachix signatures authenticate Nix store paths only" in CACHE_GUIDE,
    "the EAC profile must use the official pinned CachyOS signed kernel/bootloader/CA artifacts, install the signed loader at the standard paths, sign normal kernels with the local DB key, preserve the EAC signature, and keep firmware enrollment as an explicit host-side step",
)

require(
    "Optional Secure Boot and EAC direct-kernel boot" in INSTALLATION
    and "the host does not yet have its own sbctl DB key pair" in INSTALLATION
    and "skips the daily UKI and EAC" in INSTALLATION
    and "BACKUP_MOUNT" in INSTALLATION
    and "PK`, `KEK`, `db`, and `dbx`" in INSTALLATION
    and "sudo sbctl create-keys" in INSTALLATION
    and "sudo sbctl enroll-keys --microsoft --custom" in INSTALLATION
    and "--firmware-builtin" in INSTALLATION
    and "bootctl set-oneshot nixos-cachyos-eac.conf" in INSTALLATION
    and "nixos-cachyos-scx-test-*.efi" in INSTALLATION
    and "nixos-cachyos-eac-7.3.7-2-vmlinuz" in INSTALLATION
    and "Type #1 entry" in INSTALLATION
    and "boot.initrd.secrets" in INSTALLATION
    and "Measured OS: yes" in INSTALLATION
    and "The one-shot selection is consumed by that boot" in INSTALLATION
    and "both `iommu.passthrough=0` and `intel_iommu=on`" in INSTALLATION
    and "generation-specific `(eac-cachyos-signed)` Type #1 entry" in INSTALLATION
    and "Fortnite launched successfully" in INSTALLATION
    and "do not restore factory keys" in INSTALLATION.lower()
    and "Optional Secure Boot on a fresh install" in README
    and "first boot uses the normal NixOS generation entry" in README,
    "the clean-install guide must document the two-stage first boot, ESP/UEFI/local-key backups, ASUS-safe enrollment, daily UKI plus direct EAC kernel/initrd install, signature and one-shot boot tests, Secure Boot activation, and recovery",
)

require(
    'fallback_loader="$esp/EFI/systemd/systemd-boot-fallbackx64.efi"' in FLAKE
    and 'sbctl" sign "$fallback_loader"' in FLAKE
    and 'sbverify" --cert "$db_cert" "$fallback_loader"' in FLAKE
    and 'sbverify" --cert "$eac_ca_pem" "$fallback_loader"' in FLAKE
    and "systemd-boot-fallbackx64.efi" in EAC_KERNEL_GUIDE
    and "previous-loader recovery copy" in EAC_KERNEL_GUIDE
    and "EFI/BOOT/BOOTX64.EFI" in EAC_KERNEL_GUIDE,
    "the retained systemd-boot recovery copy must be preserved and locally signed without replacing the CachyOS loader or removable-media fallback",
)


# Audit remediation: keep release history, live lock provenance, and UI labels in sync.
serpantinum_node_name = root_inputs.get("serpantinum")
serpantinum_node = lock_nodes.get(serpantinum_node_name, {}) if isinstance(serpantinum_node_name, str) else {}
serpantinum_inputs = serpantinum_node.get("inputs", {})


def locked_input_revision(node_name: object) -> str | None:
    if not isinstance(node_name, str):
        return None
    return lock_nodes.get(node_name, {}).get("locked", {}).get("rev")


serpantinum_revisions = {
    "source": serpantinum_node.get("locked", {}).get("rev"),
    "nixpkgs": locked_input_revision(serpantinum_inputs.get("nixpkgs")),
    "ski": locked_input_revision(serpantinum_inputs.get("ski")),
    "wallpapers": locked_input_revision(serpantinum_inputs.get("serpantinum-wallpapers")),
}
require(
    'serpantinumBasePackage = serpantinum.packages.${system}.default;' in FLAKE
    and 'cargoHash = "sha256-Pm/Y38SiYvKLRLNJkzmhPFvm+zlK0uRZMvxG+nSIIOs=";' in FLAKE
    and 'serpantinumPackage = serpantinumBasePackage.override {' in FLAKE
    and 'inherit serpantinum serpantinumPackage;' in FLAKE
    and 'serpantinumPackage ? null' in HOME_NIX
    and 'package = lib.mkIf (serpantinumPackage != null) serpantinumPackage;' in HOME_NIX,
    "the pinned Serpantinum package must use the verified Gamma vendor hash through Home Manager",
)

require(
    all(isinstance(revision, str) and revision in SERPANTINUM_DOC for revision in serpantinum_revisions.values())
    and all(stale not in SERPANTINUM_DOC for stale in (
        "39664d3a6e974c60466c3d4b39320ea105cc8d0f",
        "e713fda5ec9fad59317d86214b1ee646a11896ea",
        "da86be971132601ab1ac3ea39600fc4c002dac2d",
    )),
    "Serpantinum guide must match its source, nested Nixpkgs, Ski, and wallpaper revisions in flake.lock",
)

require(
    "rtBoreLtoV3ScxTestKernelPackagesFor config.kumutuk.host.kernelKcfi" in KERNEL_MANAGER_GUI
    and "rtBoreLtoV3ScxTestKernelPackagesFor" in KERNEL_MANAGER_SCRIPT
    and "rtBoreLtoV3KernelPackagesFor" not in KERNEL_MANAGER_GUI
    and "rtBoreLtoV3KernelPackagesFor" not in KERNEL_MANAGER_SCRIPT,
    "Qt and terminal Kernel Manager profile detection must match the active Flake kernel expression",
)
require(
    "return kDefaultFlake;" in KERNEL_MANAGER_GUI
    and "NIXOS_CONFIG_FLAKE" not in KERNEL_MANAGER_GUI
    and 'allowed_flake="/etc/nixos/nixos"' in KERNEL_MANAGER_PACKAGE,
    "Kernel Manager GUI and privileged Polkit helper must inspect/update the same fixed deployed Flake",
)
require(
    'if [ "$GUEST" = "win11" ]; then' in VFIO_HOOK
    and "prepare|restore)" in VFIO_HOOK
    and "Refusing $ACTION for win11" in VFIO_HOOK
    and "Do not define or start this as a GPU-passthrough VM" in README
    and "do not define or start this template as a GPU-passthrough VM" in INSTALLATION,
    "the unbooted Win11 template must remain blocked from the Win10-only VFIO hook and be documented as experimental",
)

test_files = sorted(path for path in (ROOT / "scripts").glob("test-*") if path.is_file())
test_files_in_normal_ci = [
    path for path in test_files
    if path.relative_to(ROOT).as_posix() in CHECK_WORKFLOW
]
require(
    len(test_files) == 26
    and len(test_files_in_normal_ci) == len(test_files)
    and "**63 matching unique literal paths**" in MIGRATION_GUIDE
    and f"the {len(test_files)} `scripts/test-*` files run by normal" in MIGRATION_GUIDE,
    "Migration guide must report the 63-path release allowlist and the complete normal-CI regression-test count",
)

require(
    'specialisation."eac-cachyos-signed"' in BTRFS_KERNEL_GUIDE
    and "eac-rt-bore-lto" not in BTRFS_KERNEL_GUIDE,
    "Btrfs/kernel guide must name the current official signed EAC specialisation, not its removed predecessor",
)

kernel_workflow_name = next(
    (line.split(":", 1)[1].strip() for line in KERNEL_BUILD.splitlines() if line.startswith("name:")),
    "",
)
require(
    kernel_workflow_name == "CachyOS EAC kernel verification (manual)"
    and kernel_workflow_name in EAC_KERNEL_GUIDE
    and kernel_workflow_name in CACHE_GUIDE
    and "CachyOS Kernel Build (manual)" not in EAC_KERNEL_GUIDE
    and "CachyOS Kernel Build (manual)" not in CACHE_GUIDE,
    "EAC and Cachix guides must use the actual kernel-build.yml display name",
)

require(
    "serpantinum msg toggle settings" in HOME_NIX
    and "volume slider / settings overlay" in README
    and "volume slider / settings overlay" in SERPANTINUM_DOC
    and "keybind cheat sheet" not in README
    and "keybind cheat sheet" not in SERPANTINUM_DOC,
    "SUPER+T documentation must describe the settings overlay bound in Home Manager",
)

require(
    "### Current hypridle thresholds — 2026-12-04" in CHANGELOG
    and all(f"{seconds} seconds" in CHANGELOG for seconds in (600, 1200, 1205, 3600))
    and "300/305-second lock/DPMS values; it is historical" in CHANGELOG,
    "Changelog must distinguish current 600/1200/1205/3600-second hypridle values from the historical 300/305-second note",
)

require(
    "hyprlandMonitorMode" not in HOME_NIX
    and "hyprlandMonitorMode" not in HOST_SETTINGS
    and "monitorMode" in HOST_SETTINGS,
    "Host settings and Home Manager must use the current monitorMode option/local name consistently",
)

require(
    "Both profiles inherit the" not in EAC_KERNEL_GUIDE,
    "EAC UKI guide must not contain the truncated 'Both profiles inherit the' sentence",
)

historical_audit_phrase = "Historical audit comparison (superseded by subsequent main commits and releases)"
require(
    all(historical_audit_phrase in document for document in (INSTALLATION, CONTRIBUTING, DISCLAIMER, MIGRATION_GUIDE)),
    "Repeated six-commit/15-path installer comparison must be clearly labelled as a historical audit snapshot",
)

latest_release_line = next(
    (line for line in INSTALLATION.splitlines() if line.startswith("> **Latest published release:**")),
    "",
)
require(
    "/releases/latest" in latest_release_line
    and "v1." not in latest_release_line,
    "Installation guide must link to the live latest release instead of hard-coding a stale tag",
)

expected_release_records = {
    "v1.7.3": ("181404f16e11b8b742f7933bcd48bc4b01c18acd", "ce5af67b05905828580cd0320959b85683a7345344b5dc82daba985bdc3649c8"),
    "v1.7.2": ("8894a8480044c28e331a1816e8589a2e95b076e4", "1993ae57680b3b338737e3e17ad3bc2bf2f959a084c9b2fc0f73c657ceba75c0"),
    "v1.7.1": ("8a3efc1aa5a56cb3f6c5875e2f4546a496f544b6", "06a45d40238c65029553cb85a813848a6afe4656376585f1c5eb8beafa404b86"),
    "v1.7.0": ("e2dd90d025312c4467728e40cb55a750b8dcb6db", "b1bfa96dfbecada0b2f992d96fe8f436fa33405a1ab9d3764a05f9b4a3bb21e6"),
    "v1.6.9": ("201270316be6bd393a524f42945f010c94bfbcdb", "22db8e4e24882ca9f7383c7964860360cacb449e481e0bea74bb57e9a64a1d1c"),
    "v1.6.8": ("ba9481f7617fd97f62624b33bc68d8295fe89593", "4b989936e24a0af09abbd52303cc7b53a5156f030404d80058127f0dbe524e7a"),
    "v1.6.7": ("fe263dcf5cf5435c10ea0b0debfa15c8b1605a2e", "25ec9b80f89770af6a3f483004395b81a0311cfc43eba67b31ecb74488c82a5a"),
    "v1.6.6": ("9756540f7fc8f33915e4eb7df576ded7580514fb", "7d3af2e83e986ebe223ac1267455315ac42112f79124084302cfb7a80bc74e49"),
    "v1.6.5": ("4d8f2fad6a6a058a9afd2d67c465749e54b0424d", "ea49cc61f77ce4655aed9924096e3ea456d5d3fb6b5c5be06cd42c6ffa8f3ed1"),
    "v1.6.4": ("b0e33d963ce4996104e1414cdce60c57fdebeebf", "f3d634da6d8f53c1c8f74126764a7fe5bcc64292505140387e235bf168960719"),
}
# Runs #88 and #89 published and removed earlier v1.7.3 instances.
# Release run #90 re-published the currently active tag/release; validate its
# exact source commit and GitHub-reported source ZIP digest below.
release_index = CHANGELOG.find("## [v1.7.3] - 2026-12-04")
older_release_index = CHANGELOG.find("## [v1.6.3] - 2026-11-26")
require(
    release_index >= 0
    and older_release_index > release_index
    and all(f"## [{version}]" in CHANGELOG and source_sha in CHANGELOG and zip_sha in CHANGELOG
            for version, (source_sha, zip_sha) in expected_release_records.items()),
    "Changelog must include exact provenance for every published release from v1.6.4 through v1.7.3",
)

published_section = CHANGELOG[release_index:CHANGELOG.find("## [v1.7.2] - 2026-12-04")]
require(
    "Release run #90" in published_section
    and "469531435" in published_section
    and expected_release_records["v1.7.3"][0] in published_section
    and expected_release_records["v1.7.3"][1] in published_section
    and "517,282 bytes" in published_section,
    "The active v1.7.3 section must record Release #90 and its exact source/ZIP provenance",
)

require(
    "The latest published release is" not in RELEASING
    and "Release ID `469531435`" in RELEASING
    and expected_release_records["v1.7.3"][0] in RELEASING
    and expected_release_records["v1.7.3"][1] in RELEASING,
    "RELEASING must use the dynamic latest-release link and document the active v1.7.3 provenance",
)


# Guard against release records that reference tags the repository does not actually have.
# Skipped in archive-only runs (for example the extracted source-ZIP regression), which
# have no .git directory; CI runs from a full checkout with fetch-depth 0.
def _local_git_tags():
    try:
        result = subprocess.run(
            ["git", "-C", str(ROOT), "tag", "--list", "v[0-9]*"],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return set(result.stdout.split())

if (ROOT / ".git").exists():
    _tags = _local_git_tags()
    if _tags is not None:
        require(
            all(version in _tags for version in expected_release_records),
            "Every published-release changelog record must reference an existing local Git tag",
        )

require(
    CHANGELOG.startswith("# Changelog")
    and CHANGELOG.find("## [Unreleased]") < CHANGELOG.find("### Break the daily/EAC UKI derivation cycle")
    and CHANGELOG.find("### Fix EAC specialisation boot failure — 2026-12-03")
        < CHANGELOG.find("### Experimental EAC RT-Bore-LTO kernel profile — 2026-12-02"),
    "Changelog event notes must remain beneath [Unreleased] and retain descending chronology",
)

fix_event_start = CHANGELOG.find("### Fix EAC specialisation boot failure — 2026-12-03")
next_event_start = CHANGELOG.find("### Weekly flake lock refresh — 2026-12-03", fix_event_start)
require(
    fix_event_start >= 0
    and next_event_start > fix_event_start
    and "- Stop forcing module-signature enforcement" in CHANGELOG[fix_event_start:next_event_start],
    "The EAC specialisation boot-failure worklog entry must retain its complete bullet content after chronological relocation",
)

if __name__ == "__main__":
    test_error_exit_contract()
    exit_on_errors(errors)
