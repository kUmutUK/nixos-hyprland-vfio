# Official CachyOS EAC-signed kernel on NixOS

## Status

The EAC entry uses the official, prebuilt CachyOS EAC kernel package and its
matching signed systemd-boot binary from the repository's pinned
`cachyos-kernel` Flake input. It does **not** derive a local RT-Bore-LTO
kernel and does **not** replace the tested daily kernel.

This NixOS integration does not compile a custom EAC kernel: it selects the
pinned upstream prebuilt, already-signed EAC package. It does not enroll
firmware keys or enable Secure Boot automatically. It keeps the existing
systemd-boot UEFI NVRAM loader path (no second firmware boot entry) and adds a
dedicated systemd-boot Type #1 menu entry at
`loader/entries/nixos-cachyos-eac.conf`.

The 10 December 2026 `nixos/flake.lock` snapshot, after weekly PR #90, pins CachyOS source
`b1a0c978e67b5f91f017e675e1c3a95745c439a0`, with nested CachyOS Nixpkgs
`76e5f03029dfcfad3daca73b0818d87b838c54f1`. The root system/userland Nixpkgs is a separate lock input at
`f13cc2263db2091fb4650f8029eb334455cbde33`; resolve it through `root.inputs.nixpkgs`, not the CachyOS
node. The two package sets are distinct lock nodes with different revisions.
At the previous CachyOS source pin
`478b9f7d63f69c4db8a502626db02bd6c457cfbc`, the upstream EAC metadata was
recorded as kernel and headers `7.3.5-2`; that observation is historical and
has not been re-verified against the new source pin. The local flake deliberately
keeps selecting the tested official `7.3.7-2` packages with explicit SHA-256
pins; it does not claim that the current upstream metadata contains that version.

| Artifact | Active version |
|---|---:|
| `linux-cachyos-eac` | `7.3.7-2` |
| `systemd-boot-cachyos-signed` | `262.2_1-1` |
| `cachyos-eac-signing-key` (public CA) | `1-2` |

The EAC kernel is therefore **7.3.7-2**, separate from the primary
`linux-cachyos-rt-bore-lto-scx-test` derivation. The primary/default boot entry
remains the boot-tested daily kernel with `MAXSMP` disabled and
`NR_CPUS=128`. Keep it as the normal daily entry and recovery path.

The upstream Nix package fetches the official CachyOS binary package archives
and unpacks their already-signed kernel image and module tree. The matching
systemd-boot-cachyos-signed package contains the pre-signed systemd-bootx64.efi.
The public certificate is provided separately as cachyos-eac-ca.der. The
private signing key is not part of these packages and must never enter this
repository, the Nix store, Cachix, or CI artifacts.

### Local EAC package pin and archive correction

The local configuration intentionally remains pinned to the tested
`7.3.7-2` kernel and matching headers. The locked CachyOS source's
`eac/version.json` currently reports `7.3.5-2`, while the live x86_64
repository has advanced to `7.3.7-3`. The exact `7.3.7-2` kernel and
headers packages, including their detached signatures, remain in the official
CachyOS archive. The flake therefore fetches those two pinned payloads from
`https://archive.cachyos.org/archive/cachyos/` with the existing SHA-256
pins. The signed systemd-boot and public signing-key packages retain the
CDN77 mirror path through the upstream package factory.

The fetch adapter supports both the older singular `url` and current plural
`urls` input accepted by Nixpkgs `fetchurl`. It only redirects live
CachyOS-repository URLs for the remaining EAC artifacts; archived kernel and
headers URLs are left intact. Both manual workflows download the same
archived kernel/header packages, verify their detached CachyOS PGP signatures,
and compare their SHA-256 hashes before publishing.
Both manual workflows download the kernel and headers packages plus their
detached signatures. They reject HTML, unexpected sizes, and invalid
Zstandard magic; import the pinned CachyOS package-signing fingerprint
`882DCFE48E2051D48E2562ABF3B607488DB35A47`; verify both detached PGP
signatures; and only then compare both archive hashes.

