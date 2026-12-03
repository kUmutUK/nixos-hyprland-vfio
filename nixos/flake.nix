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
      # The upstream release input still has EAC 7.3.5-2 metadata, but that
      # archive has rolled off the live repository mirrors. Keep the package
      # factory and flake.lock pinned; override only the EAC kernel and headers
      # metadata to the currently published official 7.3.7-2 signed packages.
      # Both manual workflows verify the CachyOS PGP signatures before accepting
      # these exact SHA-256 pins. The daily SCX kernel is untouched.
      cachyosEacVersion = "7.3.7-2";
      cachyosEacKernelHash = "sha256-F0tSYYjsobYz0JxiVoXHLpS7inQElZCSAFJGyK2CUT8=";
      cachyosEacHeadersHash = "sha256-KTaJTo9D6PPK6Am0BeDYnh1IfO2i34+rwHSuJUw6U4I=";
      cachyosEacUpstreamRepo = "https://mirror.cachyos.org/repo/x86_64/cachyos/";
      cachyosEacMirrorRepo = "https://cdn77.cachyos.org/repo/x86_64/cachyos/";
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
                url = "${cachyosEacUpstreamRepo}linux-cachyos-eac-${cachyosEacVersion}-x86_64.pkg.tar.zst";
                hash = cachyosEacKernelHash;
              };
              "linux-cachyos-eac-headers" = sourceVersions."linux-cachyos-eac-headers" // {
                version = cachyosEacVersion;
                url = "${cachyosEacUpstreamRepo}linux-cachyos-eac-headers-${cachyosEacVersion}-x86_64.pkg.tar.zst";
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
            mirroredArgs =
              if cachyosPkgs.lib.hasPrefix cachyosEacUpstreamRepo args.url then
                args
                // {
                  url = cachyosEacMirrorRepo + (cachyosPkgs.lib.removePrefix cachyosEacUpstreamRepo args.url);
                }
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

            # Keep the CachyOS-signed systemd-boot binary alongside NixOS's
            # normal loader. A separate UEFI NVRAM entry can launch this copy
            # for the official EAC specialisation without replacing the daily
            # boot manager or changing the normal kernel selection.
            boot.loader.systemd-boot.extraFiles."EFI/cachyos-eac/systemd-bootx64.efi" =
              "${cachyosEacSignedBootloader}/systemd-bootx64.efi";

            # Publish only the public EAC CA certificate. No private signing
            # key is present in this package, the Nix store, or this repository.
            environment.etc."cachyos-eac/cachyos-eac-ca.der".source =
              "${cachyosEacSigningKey}/cachyos-eac-ca.der";

            environment.systemPackages = with pkgs; [
              efibootmgr
              openssl
              sbctl
              sbsigntools
              tpm2-tools
            ];

            # Use CachyOS's official prebuilt EAC kernel. Its kernel image and
            # in-tree modules are already signed by the CachyOS EAC CA; this is
            # not a local RT-Bore-LTO rebuild or a locally generated signature.
            specialisation."eac-cachyos-signed".configuration =
              { lib, ... }:
              {
                boot.kernelPackages = lib.mkForce cachyosEacKernelPackages;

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
            home-manager.extraSpecialArgs = { inherit serpantinum; };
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
        helium = heliumPackage;
        kernel-manager = kernelManagerPackage;
        # The host's current kernelKcfi default is false. The publisher additionally
        # compares this derivation with the evaluated NixOS-selected kernel before pushing.
        # Keep the alias on the same RT-Bore-LTO package factory as the daily profile.
        cachyos-main-kernel = (rtBoreLtoV3ScxTestKernelPackagesFor false).kernel;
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
