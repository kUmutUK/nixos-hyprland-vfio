# Serpantinum desktop shell integration

[Serpantinum](https://github.com/ilyamiro/serpantinum) is a Quickshell-based
desktop shell for Wayland compositors (bar, notification daemon, app launcher,
clipboard history overlay, system panel, wallpaper picker, optional dock,
PipeWire audio engine, and a gamma/blue-light daemon). This configuration
imports it as a Flake input and runs it as the Hyprland shell, replacing the
previous Waybar + Dunst + Rofi + `nm-applet` session stack.

Upstream documentation: [serpantinum.dev](https://serpantinum.dev) —
installation and Nix module reference, the
[Hyprland compositor guide](https://serpantinum.dev/configure/compositors/hyprland),
and the settings reference. Upstream is licensed AGPL-3.0; this repository
only consumes it as a pinned input and remains under its own license.

## Current locked input snapshot

The 6 December 2026 `nixos/flake.lock` snapshot pins Serpantinum **2.7.2** to source
`2ae7ec9600a9851877e368d35cdb145ec7a028f2`. Its nested Nixpkgs input is
`c555305170f8bdcc9d420912c04cdf3d6d61d08c`, with Ski at `13cf910797e87808fd418999db91c0a1dbae99b0` and shell
wallpapers at `6c9517d02470623fa98c742bfd9d3a305a24ecc1`. These are independent locked inputs;
the shell intentionally does not follow the root system Nixpkgs input node.
Serpantinum's nested Nixpkgs currently resolves to the same revision string as
root Nixpkgs, but the two remain separately owned lock nodes. The revisions above
are sourced from the named `serpantinum` node and its inputs in
`nixos/flake.lock`. The source commit includes upstream's 12-hour datetime-format fix; the package version remains 2.7.2.

### Pinned Gamma 0.7.1 vendor hash

The locked Serpantinum 2.7.2 source uses the upstream Gamma 0.7.1 package
expression. Its upstream source hash remains unchanged, but the recorded Cargo
vendor hash no longer matches the vendor set reproduced by Nix. The reference
build reported the calculated hash
`sha256-Pm/Y38SiYvKLRLNJkzmhPFvm+zlK0uRZMvxG+nSIIOs=`, replacing the stale upstream cargo hash
`sha256-3UeKkkzuINTKjvASjxc2BvKnLcHosFryO/N81pNl+ic=`.

The root flake overrides only `cargoHash` on the upstream
`serpantinum-gamma` derivation, then injects that corrected derivation into
the upstream Serpantinum package. The Gamma version (`0.7.1`), source revision,
source hash, Serpantinum source pin, and its nested Nixpkgs/Ski/wallpaper pins
remain unchanged. Home Manager receives this package explicitly; standalone
Home Manager without the flake continues to use the upstream module default.

## What changed and what did not

| Session component | Before | Now |
|---|---|---|
| Bar | Waybar (autostart from `hyprland.lua`) | Serpantinum bar (`systemd --user` service) |
| Notifications | Dunst (autostart) | Serpantinum notification daemon; `notify-send` callers (`gamemode-notify`, translate scripts, mpvpaper watchdog) keep working unmodified |
| App launcher | Rofi (`SUPER+A`) | Serpantinum launcher overlay |
| Clipboard picker | Rofi + cliphist (`SUPER+B`) | Serpantinum clipboard overlay, same cliphist history |
| Network tray | `nm-applet` (autostart) | Serpantinum bar `wifi` module + network panel |
| Volume keys | `wpctl` binds | `serpantinum volume …` CLI (drives the same PipeWire defaults, keeps the bar in sync) |
| Lock screen | Hyprlock | **Unchanged** — Hyprlock stays the lock authority |
| Idle handling | hypridle | **Unchanged** — hypridle stays the single idle authority; the shell's own idle scheduler is disabled to avoid double lock/dpms/suspend |
| Live wallpaper | mpvpaper + watchdog | mpvpaper owns the video layer on Wayland layer-shell `bottom`, above Serpantinum's `background` wallpaper surface; the shell picker manages still images and Matugen theming |
| Scratchpads | Pyprland | **Unchanged** |
| Screenshots | `grim`/`slurp`/`satty` binds | **Unchanged**; bare `Print` additionally opens the Serpantinum screenshot editor |
| Waybar AMD-GPU telemetry | Waybar custom module | Not carried into the bar (the sysmon module covers cpu/ram/temp); the script, `scripts/waybar-amdgpu.sh`, its tests, and manual Waybar fallback all remain |
| System-panel power actions | `wlogout` button in Waybar | Serpantinum system panel (`SUPER+I`); `wlogout` stays installed |

Waybar, Rofi, Dunst, and `wlogout` remain installed in the system profile on
purpose. They are simply no longer autostarted, so they act as a manual
fallback session: in a terminal run `waybar`, `dunst`, and `rofi -show drun`
to get the previous stack back for comparison or recovery.

## How it is wired

- `nixos/flake.nix`: `serpantinum.url = "github:ilyamiro/serpantinum"` (its
  own Nixpkgs pin is intentionally **not** followed; the shell builds against
  the Quickshell/Qt revision upstream tests). `serpantinum.nixosModules.default`
  is added to `nixosSystem.modules`, and the input is passed to `home.nix`
  through `home-manager.extraSpecialArgs`.
- `nixos/hosts/nixos/configuration.nix`: `programs.serpantinum.enable = true;`
  — system prerequisites only (the PAM service for the shell's own lock
  screen, Ski as the default file manager, and `mkDefault` fallbacks for
  NetworkManager, Bluetooth, i2c, PipeWire, rtkit, power-profiles-daemon, and
  `nerd-fonts.iosevka`). Every existing explicit setting in this repository
  wins over the module's `mkDefault` values.
- `nixos/hosts/nixos/home.nix`: imports `serpantinum.homeManagerModules.default`
  and configures `programs.serpantinum` — `systemd.enable = true` runs
  `serpantinumd start` as a user service bound to `graphical-session.target`
  (uwsm brings the target up), so the shell restarts on failure and stops with
  the session instead of being an unmanaged `exec-once`. The same target also
  automatically starts `hyprpolkitagent.service`; the Hyprland startup callback
  imports the live Wayland/D-Bus environment and restarts the agent to avoid
  an authentication-dialog startup race.
- Serpantinum's `NotificationServer` owns the standard
  `org.freedesktop.Notifications` D-Bus service. `notify-send` callers use that
  protocol; scripts dismiss notifications with `CloseNotification` and the
  actual server-returned ID instead of Dunst-only dismissal commands.
- Wallpaper layer ordering: Serpantinum's `WallpaperEngine.qml` uses `WlrLayer.Background`; the live `mpvpaper` service is explicitly assigned layer-shell `bottom` (one level above `background`, still below normal windows). This avoids startup-order-dependent occlusion between the two wallpaper surfaces. The Brave/Helium/GameMode watchdog and mpvpaper auto-pause behavior are unchanged.
- `hyprland.lua` (generated from `home.nix`): the autostart block no longer
  execs `waybar`, `dunst`, or `nm-applet`; the `wl-paste --watch cliphist store`
  watcher became the dual text/image watchers Serpantinum itself deploys.

A standalone `home-manager switch` (no NixOS Flake in scope) keeps working:
`serpantinum` stays `null`, the module is not imported, and the previous
Waybar/Dunst session can be started manually from the still-installed
packages.

## Keybind map

Existing window/focus/resize/scratchpad binds are unchanged apart from the window-cycle shortcut, now using conventional Alt+Tab. Changed or new:

| Shortcut | Action | Note |
|---|---|---|
| `SUPER+A` | Launcher overlay | previously Rofi `drun` |
| `SUPER+B` | Clipboard overlay | previously the Rofi cliphist picker; same `cliphist` history |
| `SUPER+M` / `N` / `W` | Music / network / wallpaper overlays | new |
| `SUPER+O` / `I` / `U` / `T` | Calendar / system panel / volume slider / settings overlay | new |
| `SUPER+SHIFT+B` | Bar autohide | new |
| `ALT+Tab` / `ALT+SHIFT+Tab` | Cycle open windows forward / backward on the focused workspace | replaces the previous `SUPER+Tab` pair |
| `Print` | Screenshot region into the shell's editor | new; `SUPER+P`/`SUPER+SHIFT+P` (grim/satty) unchanged |
| `SUPER+1…0` | `serpantinum msg workspace N` | routed through the shell so bar indicators update immediately |
| `SUPER+SHIFT+1…0` | Silent window move to workspace | kept as the previous `follow = false` dispatch; upstream's `msg workspace N move` maps to `movetoworkspace`, which would pull focus along |
| `XF86Audio*` | `serpantinum volume …` CLI | same PipeWire sinks the `wpctl` binds used |

Upstream's default overlay binds (`SUPER+C/D/V/H/B/F…`) collide with this
configuration's terminal, float, focus, and scratchpad binds, so the overlays
were re-mapped onto free keys as listed above.

## Settings model

`programs.serpantinum.settings` mirrors the shell's `settings.json` one to
one; only entries that differ from upstream defaults are declared in
`home.nix`:

- `general.language = "tr"` — the shell ships a full Turkish translation
  (`assets/languages/tr.json`). This is a shell UI preference and is
  independent of the repository's English-language documentation.
- `general.location` — Istanbul coordinates, mirroring the (currently
  disabled) `services.wlsunset` values, used by the weather module.
- `bar.modules` — mirrors the reference desktop layout from the 2026-11-28
  recording: launcher menu button + media (MPRIS) left, the tappable
  workspace pills centered, clock + weather, tray with kb/wifi/vol, and
  sysmon right. The pills are clickable (Serpantinum's `PillsFace` calls
  `focusWorkspace`), matching the reference's click-to-switch indicators.
- `theme.fontFamily = "JetBrainsMono Nerd Font"` and `matugen = true` —
  keeps the font used by Kitty/GTK/Rofi and enables Material You color
  generation from the current wallpaper (same idea as the manual `wal -i`
  pywal workflow, which also remains available).
- `notifications.dnd = false` — Dunst showed every notification; the
  upstream template's do-not-disturb default is rejected.
- `idle.enabled = false` — hypridle remains authoritative (see the table).
- `dock.enabled = false` — the dock starts off; enable it from the shell's
  settings UI or here after checking it against the gaming window rules.

The Home Manager module only writes `~/.config/serpantinum/settings.json` on
first activation (it never overwrites an existing file), and the declared
Nix settings are layered on top of upstream's bundled defaults. Editing
settings from the shell's own UI therefore works and is not fought by
rebuilds; to pin a value permanently, promote it into
`programs.serpantinum.settings` in `home.nix` and remove the generated file.

## Updating and pinning

The lock pins a single commit of `serpantinum` plus its nested inputs
(its own `nixpkgs`, `Ski`, and `shell-wallpapers`). Update deliberately:

```bash
cd nixos
nix flake update serpantinum
nix flake check --no-build
sudo nixos-rebuild switch --flake .#nixos
```

The shell's package builds Quickshell and Qt from its own pinned Nixpkgs, so
the first build after an update is expensive even when the host userland is
cached. Treat a `serpantinum` update like any other input change: Normal CI
(`nix flake check --no-build`) evaluates it, and the manual full-system build
gate applies before release, exactly as for the kernel inputs.

## Verification status

- `nix flake check --no-build` passes with the Serpantinum modules evaluated
  as part of `nixosConfigurations.nixos` (module wiring, Home Manager option
  types, generated Lua syntax).
- The `narHash` of the locked Serpantinum revision was cross-checked with an
  independent NAR-serialization implementation during the integration.
- Not yet covered: a full system build of the shell closure on the target
  host, and runtime validation of the session (bar, overlays, notification
  routing) after `nixos-rebuild switch`. Run the manual full-system build
  before merging this into a release line, as with any runtime-affecting
  change in this repository.