| Artifact | Active SHA-256 SRI |
|---|---|
| EAC kernel `7.3.7-2` | `sha256-F0tSYYjsobYz0JxiVoXHLpS7inQElZCSAFJGyK2CUT8=` |
| EAC headers `7.3.7-2` | `sha256-KTaJTo9D6PPK6Am0BeDYnh1IfO2i34+rwHSuJUw6U4I=` |

The hashes are pins, not a substitute for signature verification. A missing
archive, HTML response, invalid Zstandard header, key-fingerprint mismatch,
invalid package signature, or digest mismatch stops both workflows before
Nix builds or Cachix publication. A successful PGP and SHA check must still
be observed on a manual run before EAC cache publication is claimed.

This version alignment does not change the primary/default daily
`7.3.7` RT-Bore-LTO SCX kernel, its Kconfig, or the CachyOS source
`flake.lock` revision.

## Epic public-key documentation and reference-host result

CachyOS documents that its EAC kernel and systemd-boot are signed by the
CachyOS EAC CA, and that enrolling this CA in the firmware Secure Boot
database lets the firmware verify those binaries. That proves the package
signature and firmware trust relationship; it does not by itself publish
the exact certificate fingerprint mapping used by Epic's EAC well-known-key
check.

Epic's 2 December 2026 EAC Linux v2 launch announcement names CachyOS among
the distributions it has successfully tested. The public well-known-key list
described in Epic's documentation does not identify the CachyOS EAC CA by
name or fingerprint. This repository therefore cannot independently derive
the public key-acceptance mapping from those documents.

There is now a separate, concrete host result: on 2026-12-05 the reference-host
owner reported that Fortnite launched successfully after selecting a
NixOS-generated Type #1 entry for the official CachyOS `7.3.7-2` EAC kernel.
That successful session used the entry whose evaluated command line included
both `iommu.passthrough=0` and `intel_iommu=on`. This is owner-reported
functional evidence for that host and that tested boot path; it is not an
independent test, a guarantee for other machines or versions, or proof that
the public documentation exposes the exact CA fingerprint.

Keep the distinction clear: the repository can verify the original kernel
and bootloader against the bundled CachyOS EAC CA, and the reference host has
successfully launched Fortnite with the matching Type #1 path. Do not infer
universal Epic compatibility from package signatures alone. Firmware Secure
Boot remains a separate host trust decision and must not be enabled solely
because a package signature verifies.

## NixOS integration

The opt-in NixOS specialisation is named `eac-cachyos-signed` and selects
the official prebuilt `linux-cachyos-eac` package from the pinned CachyOS
Flake input. NixOS builds that specialisation's own initrd using the existing
host configuration, including its NVMe, USB HID, dm-crypt, Btrfs, and LUKS
root requirements. The daily/default kernel remains the boot-tested
`linux-cachyos-rt-bore-lto-scx-test` 7.3.7 build.

The primary SCX boot entry uses the systemd-boot sort key `nixos`. The EAC
specialisation deliberately inherits that same key and the parent generation's
version, which keeps each generation's EAC choice immediately below its matching
SCX entry. Do not override the EAC sort key independently: doing so detaches it
from the parent generation and groups EAC entries separately.

CachyOS requires the EAC kernel to be loaded directly by its CachyOS-signed
systemd-boot. Do not wrap the EAC kernel in a UKI and do not sign the kernel
or a wrapper with the local sbctl Database Key: EAC checks the original
CachyOS EAC CA signature. The repository therefore uses two distinct paths:

- Daily SCX: a normal NixOS UKI under `EFI/Linux/`, signed with the local
  sbctl DB key and kept as the persistent systemd-boot default.
- EAC: the original CachyOS-signed kernel copied unchanged to
  `EFI/Linux/nixos-cachyos-eac-<version>-vmlinuz`, the matching NixOS
  specialisation initrd copied to `EFI/Linux/nixos-cachyos-eac-<version>-initrd`,
  and a Type #1 entry at `loader/entries/nixos-cachyos-eac.conf`.

NixOS remains responsible for installing the signed systemd-boot binary and
its normal generation entries. The `boot.loader.systemd-boot.extraInstallCommands`
post-install hook performs these steps after the system generation already
exists:

