# Official CachyOS EAC-signed kernel on NixOS

## Status

The EAC entry uses the official, prebuilt CachyOS EAC kernel package and its
matching signed systemd-boot binary from the repository's pinned
`cachyos-kernel` Flake input. It does **not** derive a local RT-Bore-LTO
kernel and does **not** replace the tested daily kernel.

This NixOS integration does not compile a custom EAC kernel: it selects the
pinned upstream prebuilt, already-signed EAC package. It does not enroll
firmware keys or enable Secure Boot automatically. It reuses the existing
systemd-boot NVRAM entry rather than creating a second EAC-specific entry.

The current source lock pin is CachyOS
`241f3250c2a700c5b9deb0db559b3ddff73528f4`. Its upstream EAC metadata now
records kernel and headers `7.3.7-2`; their hashes match the explicit local
pins. The local flake preserves the package factory and keeps explicit
version/hash overrides as a reproducibility guard.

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

### Local EAC package pin and mirror correction

The earlier manual cache attempts exposed the retired `7.3.5-2` headers
package and a stale mirror entry. The merged CachyOS release metadata now
lists the official `7.3.7-2` kernel and matching headers. The local flake
continues to pin those two metadata entries explicitly and redirects package
fetches to the official CDN77 mirror; the upstream package factory, signed
bootloader version, and public EAC CA remain intact.

