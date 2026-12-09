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

  patchMesa = mesa:
    mesa.overrideAttrs (previousAttrs: {
      version = "26.3.1-radv-pfp";
      src = mesaSource;

      # Append after Nixpkgs' own source patches. The Python change is the
      # local apply-pfp.py logic, adjusted to run from Mesa's Nix sourceRoot.
      postPatch = (previousAttrs.postPatch or "") + ''
        ${pkgs.python3}/bin/python3 - <<'PY'
        import re
        from pathlib import Path

        path = Path("src/amd/vulkan/radv_cs.c")
        source = path.read_text()
        pattern = re.compile(r"(void\\s+radv_cs_emit_cache_flush\\s*\\([^)]*\\)\\s*\\{)")
        matches = list(pattern.finditer(source))

        if len(matches) != 1:
            raise SystemExit(
                f"Expected exactly one radv_cs_emit_cache_flush definition, found {len(matches)}. No changes made."
            )

        position = matches[0].end()
        if "Restore PFP_SYNC_ME" in source[position:position + 1200]:
            raise SystemExit("RADV PFP_SYNC_ME patch is already present.")

        patch = (
            "   /* Restore PFP_SYNC_ME for RDNA 2 cache-flush synchronization. */\\n"
            "   if (cs->hw_ip == AMD_IP_GFX &&\\n"
            "       (flush_bits & (AC_BARRIER_SYNC_AND_INV_CB | AC_BARRIER_SYNC_AND_INV_DB |\\n"
            "                      AC_BARRIER_SYNC_VS | AC_BARRIER_SYNC_PS |\\n"
            "                      AC_BARRIER_SYNC_CS)))\\n"
            "      flush_bits |= AC_BARRIER_PFP_SYNC_ME;\\n\\n"
        )

        path.write_text(source[:position] + patch + source[position:])
        print("RADV PFP_SYNC_ME patch applied.")
        PY
      '';
    });
in
{
  mesa64 = patchMesa pkgs.mesa;
  mesa32 = patchMesa pkgs.pkgsi686Linux.mesa;
}