1. Verifies and installs the exact, unmodified CachyOS-signed
   `systemd-boot-cachyos-signed` binary at
   `EFI/systemd/systemd-bootx64.efi` and `EFI/BOOT/BOOTX64.EFI`, using the
   packaged public CachyOS EAC CA.
2. Preserves bootctl's optional
   `EFI/systemd/systemd-boot-fallbackx64.efi` previous-loader recovery copy.
   If it is not already signed by the CachyOS CA or local DB certificate, the
   hook signs and verifies this recovery copy with the local sbctl DB key.
3. Builds the daily UKI and the EAC specialisation's
   `system.build.toplevel` at hook runtime from the immutable Flake source
   path (`self.outPath`). It does not interpolate either output into the
   system toplevel, avoiding a derivation cycle.
4. Reads the EAC specialisation's `kernel`, `initrd`, and `kernel-params`
   outputs. It verifies that the kernel has exactly one signature issued by
   the CachyOS EAC CA and that the command line contains `root=` plus all
   required EAC options. It copies the kernel and matching initrd to the ESP
   without re-signing the kernel.
5. Writes `loader/entries/nixos-cachyos-eac.conf` as a Type #1 entry. Its
   `linux` line points directly to the copied CachyOS-signed kernel, its
   `initrd` line points to the copied NixOS initrd, and its `options` line
   contains `init=<EAC-toplevel>/init` followed by the EAC specialisation's
   evaluated kernel parameters.

   CachyOS requires the complete measured-command-line set, including
   `lockdown=integrity`, `lsm=landlock,lockdown,yama,integrity,bpf`,
   `iommu.passthrough=0`, `intel_iommu=on`, `module.sig_enforce=1`, and
   `sysctl.kernel.kexec_load_disabled=1`. Although `intel_iommu=on` is named
   for Intel, CachyOS requires this exact token on both AMD and Intel hosts.
   On AMD, verify actual IOMMU activation independently through AMD-Vi kernel
   logs and `/sys/kernel/iommu_groups`; the command-line token is not evidence
   that firmware AMD-Vi is enabled. The reference host's `configuration.nix`
   deliberately leaves `amd_iommu=on` and `iommu=pt` unset: the EAC token
   does not enable AMD-Vi or replace firmware configuration. Keep these
   EAC-specific parameters out of the daily SCX profile.

6. Signs only the daily SCX UKI with the local DB key. Once the direct EAC
   kernel, initrd, and entry are installed and verified, it removes the
   previous EAC UKI from the sbctl file database and ESP, prunes only stale
   EAC kernel/initrd copies owned by this integration, and removes stale
   daily SCX UKIs.
7. Sets the daily SCX UKI as the persistent default with
   `bootctl set-default`. The EAC Type #1 entry remains selectable and never
   becomes the daily default after a rebuild.

## Boot selection and daily-default behavior

The EAC entry is intentionally selectable, not the persistent default. The
post-install hook writes `loader/entries/nixos-cachyos-eac.conf` and then sets
the daily SCX UKI as the persistent default. This keeps ordinary NixOS boots
on the tested SCX kernel and avoids making every restart an EAC boot.

To request one EAC boot, select the stable entry for the next restart:

```sh
sudo bootctl list
sudo bootctl set-oneshot nixos-cachyos-eac.conf
sudo reboot
```

The one-shot selection is consumed by the next boot. After that boot, the
persistent daily SCX default is used again on a later restart. Therefore,
repeat `bootctl set-oneshot nixos-cachyos-eac.conf` before each reboot when
the next session needs the EAC kernel. Do not change the daily SCX default
and do not add the EAC-only parameters to the global kernel command line.

After booting, verify the selected entry and both required options before
starting Fortnite:

```sh
sudo bootctl status
uname -r
cat /proc/cmdline
```

The expected kernel is `7.3.7-2-cachyos-eac`; the command line must contain
both `iommu.passthrough=0` and `intel_iommu=on`. The old
`nixos-cachyos-eac-<version>.efi` UKI is not the supported EAC path. If the
stable Type #1 entry is not yet listed but `bootctl list` shows a
generation-specific `(eac-cachyos-signed)` Type #1 entry, it may be used as
a temporary path only after verifying that its `options` line contains both
tokens. Never select the old EAC UKI as a substitute.

