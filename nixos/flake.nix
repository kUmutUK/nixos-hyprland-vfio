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
      /*
       * TEMPORARILY DISABLED FOR THE SCX-ONLY HOST REBUILD.
       * Restore this daily/default kernel package set after SCX boot and
       * scheduler validation:
      rtBoreLtoV3KernelPackagesFor =
        kcfi:
        cachyosKernelHelpers.kernelModuleLLVMOverride (
          cachyosPkgs.linuxKernel.packagesFor (rtBoreLtoV3KernelFor kcfi)
        );
      */

      # Diagnostic variant for the sched_ext BPF cpumask allocation failures
      # observed with the reference host's 12 online CPUs and NR_CPUS=8192.
      # The explicit overrides are MAXSMP and NR_CPUS. On x86, MAXSMP also
      # selects CPUMASK_OFFSTACK; disabling it removes that Kconfig selection.
      # Do not enable DEBUG_PER_CPU_MAPS just to expose CPUMASK_OFFSTACK's
      # optional prompt: upstream documents a performance cost for that debug
      # option. RT-Bore, PREEMPT_RT, ThinLTO, BPF, and x86-64-v3 remain unchanged.
      # This is an experiment, not a claimed fix or a validated daily kernel.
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

      /*
       * TEMPORARILY DISABLED FOR THE SCX-ONLY HOST REBUILD.
       * The EAC profile definition is retained here for easy restoration after
       * the SCX test; it is not evaluated or built while this block is commented.
            # Derive the EAC profile from the same pinned RT-Bore-LTO source.
            # Signing credentials and firmware keys are deliberately not stored here.
            eacKernelStructuredExtraConfig = with cachyosPkgs.lib.kernel; {
              SECURITY_LOCKDOWN_LSM = yes;
              SECURITY_LOCKDOWN_LSM_EARLY = yes;
              # Do NOT force lockdown/module-signature enforcement yet. The Nix-built
              # modules are not signed with a key the kernel trusts, so enforcing
              # signatures rejects every initrd module (autofs4: "Key was rejected by
              # service"), the NVMe/LUKS devices never appear, and the host drops to
              # an emergency shell with dead USB input. Enforce only after a
              # controlled signing pipeline exists (docs/EAC-RT-BORE-LTO.md).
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
       */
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
            # TEMPORARY TEST MODE: make SCX cpumask-test the only selected kernel.
            # This changes the default boot entry to the diagnostic SCX kernel.
            # Restore the daily kernel after SCX boot/scheduler validation:
            # boot.kernelPackages = rtBoreLtoV3KernelPackagesFor config.kumutuk.host.kernelKcfi;
            boot.kernelPackages = rtBoreLtoV3ScxTestKernelPackagesFor config.kumutuk.host.kernelKcfi;

            # Keep the daily profile as the default boot entry. The SCX
            # cpumask profile is a separate diagnostic boot entry; it does not
            # change the normal kernel or the independent EAC experiment.
            specialisation."scx-cpumask-test".configuration =
              { config, lib, ... }:
              {
                boot.kernelPackages = lib.mkForce (
                  rtBoreLtoV3ScxTestKernelPackagesFor config.kumutuk.host.kernelKcfi
                );
              };

            /*
             * TEMPORARILY DISABLED FOR THE SCX-ONLY HOST REBUILD.
             * Restore this EAC specialisation after the SCX test is complete:
             * # EAC experiments use a separate, explicitly selectable RT-Bore-LTO profile.
             * specialisation."eac-rt-bore-lto".configuration =
             * { config, lib, ... }:
             * {
             * boot.kernelPackages = lib.mkForce (rtBoreLtoV3EacKernelPackagesFor config.kumutuk.host.kernelKcfi);
             * 
             * # Preserve AppArmor, keep the lockdown LSM available (not enforced), and keep BPF last.
             * security.lsm = lib.mkForce [
             * "landlock"
             * "lockdown"
             * "yama"
             * "integrity"
             * "apparmor"
             * "bpf"
             * ];
             * 
             * boot.kernelParams = lib.mkAfter [
             * "iommu.passthrough=0"
             * "sysctl.kernel.kexec_load_disabled=1"
             * ];
             * };
             */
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