The active source is the official CachyOS CDN77 repository endpoint, listed
as a Tier-1 mirror in the
[CachyOS mirror list](https://github.com/CachyOS/CachyOS-PKGBUILDS/blob/master/cachyos-mirrorlist/cachyos-mirrorlist).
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

## Epic well-known-key acceptance is not confirmed

CachyOS documents that its EAC kernel and systemd-boot are signed by the
CachyOS EAC CA, and that enrolling this CA in the firmware Secure Boot
database lets the firmware verify those binaries. That proves the package
signature and firmware trust relationship; it does **not** by itself prove
that EAC accepts the CA as one of Epic's well-known signing keys.

Epic does not directly sign third-party kernels. The distribution signs its
own kernel and modules, and EAC checks whether the signing key is in Epic's
well-known list. Epic's 2 December 2026 EAC Linux v2 launch announcement names
CachyOS among the distributions it has successfully tested. Separately, the
public well-known-key list in Epic's October 14 article (updated December 2)
lists Canonical, Fedora, Universal Blue, Debian, openSUSE, SUSE, Rocky Linux,
Microsoft UEFI CA, and AlmaLinux, but does not identify the CachyOS EAC CA by
name or fingerprint. The launch announcement is positive evidence of
CachyOS-level testing, but the public material does not let this repository
independently map the exact CA certificate to an Epic-recognized key.

Therefore this repository can fetch the official CachyOS-signed kernel and
bootloader and cryptographically verify their signatures against the bundled
public CachyOS CA. It cannot claim that Epic has accepted that CA or that the
protected game will pass EAC Linux v2. Treat the profile as a candidate EAC
boot path until Epic confirms the certificate's acceptance or the public
well-known list is updated. Do not enable Secure Boot solely to infer or claim
Epic EAC eligibility: firmware Secure Boot is a separate host trust decision,
and passing the host's signature checks does not prove that Epic accepts this
CachyOS CA or that Fortnite/EAC will launch.

## NixOS integration

The opt-in NixOS specialisation is named `eac-cachyos-signed` and selects
the official prebuilt `linux-cachyos-eac` package from the pinned CachyOS
Flake input. NixOS builds the specialisation's own initrd using the existing
host configuration, including its NVMe, USB HID, dm-crypt, Btrfs, and LUKS
root requirements. The daily/default kernel remains the boot-tested
`linux-cachyos-rt-bore-lto-scx-test` 7.3.7 build.

NixOS remains responsible for installing the systemd-boot loader and its
generation entries. The `boot.loader.systemd-boot.extraInstallCommands`
post-install hook:

1. Verifies the supplied CachyOS-signed `systemd-boot-cachyos-signed`
   binary against the packaged public EAC CA.
2. Installs that exact, unmodified binary at
   `EFI/systemd/systemd-bootx64.efi` and `EFI/BOOT/BOOTX64.EFI`, then
   verifies both installed copies against the CachyOS EAC CA.
3. Preserves bootctl's optional
   `EFI/systemd/systemd-boot-fallbackx64.efi` previous-loader recovery copy.
   If it is not already signed by the CachyOS CA or local DB certificate, the
   hook signs and verifies it with the local sbctl DB key. This is distinct
   from the removable-media fallback at `EFI/BOOT/BOOTX64.EFI`.
4. If the local
   `/var/lib/sbctl/keys/db/db.key` and `db.pem` exist, invokes the configured
   Nix CLI from the post-install hook to build both UKIs at runtime from the
   immutable Flake source path (`self.outPath`). The hook deliberately does
   **not** interpolate either `system.build.uki` output into the system
   toplevel: the default UKI command line points to that profile's own
   `system.build.toplevel/init`, so making the toplevel depend on its UKI
   would create an infinite derivation cycle. Runtime builds happen only after
   the system generation already exists, and each UKI retains its matching
   profile's kernel, initrd, and command line.
5. Installs the two UKIs under `EFI/Linux/` with stable descriptive names:
   `nixos-cachyos-scx-test-<daily-version>.efi` and
   `nixos-cachyos-eac-<eac-version>.efi`. It signs both files with
   `sbctl sign --save` and verifies each outer UKI signature against the
   local DB certificate. After both new images pass verification, it removes
   only older files matching the integration's daily/EAC UKI name prefixes,
   preventing stale-version accumulation without touching unrelated EFI apps.
6. Sets the daily SCX UKI as the persistent systemd-boot default with
   `bootctl set-default`. The EAC UKI remains visible and selectable in the
   same systemd-boot menu. This is re-applied after every successful rebuild,
   so the EAC profile cannot silently become the default after a generation
   change.

The UKIs are complete PE/COFF EFI applications containing their matching
kernel (`.linux`), initrd (`.initrd`), kernel command line (`.cmdline`),
OS metadata, and systemd-stub. systemd-boot discovers the images as Type #2
entries from `EFI/Linux/`. No extra firmware NVRAM entry or BootOrder change
is required; the existing `Linux Boot Manager` entry continues to point to
`EFI/SYSTEMD/SYSTEMD-BOOTX64.EFI`.

NixOS Type #1 generation entries remain in the menu as legacy recovery
options. Their separately loaded initrd is not covered by the outer UKI
signature, so they do not provide the same authenticated kernel+initrd+
command-line bundle. For the complete signed boot image path with Secure Boot
enabled, select one of the Type #2 UKIs under `EFI/Linux/`.

The local signing hook is fail-closed for the UKI install stage: if either
expected UKI output is missing or cannot be signed and verified, the
bootloader installation command fails rather than silently claiming a
complete Secure Boot path. If the local DB key pair does not exist, the hook
installs and verifies the CachyOS-signed bootloader but emits a warning and
does not install or sign either UKI. Secure Boot must remain disabled until
the local keys have been created/enrolled and both UKIs have been signed and
verified.

The hook also retains the legacy NixOS kernel-image signing path for the
ordinary Type #1 generation entries: it checks each image against the
CachyOS EAC CA first, leaves already CachyOS-signed images unchanged, skips
old nonofficial EAC experiments, and signs other NixOS kernel EFI images
with the local DB key. The official EAC kernel package and the CachyOS-signed
systemd-boot binary are never re-signed in place. The UKI wrapper is a
separate EFI file signed by the local DB key; the upstream kernel binary and
its in-tree module signatures remain part of the official CachyOS package.

The public certificate is installed at
`/etc/cachyos-eac/cachyos-eac-ca.der`. A NixOS activation script copies it
as a regular DER file to
`/var/lib/sbctl/keys/custom/db/cachyos-eac-ca.der`, the directory read by
`sbctl enroll-keys --custom`. This must be a regular file because sbctl
ignores symlinks when importing custom certificates. Only the public CA is
exposed; the private CachyOS signing key is not present in this package, the
Nix store, or this repository. The local sbctl private key remains on the
host under `/var/lib/sbctl/keys/db/`.

### Reference-host Secure Boot validation — 2026-12-04

The repository owner reports successful boots of both the daily SCX
UKI and the official CachyOS EAC UKI on the target ASUS/NixOS host. In the
captured EAC session, firmware Secure Boot was enabled and
`bootctl status` reported `Secure Boot: enabled (user)`,
`Measured UKI: yes`, and `Measured OS: yes`; the kernel reported
`[integrity]` as the active lockdown mode. Both UKI files independently
verified against the enrolled local DB certificate with
`sbverify --cert`. The daily SCX UKI was separately confirmed to boot
correctly and is the persistent systemd-boot default, while the EAC UKI
remains selectable.

This is owner-reported physical-host validation for the exact reference
configuration, not a guarantee for other hardware or firmware. It verifies
the Secure Boot/UKI boot path; it does not establish Epic's acceptance of
the CachyOS EAC CA or prove a Fortnite/EAC game launch.
## Secure Boot enrollment on the ASUS host

Firmware key enrollment is deliberately manual. Do not enable Secure Boot
until both signer chains have been enrolled and the normal daily kernel has
been signed and verified.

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
`--microsoft --custom`, causing a Secure Boot Violation. The ASUS factory
PK/KEK are replaced by the local sbctl hierarchy; `--microsoft` re-adds
Microsoft's vendor certificates, and `--custom` adds the CachyOS EAC CA.
Check that `CachyOS EAC CA` appears under the enrolled `db` list before
continuing. Do not restore factory keys after this enrollment.

Then rebuild the active NixOS configuration so the post-install hook
installs and signs the daily and EAC UKIs with the local DB key (and retains
signatures for the legacy generation kernel images):

```sh
sudo nixos-rebuild switch --flake /etc/nixos/nixos#nixos
```

Before enabling Secure Boot, verify the loader and both kernel trust chains
separately; when the retained previous-loader copy exists, verify it too:

- CachyOS-signed systemd-boot: `sbverify --cert <CachyOS-CA-PEM> /boot/EFI/systemd/systemd-bootx64.efi`
- Removable-media fallback loader: `sbverify --cert <CachyOS-CA-PEM> /boot/EFI/BOOT/BOOTX64.EFI`
- Retained previous-loader recovery copy (optional): `sbverify --cert /var/lib/sbctl/keys/db/db.pem /boot/EFI/systemd/systemd-boot-fallbackx64.efi`
- Daily SCX UKI: `sbverify --cert /var/lib/sbctl/keys/db/db.pem /boot/EFI/Linux/nixos-cachyos-scx-test-<daily-version>.efi`
- Official EAC UKI wrapper: `sbverify --cert /var/lib/sbctl/keys/db/db.pem /boot/EFI/Linux/nixos-cachyos-eac-<eac-version>.efi`
- Legacy daily kernel image (Type #1 fallback): `sbverify --cert /var/lib/sbctl/keys/db/db.pem /boot/EFI/nixos/<daily-kernel>-bzImage.efi`
- Original official EAC kernel binary, when checking the package artifact itself: `sbverify --cert <CachyOS-CA-PEM> /boot/EFI/nixos/<official-eac-kernel>-bzImage.efi`

The public CA is shipped as DER; convert it to PEM for `sbverify` with:

```sh
sudo openssl x509 -inform DER \
  -in /etc/cachyos-eac/cachyos-eac-ca.der \
  -out /tmp/cachyos-eac-ca.pem
```

The `sbctl verify` command checks files against the local sbctl DB key.
It can therefore report CachyOS-signed systemd-boot or the official EAC
kernel as not signed by the local key. That is expected; verify those files
against the CachyOS CA as shown above. The retained previous-loader copy is
signed with the local DB key unless it already carries a valid CachyOS CA
signature. The signed UKI wrapper is different from the upstream
CachyOS EAC kernel package: do not run `sbctl sign` or `sbctl sign-all` on
the CachyOS-signed primary systemd-boot or original official EAC kernel
binary.

Only after the enrolled-key list and all required signature checks pass should
Secure Boot be enabled in firmware. On ASUS firmware, use the Secure Boot
option that enforces UEFI signatures (commonly exposed through
`Windows UEFI Mode`); retain the custom-enrolled keys and do not restore
factory keys. Firmware menu labels vary by BIOS revision. Leave Secure Boot
disabled if the board's key state or the signature checks differ from these
instructions.

The daily and official EAC UKIs each package the selected kernel,
matching initrd, and embedded command line into one EFI image; the outer UKI
is signed with the local sbctl DB key. systemd-stub exposes the UKI measurement
to TPM 2.0. The reference-host EAC boot reported `Measured UKI: yes` and
`Measured OS: yes`; retain the per-profile host-validation qualification
above, and do not infer Epic well-known-key acceptance from TPM measurements.

## Read-only checks after the EAC path is deliberately configured

After the CA and local keys are enrolled, the rebuild hook has installed the
signed primary loader and both UKIs, Secure Boot is enabled, and the UKI
signatures have been checked, inspect:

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

The signed CachyOS EAC kernel and UKI are only the boot-integrity half of the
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

Reboot into the existing **CachyOS EAC UKI** entry. In that EAC profile,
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

This adds the service integration but is not, by itself, proof that Epic accepts
the full host trust chain or that Fortnite launches successfully. Validate the
actual EAC result on the reference machine before marking the feature as
working. Tournament play remains unsupported by Epic's current Linux beta.

The package hash was checked against the Epic CDN payload on 2026-12-03. Epic
may republish the endpoint; a changed payload will fail the fixed-output Nix
fetch rather than silently replacing the executable. Refresh the hash only
after verifying the new payload from Epic's official endpoint.