Pushing a repository change does not modify the machine's EFI System
Partition. The post-install hook runs during a local NixOS rebuild; only
after that rebuild succeeds should the stable entry appear and the old local
DB-signed EAC UKI disappear. The hook removes the legacy UKI only after the
replacement kernel, initrd, signature, and Type #1 entry have been verified.
Do not manually delete the old file before the replacement path is confirmed.

The EAC initrd is copied to the unencrypted ESP. The flake therefore asserts
that `boot.initrd.secrets` is empty in the EAC specialisation, and the
post-install hook fails closed if a secret-appending initrd hook is present.
The current host uses interactive LUKS unlocking and does not configure
`boot.initrd.secrets`.

The official CachyOS kernel and systemd-boot binaries are verified against
the packaged public EAC CA. The daily UKI and retained previous-loader
recovery copy use the local DB key. The original EAC kernel is never
registered with sbctl or signed by the local key. NixOS Type #1 generation
entries remain in the menu as recovery choices; the dedicated EAC entry is
also Type #1, but it is the only entry that loads the EAC kernel through the
CachyOS-signed systemd-boot with the required EAC options.

### Historical host observation — 2026-12-04 (superseded)

The earlier reference-host test booted an EAC UKI and observed
`Measured UKI: yes` and `Measured OS: yes`. A later signature inspection
showed that the outer EAC UKI was signed by the local `Database Key`, not
the CachyOS EAC CA. That image is not the supported EAC boot path and is
removed by the direct-boot migration. The daily SCX UKI was separately
confirmed to boot correctly and remains the persistent default.

### Reference-host Fortnite launch — 2026-12-05

The owner reported that Fortnite launched successfully after a one-shot
selection of the generation-specific NixOS Type #1 entry for the official
CachyOS `7.3.7-2-cachyos-eac` kernel. The working entry's command line
contained both `iommu.passthrough=0` and `intel_iommu=on`. The previous
EAC UKI path was still present on that deployed ESP and did not carry
`intel_iommu=on`; booting it reproduced the launch failure.

This confirms a successful Fortnite launch on the reference host with the
generation-specific Type #1 route. It does not yet confirm that the stable
`nixos-cachyos-eac.conf` entry created by the current post-install hook
has been deployed and tested on that host. The next local rebuild must install
that stable entry and remove the obsolete UKI after the replacement artifacts
pass the hook's checks. The daily SCX UKI remains the persistent default.

## Secure Boot enrollment on the ASUS host

Firmware key enrollment is deliberately manual. Do not enable Secure Boot
until both signer chains have been enrolled and the daily UKI and EAC direct
boot files have been verified.

Before changing firmware keys, back up the ESP and the current UEFI Secure
Boot variables (`PK`, `KEK`, `db`, and `dbx`). The reference ASUS board
currently starts with an ASUS PK/KEK and Microsoft/Canonical database
certificates. Enter UEFI Setup Mode using the board's Secure Boot key-management
controls while leaving Secure Boot verification disabled. Deleting the
existing firmware keys changes the Secure Boot trust database; it does not
format or modify the NixOS disks, but it does replace the factory trust
configuration.

After the flake activation has copied the public CA file, create the local
sbctl key hierarchy (only if it does not already exist), then enroll the
owner keys, Microsoft vendor certificates, and CachyOS EAC CA:

```sh
sudo sbctl create-keys
sudo sbctl enroll-keys --microsoft --custom
sudo sbctl list-enrolled-keys
```

**ASUS-specific rule:** do not add `--firmware-builtin` to the enrollment
command. The CachyOS guide warns that ASUS and Gigabyte firmware can receive
duplicate built-in certificates when this flag is combined with
`--microsoft --custom`, causing a Secure Boot Violation. Check that
`CachyOS EAC CA` appears under the enrolled `db` list before continuing.
Do not restore factory keys after this enrollment.

