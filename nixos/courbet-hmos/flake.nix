{
  description = "Pinned NixOS build environment for the experimental HarmonyOS 5 Courbet port";
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      system = "x86_64-linux";
      pkgs = import nixpkgs { inherit system; };
      crossTools = import ./cross-tools.nix { inherit pkgs; };
      aarch64 = pkgs.pkgsCross.aarch64-multiplatform;
      arm32 = pkgs.pkgsCross.armv5tel-multiplatform;
      pythonEnv = pkgs.python3.withPackages (ps: with ps; [ brotli mako pyyaml ]);

      doctor = pkgs.writeShellApplication {
        name = "courbet-hmos-doctor";
        runtimeInputs = [ pythonEnv ];
        text = ''
          exec ${pythonEnv}/bin/python3 ${./doctor.py} "$@"
        '';
      };

      fetchSources = pkgs.writeShellApplication {
        name = "courbet-hmos-fetch-sources";
        runtimeInputs = [ pythonEnv pkgs.git ];
        text = ''
          exec ${pythonEnv}/bin/python3 ${./fetch_sources.py} --lock ${./sources.lock.json} "$@"
        '';
      };

      environmentCheck = pkgs.runCommand "courbet-hmos-environment-check" {
        nativeBuildInputs = [ pythonEnv ];
      } ''
        python3 ${./tests/test_environment.py} --root ${./.}
        touch "$out"
      '';
    in
    {
      packages.${system} = { inherit crossTools doctor fetchSources; };
      apps.${system} = {
        doctor = { type = "app"; program = "${doctor}/bin/courbet-hmos-doctor"; };
        fetch-sources = { type = "app"; program = "${fetchSources}/bin/courbet-hmos-fetch-sources"; };
      };
      checks.${system}.environment = environmentCheck;

      devShells.${system}.default = pkgs.mkShell {
        packages = with pkgs; [
          android-tools bc binutils bison brotli bzip2 clang cmake coreutils cpio curl dtc
          e2fsprogs elfutils file findutils flex git gnumake gnugrep gnused gperf gmp jq
          lld llvm lz4 libmpc libxml2 meson ncurses ninja openssl pahole patch perl pkg-config
          protobuf rsync unzip util-linux which xz zip zlib zstd
        ] ++ [
          pythonEnv crossTools doctor fetchSources
          aarch64.binutils aarch64.stdenv.cc
          arm32.binutils arm32.stdenv.cc
        ];

        shellHook = ''
          export COURBET_HMOS_REPO_ROOT="''${COURBET_HMOS_REPO_ROOT:-$PWD}"
          export COURBET_HMOS_SOURCES="''${COURBET_HMOS_SOURCES:-$HOME/src/courbet-hmos}"
          export COURBET_HMOS_SOURCE="''${COURBET_HMOS_SOURCE:-$COURBET_HMOS_SOURCES/hmos-courbet}"
          export COURBET_HMOS_REFERENCE="''${COURBET_HMOS_REFERENCE:-$COURBET_HMOS_SOURCES/hmos2sweet}"
          export COURBET_HMOS_MAINLINE="''${COURBET_HMOS_MAINLINE:-$COURBET_HMOS_SOURCES/mainline-courbet}"

          export COURBET_HMOS_WORK="''${COURBET_HMOS_WORK:-''${XDG_CACHE_HOME:-$HOME/.cache}/courbet-hmos}"
          export WORK="''${WORK:-$COURBET_HMOS_WORK/work}"
          export OH_SRC="''${OH_SRC:-$WORK/openharmony}"
          export SYSROOT="''${SYSROOT:-$WORK/sysroot}"
          export MESA_SRC="''${MESA_SRC:-$WORK/mesa}"
          export SWEET_KERNEL="''${SWEET_KERNEL:-$WORK/android_kernel_xiaomi_sm6150}"
          export COURBET_HMOS_OUT="''${COURBET_HMOS_OUT:-$COURBET_HMOS_WORK/out}"

          export CROSS_COMPILE="aarch64-linux-gnu-"
          export CROSS_COMPILE_ARM32="arm-linux-gnueabi-"
          export CLANG_TRIPLE="aarch64-linux-gnu-"
          export LLVM="1"
          export LLVM_IAS="1"
          export COURBET_HMOS_DEVICE="courbet"
          export COURBET_HMOS_KERNEL_STATUS="sweet-base-needs-courbet-port"
          export PATH="${crossTools}/bin:$PATH"

          mkdir -p "$WORK" "$COURBET_HMOS_OUT" "''${TMPDIR:-$COURBET_HMOS_WORK/tmp}"
          echo "Courbet HarmonyOS build shell"
          echo "  source: $COURBET_HMOS_SOURCE"
          echo "  work:   $WORK"
          echo "  target: $COURBET_HMOS_DEVICE (ARM64)"
          echo "  note:   upstream Sweet kernel build is not a Courbet kernel target"
        '';
      };
    };
}