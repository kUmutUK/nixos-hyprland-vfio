{
  description = "Isolated Nix build environment for HarmonyOS on Xiaomi Mi 11 Lite 4G (courbet)";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
      forAllSystems = nixpkgs.lib.genAttrs systems;
    in {
      devShells = forAllSystems (system:
        let
          pkgs = import nixpkgs { inherit system; };
          python = pkgs.python3.withPackages (ps: with ps; [
            brotli
            requests
            pyyaml
          ]);
        in {
          default = pkgs.mkShell {
            name = "courbet-harmonyos-build";

            packages = with pkgs; [
              git
              curl
              wget
              unzip
              zip
              xz
              zstd
              file
              jq
              rsync
              gnumake
              cmake
              meson
              ninja
              pkg-config
              python
              e2fsprogs
              erofs-utils
              android-tools
              dtc
              cpio
              findutils
              coreutils
              gawk
              gnused
              gnugrep
              gnutar
              perl
              bc
              bison
              flex
              openssl
              libelf
              libxml2
              zlib
              expat
              libdrm
              libx11
              libxcb
              libxrandr
              libxshmfence
              wayland
              wayland-protocols
              llvmPackages_20.clang
              llvmPackages_20.lld
              llvmPackages_20.llvm
              llvmPackages_20.bintools
              binutils
              gcc
              pkgsCross.aarch64-multiplatform.stdenv.cc
              pkgsCross.armv7l-hf-multiplatform.stdenv.cc
            ];

            shellHook = ''
              export COURBET_DEVICE="courbet"
              export COURBET_SOC="sm7150"
              export HMOS_WORK="$PWD/build/work"
              export HMOS_OUTPUT="$PWD/out/courbet"
              export LLVM=1
              export LLVM_IAS=1
              export ARCH=arm64
              export PYTHONNOUSERSITE=1
              mkdir -p "$HMOS_WORK" "$HMOS_OUTPUT"
              echo "Courbet HarmonyOS build shell"
              echo "Device: $COURBET_DEVICE / $COURBET_SOC"
              echo "Work:   $HMOS_WORK"
              echo "Output: $HMOS_OUTPUT"
              echo "No phone partitions are accessed by entering this shell."
            '';
          };
        });
    };
}
