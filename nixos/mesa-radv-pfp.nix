# Mesa 26.3.1 with the target-host RADV PFP_SYNC_ME restoration.
#
# Keep Nixpkgs' complete Mesa feature set (Gallium/OpenGL/EGL/GBM and the
# other packaged components) while applying the same RADV source change used
# by the local RADV-PFP build. The local build disabled those other components,
# which is appropriate for an isolated ICD experiment but not for replacing
# the host's complete system graphics package.
{ pkgs }:

let
  mesaSource = pkgs.fetchurl {
    url = "https://archive.mesa3d.org/mesa-26.3.1.tar.xz";
    # SHA-256 of the exact archive used by ~/radv-pfp.
    hash = "sha256-Tk5Djqx7hAqTg5iMu3wI2tgEHaVEuTGfwm0xn6c0iWE=";
  };

  # The normal repository checkout keeps build helpers at the repository root.
  # install.sh stages that same scripts/ directory inside the standalone Flake
  # root, so prefer the deployed copy and fall back to the checkout layout.
  patchScript =
    if builtins.pathExists ./scripts/apply-radv-pfp.py then
      ./scripts/apply-radv-pfp.py
    else
      ../scripts/apply-radv-pfp.py;

  patchMesa =
    mesa:
    mesa.overrideAttrs (previousAttrs: {
      version = "26.3.1-radv-pfp";
      src = mesaSource;

      # Run after Nixpkgs' own source patches. The helper validates the target
      # function is unique and refuses missing or already-patched source trees.
      postPatch =
        (previousAttrs.postPatch or "")
        + "\n"
        + ''
          ${pkgs.python3}/bin/python3 ${patchScript}
        '';
    });
in
{
  mesa64 = patchMesa pkgs.mesa;
  mesa32 = patchMesa pkgs.pkgsi686Linux.mesa;
}
