{ pkgs }:
let
  aarch64 = pkgs.pkgsCross.aarch64-multiplatform;
  arm32 = pkgs.pkgsCross.armv5tel-multiplatform;
in
pkgs.runCommand "courbet-hmos-cross-tool-aliases" { } ''
  mkdir -p "$out/bin"
  link_tools() {
    source_dir="$1"
    source_prefix="$2"
    target_prefix="$3"
    for tool in "$source_dir"/bin/"$source_prefix"*; do
      [ -x "$tool" ] || continue
      filename="''${tool##*/}"
      suffix="''${filename#"$source_prefix"}"
      target="$out/bin/$target_prefix$suffix"
      if [ ! -e "$target" ]; then ln -s "$tool" "$target"; fi
    done
  }
  link_tools "${aarch64.binutils}" "aarch64-unknown-linux-gnu-" "aarch64-linux-gnu-"
  link_tools "${aarch64.stdenv.cc}" "aarch64-unknown-linux-gnu-" "aarch64-linux-gnu-"
  link_tools "${arm32.binutils}" "armv5tel-unknown-linux-gnueabi-" "arm-linux-gnueabi-"
  link_tools "${arm32.stdenv.cc}" "armv5tel-unknown-linux-gnueabi-" "arm-linux-gnueabi-"
'';