Then rebuild the active NixOS configuration. The hook installs the daily
SCX UKI, copies the original EAC kernel and matching initrd to the ESP, and
writes the direct Type #1 systemd-boot entry:

```sh
sudo nixos-rebuild switch --flake /etc/nixos/nixos#nixos
```

Before enabling Secure Boot, verify the loader and all three kernel paths
separately; when the retained previous-loader copy exists, verify it too:

- CachyOS-signed systemd-boot:
  `sbverify --cert <CachyOS-CA-PEM> /boot/EFI/systemd/systemd-bootx64.efi`
- Removable-media fallback loader:
  `sbverify --cert <CachyOS-CA-PEM> /boot/EFI/BOOT/BOOTX64.EFI`
- Retained previous-loader recovery copy (optional):
  `sbverify --cert /var/lib/sbctl/keys/db/db.pem /boot/EFI/systemd/systemd-boot-fallbackx64.efi`
- Daily SCX UKI:
  `sbverify --cert /var/lib/sbctl/keys/db/db.pem /boot/EFI/Linux/nixos-cachyos-scx-test-<daily-version>.efi`
- Official EAC kernel copied to the ESP:
  `sbverify --cert <CachyOS-CA-PEM> /boot/EFI/Linux/nixos-cachyos-eac-7.3.7-2-vmlinuz`

The public CA is shipped as DER; convert it to PEM for `sbverify` with:

```sh
sudo openssl x509 -inform DER \\
  -in /etc/cachyos-eac/cachyos-eac-ca.der \\
  -out /tmp/cachyos-eac-ca.pem
```

The EAC kernel must show exactly one signature whose issuer is
`CachyOS EAC CA`, followed by `Signature verification OK`. The daily UKI
and optional retained previous-loader recovery copy use the local DB key.
The EAC kernel and primary CachyOS-signed systemd-boot must never be
registered in sbctl or signed with the local DB key. The old
`nixos-cachyos-eac-*.efi` UKI is retired and should no longer appear in
`sbctl list-files`.

Only after the enrolled-key list and all required signature checks pass
should Secure Boot be enabled in firmware. On ASUS firmware, use the Secure
Boot option that enforces UEFI signatures (commonly exposed through
`Windows UEFI Mode`); retain the custom-enrolled keys and do not restore
factory keys. Firmware menu labels vary by BIOS revision. Leave Secure Boot
disabled if the board's key state or the signature checks differ from these
instructions.

The daily SCX UKI is a complete PE/COFF image that systemd-stub measures as
a UKI. The EAC path is intentionally not a UKI: the CachyOS-signed
systemd-boot directly verifies and measures the EAC kernel and matching
initrd into TPM 2.0 before handing control to the NixOS initrd. Do not use
`Measured UKI: yes` as evidence that the EAC Type #1 entry loaded the
correct CachyOS kernel signature; inspect the kernel's single signature
against the CachyOS EAC CA and the TPM measured-boot state separately.

## Read-only checks after the EAC path is deliberately configured

After the CA and local keys are enrolled, the rebuild hook has installed the
signed primary loader, daily UKI, and EAC direct-kernel entry, Secure Boot is
enabled, and the signer checks have passed, inspect:

```sh
uname -r
cat /proc/cmdline
cat /sys/kernel/security/lockdown
cat /sys/kernel/security/lsm
cat /proc/sys/kernel/kexec_load_disabled
sudo sbctl status
sudo sbctl list-enrolled-keys
sudo efibootmgr
sudo bootctl status
```

The EAC entry should report the `linux-cachyos-eac` kernel, the required
kernel command line, lockdown integrity, BPF LSM, kexec disabled, active
IOMMU/AMD-Vi, Secure Boot enabled, TPM 2.0 present, and the CachyOS EAC CA
in the firmware database. The official CachyOS `eac-status` tool checks more
of the boot chain than these individual commands; it is not included in this
NixOS integration yet.

## Verification workflow

The manual **CachyOS EAC kernel verification (manual)** workflow fetches the official Nix
package outputs and verifies the kernel and signed systemd-boot signatures
with `sbverify --cert` against the public CachyOS EAC CA. It does not compile
a custom kernel or sign/re-sign either binary. The manual **CachyOS EAC
kernel binary cache (manual)** workflow performs the same verification and
publishes the official kernel outputs, signed bootloader, and public CA to
the project Cachix cache. Neither workflow activates the specialisation or
changes the machine's firmware settings.

