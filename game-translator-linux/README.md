# GameTranslator Linux (NixOS / Hyprland)

A small, native Wayland-side game subtitle overlay. It does not inject into the game,
read process memory, patch game files, or depend on Windows APIs.

## Current MVP

1. Select the subtitle region with slurp (or pass --region).
2. Capture that region at a configurable interval using grim.
3. Read English text using Tesseract.
4. Wait for a stable OCR result to reduce flicker and duplicate requests.
5. Translate with translate-shell (trans, online translation).
6. Display the Turkish line in a GTK4 Layer Shell overlay. The overlay uses an empty
   input region so mouse clicks pass through to the game.

## Run

Run the command below in the logged-in Hyprland session:

    game-translator-linux

Useful options:

    # Capture a known region (slurp geometry format)
    game-translator-linux --region "0,800 1920x220"

    # Reduce OCR load, checking twice per second
    game-translator-linux --interval 0.5

    # Debug OCR/translation without the overlay
    game-translator-linux --print-only

Press Ctrl+C in print-only mode or close the overlay window to stop the process.
Run as the logged-in desktop user, not with sudo.

## Silver Palace

There is no Silver Palace-specific subtitle pack in this MVP. Start the program,
select the game's dialogue/subtitle area, and keep the selection tight enough to
avoid quest text and HUD elements. A dedicated profile and terminology glossary
can be added after capture/OCR accuracy has been measured on actual gameplay.

## Current limitations

- Capture uses repeated grim screenshots through the Hyprland/wlroots screencopy
  path. This is the first integration step, not a continuous PipeWire video stream.
- Translation uses translate-shell and therefore needs network access. Do not
  enter private account information into game dialogue or screenshots.
- Tesseract is CPU-based. The RX 6700 XT is not used for OCR/translation acceleration.
- The overlay is a basic GTK4 Layer Shell window; per-game positioning and style
  configuration are not implemented yet.
- The software has not been built or tested on the target host in this change.
