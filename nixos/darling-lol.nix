# Optional launcher for the experimental Darling-LoL project.
#
# The upstream flake builds its mutable Darling runtime in the user's workspace;
# this wrapper only pins and starts that upstream launcher. Nothing is launched
# or installed unless this option is explicitly enabled.
{ config, lib, pkgs, ... }:

let
  cfg = config.programs.darling-lol;
  upstreamRevision = "152173b2992e301e2a6b6242b47bfa79ae775f10";

  darlingLolLauncher = pkgs.writeShellApplication {
    name = "darling-lol";
    runtimeInputs = [ pkgs.nix ];
    text = ''
      exec nix run --no-write-lock-file \
        "github:lucannez64/darling-lol/${upstreamRevision}" -- "$@"
    '';
  };
in
{
  options.programs.darling-lol.enable = lib.mkEnableOption
    "the experimental Darling-LoL macOS compatibility launcher";

  config = lib.mkIf cfg.enable {
    environment.systemPackages = [ darlingLolLauncher ];

    # Darling uses rootless user namespaces with a subordinate UID/GID range.
    # Keep this host-side prerequisite opt-in with the launcher itself.
    users.users.localhost.autoSubUidGidRange = true;
  };
}
