# flake.nix
{
  description = "NixOS CachyOS RT-Bore-LTO x86-64-v3 Kernel — Gaming + Hyprland + VFIO";

  # Publish the binary-cache endpoints to flake consumers. Signing trust is
  # deliberately not configured here: trusted-public-keys is a restricted
  # daemon setting and belongs in root-managed nix.settings in
  # hosts/nixos/configuration.nix, not in a client-supplied flake config.
  # This avoids asking an untrusted user process to modify the
  # daemon's trust policy.
  nixConfig = {
    extra-substituters = [
      "https://kumutuk-nixos-hyprland-vfio.cachix.org"
      "https://nix-community.cachix.org"
    ];
  };

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    cachyos-kernel.url = "github:xddxdd/nix-cachyos-kernel/release";
    # Reuse the kernel flake's exact Nixpkgs input when regenerating its package set.
    cachyos-nixpkgs.follows = "cachyos-kernel/nixpkgs";
    home-manager.url = "github:nix-community/home-manager";
    home-manager.inputs.nixpkgs.follows = "nixpkgs";
    # Serpantinum desktop shell (bar, notifications, launcher, clipboard,
    # dock, PipeWire audio engine, and gamma daemon). Its Nixpkgs input is
    # deliberately NOT followed from the root system: the shell builds
    # against the Quickshell/Qt revision upstream tests, while the host keeps
    # its own nixos-unstable userland. See docs/SERPANTINUM.md.
    serpantinum.url = "github:ilyamiro/serpantinum";
    # Impermanence is intentionally not imported: this configuration does
    # not define a persistent-storage layout. Reintroduce the input only
    # together with matching environment.persistence and Home Manager settings.
  };

  outputs =
    {
      self,
      nixpkgs,
      cachyos-kernel,
      cachyos-nixpkgs,
      home-manager,
      serpantinum,
      ...
    }:
    let
      system = "x86_64-linux";
      pkgs = nixpkgs.legacyPackages.${system};
      # Serpantinum 2.7.2 still pins Gamma 0.7.1's source hash correctly, but
      # the upstream cargo vendor hash no longer matches the vendored lock set.
      # Keep the source/version pins intact and override only the verified
      # fixed-output cargo hash calculated by the current Nix build.
      serpantinumBasePackage = serpantinum.packages.${system}.default;
      serpantinumGammaPackage = serpantinumBasePackage.passthru.serpantinum-gamma.overrideAttrs (_: {
        cargoHash = "sha256-Pm/Y38SiYvKLRLNJkzmhPFvm+zlK0uRZMvxG+nSIIOs=";
      });
      serpantinumPackage = serpantinumBasePackage.override {
        serpantinum-gamma = serpantinumGammaPackage;
      };
      # Keep kernel and out-of-tree module derivations on the exact Nixpkgs revision
      # used by nix-cachyos-kernel's pinned overlay.
      # Keep unfree kernel dependencies enabled, but retain Nixpkgs' default
      # rejection of insecure packages. If the pinned kernel closure ever needs
      # an insecure dependency, add a named, justified exception rather than a
      # catch-all predicate for the entire CachyOS package set.
      cachyosPkgs = import cachyos-nixpkgs {
        inherit system;
        config.allowUnfree = true;
      };
      cachyosKernelHelpers = cachyosPkgs.callPackage "${cachyos-kernel}/helpers.nix" { };
      # Official CachyOS EAC artifacts are prebuilt binaries signed by the
      # CachyOS EAC CA. Public Epic key-list acceptance is not independently
      # confirmed; see docs/EAC-RT-BORE-LTO.md. Never rebuild or re-sign them.
      # The locked upstream eac/version.json now reports 7.3.5-2, while this
      # host's tested EAC profile intentionally remains pinned to 7.3.7-2.
      # CachyOS retains the exact kernel/header payloads and signatures in its
      # official archive. Other signed EAC artifacts continue through CDN77.
      cachyosEacVersion = "7.3.7-2";
      cachyosEacKernelHash = "sha256-F0tSYYjsobYz0JxiVoXHLpS7inQElZCSAFJGyK2CUT8=";
      cachyosEacHeadersHash = "sha256-KTaJTo9D6PPK6Am0BeDYnh1IfO2i34+rwHSuJUw6U4I=";
      cachyosEacUpstreamRepo = "https://mirror.cachyos.org/repo/x86_64/cachyos/";
      cachyosEacMirrorRepo = "https://cdn77.cachyos.org/repo/x86_64/cachyos/";
      cachyosEacArchiveRepo = "https://archive.cachyos.org/archive/cachyos/";
      cachyosEacLib = cachyosPkgs.lib // {
        importJSON =
          path:
          let
            sourceVersions = cachyosPkgs.lib.importJSON path;
          in
          if builtins.toString path == "${cachyos-kernel}/eac/version.json" then
            sourceVersions
            // {
              "linux-cachyos-eac" = sourceVersions."linux-cachyos-eac" // {
                version = cachyosEacVersion;
                url = "${cachyosEacArchiveRepo}linux-cachyos-eac-${cachyosEacVersion}-x86_64.pkg.tar.zst";
                hash = cachyosEacKernelHash;
              };
              "linux-cachyos-eac-headers" = sourceVersions."linux-cachyos-eac-headers" // {
                version = cachyosEacVersion;
                url = "${cachyosEacArchiveRepo}linux-cachyos-eac-headers-${cachyosEacVersion}-x86_64.pkg.tar.zst";
                hash = cachyosEacHeadersHash;
              };
            }
          else
            sourceVersions;
      };
      cachyosEacPackages = cachyosPkgs.callPackage "${cachyos-kernel}/eac/default.nix" {
        lib = cachyosEacLib;
        fetchurl =
          args:
          let
            mapCachyosEacUrl =
              url:
              if cachyosPkgs.lib.hasPrefix cachyosEacUpstreamRepo url then
                cachyosEacMirrorRepo + (cachyosPkgs.lib.removePrefix cachyosEacUpstreamRepo url)
              else
                url;
            mirroredArgs =
              if args ? urls then
                args // { urls = map mapCachyosEacUrl args.urls; }
              else if args ? url then
                args // { url = mapCachyosEacUrl args.url; }
              else
                args;
          in
          cachyosPkgs.fetchurl mirroredArgs;
      };

      cachyosEacKernelPackages = cachyosEacPackages.linuxPackages-cachyos-eac;
      cachyosEacSignedBootloader = cachyosEacPackages.systemd-boot-cachyos-signed;
      cachyosEacSigningKey = cachyosEacPackages.cachyos-eac-signing-key;
      rtBoreLtoV3KernelFor =
        kcfi:
        cachyos-kernel.legacyPackages.${system}.linux-cachyos-rt-bore-lto.override {
          processorOpt = "x86_64-v3";
          bbr3 = true;
          inherit kcfi;
        };
      # Legacy alternative 1 (inactive): the unmodified RT-Bore-LTO package set.
      # The boot-tested cpumask-limited profile below is now the primary kernel.
      # rtBoreLtoV3KernelPackagesFor =
      #   kcfi:
      #   cachyosKernelHelpers.kernelModuleLLVMOverride (
      #     cachyosPkgs.linuxKernel.packagesFor (rtBoreLtoV3KernelFor kcfi)
      #   );

      # Primary daily kernel: this is the previously diagnostic SCX cpumask
      # profile, promoted after the reference host booted it successfully.
      # MAXSMP is disabled and NR_CPUS is fixed at 128; on x86 this also removes
      # MAXSMP's implicit CPUMASK_OFFSTACK selection. Keep DEBUG_PER_CPU_MAPS
      # disabled. RT-Bore, PREEMPT_RT, ThinLTO, BPF, and x86-64-v3 are unchanged.
      # Retain the -scx-test derivation/module suffix so the boot-tested 7.3.7
      # artifact identity and cache paths do not change. This does not prove
      # that the cpumask setting fixed the original allocator failure.
      rtBoreLtoV3ScxTestKernelFor =
        kcfi:
        let
          baseKernel = rtBoreLtoV3KernelFor kcfi;
        in
        baseKernel.override {
          pname = "linux-cachyos-rt-bore-lto-scx-test";
          modDirVersion = "${baseKernel.version}-cachyos-lto-scx-test";
          structuredExtraConfig = with cachyosPkgs.lib.kernel; {
            MAXSMP = cachyosPkgs.lib.mkForce no;
            NR_CPUS = cachyosPkgs.lib.mkForce (option (freeform "128"));
            LOCALVERSION = freeform "-cachyos-lto-scx-test";
          };
        };
      rtBoreLtoV3ScxTestKernelPackagesFor =
        kcfi:
        cachyosKernelHelpers.kernelModuleLLVMOverride (
          cachyosPkgs.linuxKernel.packagesFor (rtBoreLtoV3ScxTestKernelFor kcfi)
        );

      # LSFG-VK v2 is licensed CC BY-NC-ND 4.0, so allow it explicitly for this
      # standalone package output while keeping the main package set unchanged.
      pkgsUnfree = import nixpkgs {
        inherit system;
        config.allowUnfree = true;
      };
      lsfgVkV2Package = pkgsUnfree.callPackage ./lsfg-vk-v2.nix { };
      makoRendererPackage = pkgs.callPackage ./mako-renderer.nix { };
      heliumPackage = pkgs.callPackage ./helium.nix { };
      kernelManagerPackage = pkgs.callPackage ./kernel-manager.nix { };
    in
    {
      nixosConfigurations.nixos = nixpkgs.lib.nixosSystem {
        inherit system;
        modules = [
          ./easyanticheat-eos-module.nix
          ./darling-lol.nix
          home-manager.nixosModules.home-manager
          # Serpantinum system module: registers the PAM service its lock
          # screen authenticates against, enables Ski as the default file
          # manager, and defaults the shared prerequisites (NetworkManager,
          # Bluetooth, i2c, PipeWire, rtkit, power-profiles-daemon, and the
          # nerd-fonts.iosevka glyph font). Everything it sets uses
          # mkDefault, so the explicit values in configuration.nix win.
          serpantinum.nixosModules.default
          ({ pkgs, config, ... }: {
            nixpkgs.config.allowUnfree = true;
            # Keep the NixOS userland on the generic x86_64-linux baseline so
            # ordinary system packages can use standard x86-64 binary substitutes.
            # The x86-64-v3 target is deliberately limited to the RT-Bore-LTO
            # kernel derivation above; that kernel still requires a v3-capable CPU.
            nixpkgs.hostPlatform = system;
            # Keep CachyOS kernel source/patches and the module set on the exact
            # Nixpkgs revision used by the kernel flake. RT-Bore, RT, and ThinLTO
            # remain enabled; only the kernel CPU baseline is raised.
            nixpkgs.overlays = [ cachyos-kernel.overlays.pinned ];
            # The boot-tested 7.3.7 SCX cpumask-limited kernel is the primary
            # daily/default entry. Keep its existing derivation identity intact.
            boot.kernelPackages = rtBoreLtoV3ScxTestKernelPackagesFor config.kumutuk.host.kernelKcfi;

            # Keep each generation grouped with its own specialisations in systemd-boot.
            # The EAC profile inherits this key so the latest SCX entry stays directly
            # above its matching EAC entry instead of splitting EAC into a separate group.
            boot.loader.systemd-boot.sortKey = "nixos";

            # Keep NixOS responsible for generating all boot entries, then
            # replace the just-installed loader with CachyOS's official signed
            # systemd-boot. This keeps the existing Linux Boot Manager NVRAM
            # path and removable-media fallback path valid without adding a
            # second firmware entry. Keep systemd-boot's retained previous-loader
            # fallback copy intact and sign it with the local DB key below.
            boot.loader.systemd-boot.extraInstallCommands = ''
              set -euo pipefail

              esp="${config.boot.loader.efi.efiSysMountPoint}"
              signed_loader="${cachyosEacSignedBootloader}/systemd-bootx64.efi"
              eac_ca_der="${cachyosEacSigningKey}/cachyos-eac-ca.der"
              eac_ca_pem="$("${pkgs.coreutils}/bin/mktemp")"
              eac_entry_tmp=""
              cleanup_eac_bootstrap() {
                "${pkgs.coreutils}/bin/rm" -f -- "$eac_ca_pem"
                if [[ -n "$eac_entry_tmp" ]]; then
                  "${pkgs.coreutils}/bin/rm" -f -- "$eac_entry_tmp"
                fi
              }
              trap cleanup_eac_bootstrap EXIT

              "${pkgs.openssl}/bin/openssl" x509 -inform DER -in "$eac_ca_der" -out "$eac_ca_pem"
              "${pkgs.sbsigntool}/bin/sbverify" --cert "$eac_ca_pem" "$signed_loader" >/dev/null

              "${pkgs.coreutils}/bin/install" -Dm0644 "$signed_loader" "$esp/EFI/systemd/systemd-bootx64.efi"
              "${pkgs.coreutils}/bin/install" -Dm0644 "$signed_loader" "$esp/EFI/BOOT/BOOTX64.EFI"
              "${pkgs.sbsigntool}/bin/sbverify" --cert "$eac_ca_pem" "$esp/EFI/systemd/systemd-bootx64.efi" >/dev/null
              "${pkgs.sbsigntool}/bin/sbverify" --cert "$eac_ca_pem" "$esp/EFI/BOOT/BOOTX64.EFI" >/dev/null

              db_key="/var/lib/sbctl/keys/db/db.key"
              db_cert="/var/lib/sbctl/keys/db/db.pem"
              if [[ ! -s "$db_key" || ! -s "$db_cert" ]]; then
                echo "WARNING: CachyOS-signed systemd-boot is installed, but sbctl DB keys are missing; the daily UKI remains unsigned and the EAC direct-boot artifacts are not installed, and a retained previous-loader fallback is not locally signed. Keep Secure Boot disabled until keys are enrolled and a rebuild signs the boot paths." >&2
                exit 0
              fi

              # bootctl may retain the previously installed loader as a separate
              # recovery copy. Preserve that binary; sign it with the local DB
              # key unless it already carries a trusted CachyOS or local signature.
              fallback_loader="$esp/EFI/systemd/systemd-boot-fallbackx64.efi"
              if [[ -f "$fallback_loader" ]]; then
                if "${pkgs.sbsigntool}/bin/sbverify" --cert "$eac_ca_pem" "$fallback_loader" >/dev/null 2>&1; then
                  echo "Keeping CachyOS EAC signature on systemd-boot fallback: $fallback_loader"
                elif "${pkgs.sbsigntool}/bin/sbverify" --cert "$db_cert" "$fallback_loader" >/dev/null 2>&1; then
                  echo "Keeping local DB signature on systemd-boot fallback: $fallback_loader"
                else
                  "${pkgs.sbctl}/bin/sbctl" sign "$fallback_loader"
                  "${pkgs.sbsigntool}/bin/sbverify" --cert "$db_cert" "$fallback_loader" >/dev/null
                  echo "Signed retained systemd-boot fallback with local DB key: $fallback_loader"
                fi
              fi

              # Build the daily UKI and EAC direct-boot artifacts only after the
              # system generation already exists. The EAC kernel must be loaded as
              # its original CachyOS-signed PE image; wrapping it in a local-DB UKI
              # changes the signing chain EAC checks. Build the EAC toplevel here
              # at runtime to avoid a toplevel -> UKI -> toplevel derivation cycle.
              nix_bin="${config.nix.package}/bin/nix"
              flake_source="${self.outPath}"
              daily_uki_store="$("$nix_bin" build --no-link --no-update-lock-file --print-out-paths \
                "$flake_source#nixosConfigurations.nixos.config.system.build.uki")"
              eac_toplevel_store="$("$nix_bin" build --no-link --no-update-lock-file --print-out-paths \
                "$flake_source#nixosConfigurations.nixos.config.specialisation.\"eac-cachyos-signed\".configuration.system.build.toplevel")"

              daily_uki_source="$daily_uki_store/${config.system.boot.loader.ukiFile}"
              eac_kernel_source="$eac_toplevel_store/kernel"
              eac_initrd_source="$eac_toplevel_store/initrd"
              eac_kernel_params="$("${pkgs.coreutils}/bin/cat" "$eac_toplevel_store/kernel-params")"
              daily_uki_name="nixos-cachyos-scx-test-${config.boot.kernelPackages.kernel.version}.efi"
              eac_kernel_name="nixos-cachyos-eac-${cachyosEacVersion}-vmlinuz"
              eac_initrd_name="nixos-cachyos-eac-${cachyosEacVersion}-initrd"
              daily_uki_target="$esp/EFI/Linux/$daily_uki_name"
              eac_kernel_target="$esp/EFI/Linux/$eac_kernel_name"
              eac_initrd_target="$esp/EFI/Linux/$eac_initrd_name"
              eac_entry_target="$esp/loader/entries/nixos-cachyos-eac.conf"

              for required_file in "$daily_uki_source" "$eac_kernel_source" "$eac_initrd_source" "$eac_toplevel_store/kernel-params"; do
                if [[ ! -s "$required_file" ]]; then
                  echo "ERROR: expected daily UKI or EAC direct-boot artifact is missing: $required_file" >&2
                  exit 1
                fi
              done

              # The ESP is unencrypted. Never copy an initrd containing configured
              # secrets onto it; the specialisation also asserts boot.initrd.secrets is empty.
              if [[ -e "$eac_toplevel_store/append-initrd-secrets" ]]; then
                echo "ERROR: EAC initrd has appended secrets and cannot be copied to the unencrypted ESP." >&2
                exit 1
              fi

              # The vendor kernel must carry exactly one signature from the
              # CachyOS EAC CA. Never sign this image with the local sbctl DB key.
              eac_signature_listing="$("${pkgs.sbsigntool}/bin/sbverify" --list "$eac_kernel_source" 2>&1)"
              eac_signature_count="$(printf '%s\n' "$eac_signature_listing" | "${pkgs.gnugrep}/bin/grep" -c '^signature [0-9]' || true)"
              if [[ "$eac_signature_count" != "1" ]]; then
                echo "ERROR: expected exactly one CachyOS signature on the EAC kernel; found $eac_signature_count." >&2
                printf '%s\n' "$eac_signature_listing" >&2
                exit 1
              fi
              "${pkgs.sbsigntool}/bin/sbverify" --cert "$eac_ca_pem" "$eac_kernel_source" >/dev/null

              if [[ ! " $eac_kernel_params " =~ [[:space:]]root=[^[:space:]]+ ]]; then
                echo "ERROR: EAC kernel parameters do not contain a root= option." >&2
                exit 1
              fi
              for required_option in \
                "lockdown=integrity" \
                "lsm=landlock,lockdown,yama,integrity,bpf" \
                "iommu.passthrough=0" \
                "intel_iommu=on" \
                "module.sig_enforce=1" \
                "sysctl.kernel.kexec_load_disabled=1"; do
                case " $eac_kernel_params " in
                  *" $required_option "*) ;;
                  *)
                    echo "ERROR: EAC kernel parameters are missing required option: $required_option" >&2
                    exit 1
                    ;;
                esac
              done

              "${pkgs.coreutils}/bin/install" -Dm0644 "$daily_uki_source" "$daily_uki_target"
              "${pkgs.coreutils}/bin/install" -Dm0644 "$eac_kernel_source" "$eac_kernel_target"
              "${pkgs.coreutils}/bin/install" -Dm0644 "$eac_initrd_source" "$eac_initrd_target"

              # Sign only the daily SCX UKI with the local Database Key.
              "${pkgs.sbctl}/bin/sbctl" sign --save "$daily_uki_target"
              "${pkgs.sbsigntool}/bin/sbverify" --cert "$db_cert" "$daily_uki_target" >/dev/null

              # Verify the copied EAC kernel retains exactly one vendor signature.
              "${pkgs.sbsigntool}/bin/sbverify" --cert "$eac_ca_pem" "$eac_kernel_target" >/dev/null
              copied_signature_count="$("${pkgs.sbsigntool}/bin/sbverify" --list "$eac_kernel_target" 2>&1 | "${pkgs.gnugrep}/bin/grep" -c '^signature [0-9]' || true)"
              if [[ "$copied_signature_count" != "1" ]]; then
                echo "ERROR: copied EAC kernel no longer has exactly one signature." >&2
                exit 1
              fi

              # Write a Type #1 entry that directly loads the signed EAC kernel,
              # its matching NixOS initrd, and this specialisation's /init.
              "${pkgs.coreutils}/bin/install" -d -m 0755 "$esp/loader/entries"
              eac_entry_tmp="$("${pkgs.coreutils}/bin/mktemp" "$esp/loader/entries/.nixos-cachyos-eac.conf.XXXXXX")"
              printf 'title NixOS CachyOS EAC (%s)\nlinux /EFI/Linux/%s\ninitrd /EFI/Linux/%s\noptions init=%s/init %s\n' \
                "${cachyosEacVersion}" "$eac_kernel_name" "$eac_initrd_name" "$eac_toplevel_store" "$eac_kernel_params" \
                > "$eac_entry_tmp"
              if [[ ! -s "$eac_entry_tmp" ]] \
                || ! "${pkgs.gnugrep}/bin/grep" -Fqx "linux /EFI/Linux/$eac_kernel_name" "$eac_entry_tmp" \
                || ! "${pkgs.gnugrep}/bin/grep" -Fqx "initrd /EFI/Linux/$eac_initrd_name" "$eac_entry_tmp" \
                || ! "${pkgs.gnugrep}/bin/grep" -Fq "iommu.passthrough=0" "$eac_entry_tmp" \
                || ! "${pkgs.gnugrep}/bin/grep" -Fq intel_iommu=on "$eac_entry_tmp"; then
                echo "ERROR: EAC Type #1 entry failed validation; preserving the previous EAC UKI and entry." >&2
                exit 1
              fi
              "${pkgs.coreutils}/bin/mv" -f -- "$eac_entry_tmp" "$eac_entry_target"
              eac_entry_tmp=""
              # The old local-DB-signed EAC UKI is invalid for the direct-kernel
              # setup. Untrack it before removing it, but only after the replacement
              # kernel, initrd, and entry have all passed verification.
              while IFS= read -r tracked_file; do
                if [[ "$tracked_file" == "$esp"/EFI/Linux/nixos-cachyos-eac-*.efi ]]; then
                  "${pkgs.sbctl}/bin/sbctl" remove-file "$tracked_file"
                fi
              done < <("${pkgs.sbctl}/bin/sbctl" list-files)
              for obsolete_eac_uki in "$esp"/EFI/Linux/nixos-cachyos-eac-*.efi; do
                [[ -f "$obsolete_eac_uki" ]] || continue
                "${pkgs.coreutils}/bin/rm" -f -- "$obsolete_eac_uki"
              done

              # Prune only stale direct-boot kernel/initrd copies owned by this integration.
              for obsolete_eac_file in \
                "$esp"/EFI/Linux/nixos-cachyos-eac-*-vmlinuz \
                "$esp"/EFI/Linux/nixos-cachyos-eac-*-initrd; do
                [[ -f "$obsolete_eac_file" ]] || continue
                [[ "$obsolete_eac_file" == "$eac_kernel_target" || "$obsolete_eac_file" == "$eac_initrd_target" ]] \
                  || "${pkgs.coreutils}/bin/rm" -f -- "$obsolete_eac_file"
              done
              for obsolete_daily_uki in "$esp"/EFI/Linux/nixos-cachyos-scx-test-*.efi; do
                [[ -f "$obsolete_daily_uki" ]] || continue
                [[ "$obsolete_daily_uki" == "$daily_uki_target" ]] \
                  || "${pkgs.coreutils}/bin/rm" -f -- "$obsolete_daily_uki"
              done

              # Keep the daily SCX UKI as the persistent default on every rebuild.
              "${config.systemd.package}/bin/bootctl" --esp-path="$esp" set-default "$daily_uki_name"
              echo "Set daily SCX UKI as the persistent systemd-boot default: $daily_uki_name"

              for kernel_image in "$esp"/EFI/nixos/*-bzImage.efi; do
                [[ -f "$kernel_image" ]] || continue

                # The official EAC image already carries the CachyOS EAC CA
                # signature. Never append the local sbctl signature to it.
                if "${pkgs.sbsigntool}/bin/sbverify" --cert "$eac_ca_pem" "$kernel_image" >/dev/null 2>&1; then
                  echo "Keeping CachyOS EAC signature: $kernel_image"
                  continue
                fi

                # Old local EAC experiments are not the official EAC binary.
                # Leave them untouched rather than making them look EAC-ready.
                if [[ "$kernel_image" == *-eac-* ]]; then
                  echo "WARNING: leaving legacy EAC kernel unsigned: $kernel_image" >&2
                  continue
                fi

                "${pkgs.sbctl}/bin/sbctl" sign "$kernel_image"
                "${pkgs.sbsigntool}/bin/sbverify" --cert "$db_cert" "$kernel_image" >/dev/null
              done
            '';

            # Publish only the public EAC CA certificate. No private signing
            # key is present in this package, the Nix store, or this repository.
            environment.etc."cachyos-eac/cachyos-eac-ca.der".source =
              "${cachyosEacSigningKey}/cachyos-eac-ca.der";

            # sbctl --custom reads regular certificate files from
            # /var/lib/sbctl/keys/custom/db. Copy only the public CachyOS CA
            # there on every activation; no private signing key is copied.
            system.activationScripts.cachyosEacSbctlCustomCA = {
              deps = [ "etc" ];
              text = ''
                "${pkgs.coreutils}/bin/install" -D -m 0644 \
                  /etc/cachyos-eac/cachyos-eac-ca.der \
                  /var/lib/sbctl/keys/custom/db/cachyos-eac-ca.der
              '';
            };

            environment.systemPackages = with pkgs; [
              efibootmgr
              openssl
              sbctl
              sbsigntool
              tpm2-tools
            ];

            # Use CachyOS's official prebuilt EAC kernel. Its kernel image and
            # in-tree modules are already signed by the CachyOS EAC CA; this is
            # not a local RT-Bore-LTO rebuild or a locally generated signature.
            specialisation."eac-cachyos-signed".configuration =
              { config, lib, ... }:
              {
                assertions = [
                  {
                    assertion = config.boot.initrd.secrets == { };
                    message = "The EAC direct-boot initrd is copied to the unencrypted ESP; boot.initrd.secrets must remain empty.";
                  }
                ];

                # Keep the shared firmware/artifact install hook on the default profile only.
                # The EAC profile must not repeat the hook or reset the daily UKI default
                # when it is selected or activated as a specialisation.
                boot.loader.systemd-boot.extraInstallCommands = lib.mkForce "";
                boot.kernelPackages = lib.mkForce cachyosEacKernelPackages;

                # EAC Linux v2's userspace daemon/socket belongs only to this
                # dedicated signed boot profile, never the daily SCX profile.
                services.easyanticheat-eos.enable = true;

                # The official kernel is a prebuilt signed binary package;
                # do not pass the daily kernel's local BTF workarounds into it.
                boot.kernelPatches = lib.mkForce [ ];

                # EAC's documented command line and LSM order. AppArmor remains
                # enabled in the daily profile, but is excluded from this EAC entry.
                security.apparmor.enable = lib.mkForce false;
                security.lsm = lib.mkForce [
                  "landlock"
                  "lockdown"
                  "yama"
                  "integrity"
                  "bpf"
                ];

                boot.kernelParams = lib.mkAfter [
                  "lockdown=integrity"
                  "lsm=landlock,lockdown,yama,integrity,bpf"
                  "iommu.passthrough=0"
                  "intel_iommu=on"
                  "module.sig_enforce=1"
                  "sysctl.kernel.kexec_load_disabled=1"
                ];
              };
            # Legacy alternative 2 (inactive): historical CachyOS LTS recovery
            # profile. Keep it commented out; it is not a boot entry or build target:
            # specialisation."lts-kernel".configuration =
            #   { lib, ... }:
            #   {
            #     boot.kernelPackages = lib.mkForce (
            #       cachyos-kernel.legacyPackages.${system}.linuxPackages-cachyos-lts
            #     );
            #   };
            # Hyprland, its companion tools, and xdg-desktop-portal-hyprland
            # come from the same nixpkgs revision to keep their ABI consistent.
            # Keep shared system packages declared in configuration.nix only;
            # duplicate declarations here make ownership harder to maintain.
            # home.nix imports serpantinum.homeManagerModules.default through
            # this extraSpecialArgs entry; standalone Home Manager use (no
            # flake in scope) degrades to the previous shell-less setup via
            # the `serpantinum ? null` guard in home.nix.
            home-manager.extraSpecialArgs = {
              inherit serpantinum serpantinumPackage;
            };
          })
          ./hosts/nixos/configuration.nix
        ];
      };

      # Expose the pinned application outputs and the official CachyOS EAC
      # binary artifacts. The EAC kernel/bootloader outputs are downloaded from
      # the locked CachyOS package metadata and retain their upstream signatures.
      packages.${system} = {
        lsfg-vk-v2 = lsfgVkV2Package;
        mako-renderer = makoRendererPackage;
        # Expose the exact 64-bit and 32-bit Mesa packages selected by the
        # NixOS host graphics module. The complete system build also includes
        # both variants because hardware.graphics.enable32Bit is enabled.
        mesa-radv = self.nixosConfigurations.nixos.config.hardware.graphics.package;
        mesa-radv-32 = self.nixosConfigurations.nixos.config.hardware.graphics.package32;
        helium = heliumPackage;
        kernel-manager = kernelManagerPackage;
        # Resolve the package output from the evaluated host configuration itself.
        # This keeps opt-in KCFI and future host kernel options in sync automatically.
        cachyos-main-kernel = self.nixosConfigurations.nixos.config.boot.kernelPackages.kernel;
        cachyos-eac-kernel = cachyosEacPackages.linux-cachyos-eac;
        cachyos-eac-systemd-boot = cachyosEacSignedBootloader;
        cachyos-eac-signing-key = cachyosEacSigningKey;
      };

      # The README uses `nix develop`; expose one flake dev shell rather than a
      # separate legacy channel-based shell.
      devShells.${system}.default = pkgs.mkShell {
        name = "nixos-hyprland-vfio";
        packages = with pkgs; [
          # Use nixfmt; nixfmt-rfc-style is deprecated and aliases this package.
          nixfmt
          python3
          statix
          deadnix
          shellcheck
          # pre-commit runs .pre-commit-config.yaml; its local hooks reuse the
          # tools above from this shell, so no hook downloads its own.
          pre-commit
          nix-output-monitor
          git
          coreutils
          pciutils
          curl
          jq
          libxml2
          lua
        ];
        shellHook = ''
          echo "nixos-hyprland-vfio development shell — nixfmt, Python, statix, and deadnix are available"
        '';
      };
    };
}
