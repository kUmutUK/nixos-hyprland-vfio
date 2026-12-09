#!/usr/bin/env python3
"""Apply the RDNA 2 RADV PFP_SYNC_ME restoration to a Mesa source tree."""

from __future__ import annotations

import re
import sys
from pathlib import Path

SOURCE_PATH = Path("src/amd/vulkan/radv_cs.c")
PATCH_MARKER = "/* Restore PFP_SYNC_ME for RDNA 2 cache-flush synchronization. */"
FUNCTION_PATTERN = re.compile(
    r"(void\\s+radv_cs_emit_cache_flush\\s*\\([^)]*\\)\\s*\\{)"
)

PATCH = (
    "   /* Restore PFP_SYNC_ME for RDNA 2 cache-flush synchronization. */\\n"
    "   if (cs->hw_ip == AMD_IP_GFX &&\\n"
    "       (flush_bits & (AC_BARRIER_SYNC_AND_INV_CB | AC_BARRIER_SYNC_AND_INV_DB |\\n"
    "                      AC_BARRIER_SYNC_VS | AC_BARRIER_SYNC_PS |\\n"
    "                      AC_BARRIER_SYNC_CS)))\\n"
    "      flush_bits |= AC_BARRIER_PFP_SYNC_ME;\\n\\n"
)


def main() -> int:
    if not SOURCE_PATH.is_file():
        print(f"Expected Mesa source file is missing: {SOURCE_PATH}", file=sys.stderr)
        return 1

    source = SOURCE_PATH.read_text(encoding="utf-8")
    matches = list(FUNCTION_PATTERN.finditer(source))

    if len(matches) != 1:
        print(
            "Expected exactly one radv_cs_emit_cache_flush definition, "
            f"found {len(matches)}. No changes made.",
            file=sys.stderr,
        )
        return 1

    if PATCH_MARKER in source:
        print("RADV PFP_SYNC_ME patch is already present. No changes made.", file=sys.stderr)
        return 1

    position = matches[0].end()
    patched_source = source[:position] + PATCH + source[position:]
    SOURCE_PATH.write_text(patched_source, encoding="utf-8")
    print("RADV PFP_SYNC_ME patch applied.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