A successful workflow confirms only the package outputs and their EFI
signatures against the public CachyOS CA. It does not prove that Epic has
accepted that CA as a well-known key, that firmware key enrollment and the
NixOS post-install steps have run on the target host, that normal kernels are
signed with the local DB key, that Secure Boot and TPM measured boot pass on
this machine, or that Fortnite/EAC launches. Verify the hardware path
separately before claiming an EAC result.

## Sources

- [Epic Games: EAC Linux v2 requirements and well-known signing-key list](https://onlineservices.epicgames.com/news/introducing-easy-anti-cheat-linux-v2)
- [Epic Games: EAC Linux v2 / Fortnite Linux Beta update](https://onlineservices.epicgames.com/news/eac-linux-v2-brings-fortnite-to-linux-in-beta)
- [CachyOS: Easy Anti-Cheat Linux v2 requirements and setup](https://wiki.cachyos.org/configuration/easy_anti_cheat/)
- [CachyOS: November 2026 release notes](https://blog.cachyos.org/blog/2611-november-release/)
- [Pinned Nix CachyOS kernel Flake input](https://github.com/xddxdd/nix-cachyos-kernel/tree/241f3250c2a700c5b9deb0db559b3ddff73528f4)
- [CachyOS EAC kernel package source](https://github.com/xddxdd/nix-cachyos-kernel/tree/241f3250c2a700c5b9deb0db559b3ddff73528f4/eac)

## Epic Easy Anti-Cheat Linux v2 service

The signed CachyOS EAC kernel and systemd-boot are only the boot-integrity half of the
setup. Epic's Linux v2 implementation also requires its userspace daemon,
activated on demand by the abstract `@easyanticheat_eos` socket. This
repository now packages the official setup/service executable from Epic's
CDN with a fixed SHA-256 hash and declares the socket and service through
NixOS. The proprietary executable is fetched during the Nix build; no vendor
binary is committed to this repository.

The `services.easyanticheat-eos` module is imported by the NixOS flake but
is disabled by default. It is enabled only inside the existing
`eac-cachyos-signed` specialisation. The regular daily SCX profile therefore
does not install the EAC daemon or expose its socket. The EAC service is
socket-activated and is not intended to stay running when no protected game
is using it.

### Apply and authorize the local account

Rebuild the existing flake as usual:

```sh
sudo nixos-rebuild switch --flake /etc/nixos/nixos#nixos
```

Reboot into the **NixOS CachyOS EAC** Type #1 systemd-boot entry. In that EAC profile,
authorize only the account that will launch Fortnite. The reference host's
`localhost` account currently has UID `1000`:

```sh
sudo easyanticheat_eos authorizeuser --uid=1000
```

Use `id -u localhost` to confirm the UID before running the command if the
account's UID has changed. This is a one-time host-state authorization stored
under `/var/lib/easyanticheat_eos`; it does not belong in the Nix store or
the repository.

Check that the socket is listening before launching Fortnite:

```sh
systemctl status easyanticheat_eos.socket --no-pager
```

Before a protected game connects, the service may correctly show as inactive;
the socket should be active. After launching Fortnite, inspect the service and
its boot journal:

```sh
systemctl status easyanticheat_eos.service --no-pager
journalctl -b -u easyanticheat_eos.socket -u easyanticheat_eos.service --no-pager
```

The service integration was exercised on the reference host on 2026-12-05:
the owner reported a successful Fortnite launch after booting the
generation-specific Type #1 EAC entry with both required IOMMU tokens. This
is a host-specific runtime observation, not an independent or universal
compatibility guarantee. Tournament play remains unsupported by Epic's
current Linux beta.

The package hash was checked against the Epic CDN payload on 2026-12-03. Epic
may republish the endpoint; a changed payload will fail the fixed-output Nix
fetch rather than silently replacing the executable. Refresh the hash only
after verifying the new payload from Epic's official endpoint.

