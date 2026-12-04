{
  config,
  lib,
  pkgs,
  ...
}:

let
  cfg = config.services.easyanticheat-eos;
in
{
  options.services.easyanticheat-eos = {
    enable = lib.mkEnableOption "Epic Online Services Easy Anti-Cheat Linux v2";

    package = lib.mkOption {
      type = lib.types.package;
      default = pkgs.callPackage ./easyanticheat-eos-package.nix { };
      defaultText = lib.literalExpression "pkgs.callPackage ./easyanticheat-eos-package.nix { }";
      description = ''
        Epic's proprietary Easy Anti-Cheat Linux v2 setup/service binary.
        The default package is fetched from Epic's CDN and pinned by hash.
      '';
    };
  };

  config = lib.mkIf cfg.enable {
    # Keep the installer/authorization CLI available in the EAC boot profile.
    # The service itself is socket-activated and does not run continuously.
    environment.systemPackages = [ cfg.package ];

    systemd.sockets.easyanticheat_eos = {
      description = "Easy Anti-Cheat (Epic Online Services) socket";
      documentation = [ "https://easy.ac" ];

      # Epic listens on an abstract AF_UNIX SOCK_SEQPACKET socket.
      # systemd's generic SocketConfig passthrough is used because NixOS does
      # not expose ListenSequentialPacket as a dedicated option.
      socketConfig.ListenSequentialPacket = "@easyanticheat_eos";
      wantedBy = [ "sockets.target" ];
      upheldBy = [ "sockets.target" ];
    };

    systemd.services.easyanticheat_eos = {
      description = "Easy Anti-Cheat (Epic Online Services)";
      documentation = [ "https://easy.ac" ];
      requires = [ "easyanticheat_eos.socket" ];
      startLimitIntervalSec = 10;
      startLimitBurst = 20;
      environment.EAC_MODE_SERVICE = "1";

      # This unit intentionally has no wantedBy: a protected game connecting
      # to the abstract socket is the only trigger that starts the daemon.
      serviceConfig = {
        ExecStart = lib.getExe cfg.package;
        Type = "notify";
        NotifyAccess = "main";
        NonBlocking = true;
        TimeoutStartSec = 10;
        StateDirectory = "easyanticheat_eos";
      };
    };
  };
}
