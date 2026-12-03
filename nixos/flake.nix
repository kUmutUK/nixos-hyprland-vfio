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

      # Separate EAC-oriented RT-Bore-LTO profile. MODULE_SIG_ALL signs the
      # built kernel modules with the configured SHA-512 module-signing key.
      # This does not sign the EFI image with an Epic-accepted key or create a
      # Secure Boot/TPM measured-boot chain. Keep signature enforcement off
      # until a controlled trusted-key signing path can load all initrd modules.
      eacKernelStructuredExtraConfig = with cachyosPkgs.lib.kernel; {
        SECURITY_LOCKDOWN_LSM = yes;
        SECURITY_LOCKDOWN_LSM_EARLY = yes;
        LOCK_DOWN_KERNEL_FORCE_NONE = cachyosPkgs.lib.mkForce yes;
        LOCK_DOWN_KERNEL_FORCE_INTEGRITY = cachyosPkgs.lib.mkForce no;
        LOCK_DOWN_KERNEL_FORCE_CONFIDENTIALITY = no;

        BPF_SYSCALL = yes;
        BPF_LSM = yes;

        MODULE_SIG = yes;
        MODULE_SIG_ALL = yes;
        MODULE_SIG_FORCE = cachyosPkgs.lib.mkForce no;
        MODULE_SIG_SHA512 = yes;
        MODULE_SIG_HASH = freeform "sha512";
        INTEGRITY_MACHINE_KEYRING = cachyosPkgs.lib.mkForce no;
        SECONDARY_TRUSTED_KEYRING = yes;
        SECONDARY_TRUSTED_KEYRING_SIGNED_BY_BUILTIN = yes;

        HIBERNATION = no;
        ACPI_TABLE_UPGRADE = no;
        IOMMU_DEFAULT_PASSTHROUGH = no;
        PCI_ACS_OVERRIDE = no;

        LOCALVERSION = freeform "-cachyos-lto-eac";
      };
      rtBoreLtoV3EacKernelFor =
        kcfi:
        let
          baseKernel = cachyos-kernel.legacyPackages.${system}.linux-cachyos-rt-bore-lto;
        in
        baseKernel.override {
          pname = "linux-cachyos-rt-bore-lto-eac";
          modDirVersion = "${baseKernel.version}-cachyos-lto-eac";
          processorOpt = "x86_64-v3";
          bbr3 = true;
          inherit kcfi;
          structuredExtraConfig = eacKernelStructuredExtraConfig;
        };
      rtBoreLtoV3EacKernelPackagesFor =
        kcfi:
        cachyosKernelHelpers.kernelModuleLLVMOverride (
          cachyosPkgs.linuxKernel.packagesFor (rtBoreLtoV3EacKernelFor kcfi)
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

            # EAC remains a separate, explicitly selectable systemd-boot entry.
            # The primary kernel above stays available as the recovery fallback.
            specialisation."eac-rt-bore-lto".configuration =
              { config, lib, ... }:
              {
                boot.kernelPackages = lib.mkForce (rtBoreLtoV3EacKernelPackagesFor config.kumutuk.host.kernelKcfi);

                # Preserve AppArmor, keep lockdown available (not enforced), and keep BPF last.
                security.lsm = lib.mkForce [
                  "landlock"
                  "lockdown"
                  "yama"
                  "integrity"
                  "apparmor"
                  "bpf"
                ];

                boot.kernelParams = lib.mkAfter [
                  "iommu.passthrough=0"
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

      # Expose the pinned LSFG-VK v2, MAKO Renderer, Helium, and Qt Kernel Manager
      # outputs for CI/contributors.
      packages.${system} = {
        lsfg-vk-v2 = lsfgVkV2Package;
        mako-renderer = makoRendererPackage;
        helium = heliumPackage;
        kernel-manager = kernelManagerPackage;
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
