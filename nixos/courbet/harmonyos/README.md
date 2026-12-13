# Courbet HarmonyOS build environment

An isolated Nix development shell for researching and building a HarmonyOS 5 port
for the Xiaomi Mi 11 Lite 4G (**courbet**, Qualcomm SM7150 / Snapdragon 732G).

This directory does not change the host NixOS configuration. It does not install,
flash, or modify anything on a phone.

## Enter the environment

From the repository root:

```sh
nix develop ./nixos/courbet/harmonyos
```

The first invocation resolves Nixpkgs and creates a local `flake.lock`. Commit that
lock file after reviewing it if this environment is adopted for reproducible builds.

## Source roles

- [hmos2sweet](https://github.com/tsryzenstech/hmos2sweet): HarmonyOS OTA conversion,
  patch framework, OpenHarmony userspace components, Mesa/Freedreno GLES and downstream
  Android 4.14 kernel build workflow. It is the userspace/porting starting point, not a
  ready-made Courbet target.
- [qualixxe/mainline-courbet](https://github.com/qualixxe/mainline-courbet): Courbet DTS,
  panel K9A 36 02 0A, DSI/DSC, DPU and early-boot hardware reference. Its mainline 6.17
  kernel is not a drop-in replacement for the downstream Android kernel expected by
  the current HarmonyOS port.
- [qualixxe/sm7150-courbet](https://github.com/qualixxe/sm7150-courbet): Courbet-specific
  firmware, UEFI and board research references.
- [nixos-hyprland-vfio](https://github.com/kUmutUK/nixos-hyprland-vfio): packaging
  philosophy: isolate source revisions, build layers independently, validate patches,
  and avoid modifying unrelated host components.

## Important porting constraints

The upstream `hmos2sweet` README describes a **Sweet** target. Its kernel script uses
`android_kernel_xiaomi_sm6150`, a Sweet defconfig/config fragment, and Sweet DTB/DTBO
names. Those values must not silently be reused for Courbet.

Courbet is SM7150 / Snapdragon 732G, commonly identified by the downstream platform
name `sdmmagpie`. The target port needs its own explicit manifest and device layer:

1. Courbet downstream kernel source, branch and immutable commit.
2. Courbet defconfig and kernel config fragments.
3. Courbet DTS/DTB and DTBO selection, validated against the actual boot image format.
4. Courbet panel and display configuration (K9A 36 02 0A, 1080x2400, up to 90 Hz,
   command-mode DSI with DSC).
5. Courbet-specific vendor firmware and proprietary blobs, with provenance and hashes.
6. HarmonyOS patch adaptations for touch, display, audio, Wi-Fi, Bluetooth, sensors,
   modem and power management.

Do not replace the Android downstream kernel with the mainline kernel simply because
the latter boots a Linux initramfs on Courbet. The HarmonyOS userspace currently relies
on Android/Qualcomm downstream interfaces such as KGSL and vendor coprocessor paths.

## Graphics architecture

Keep the graphics components separate, following the repository's layered build style:

- **Freedreno/Gallium GLES:** primary candidate for the current HarmonyOS EGL/GLES path
  on Adreno 618, subject to Courbet KGSL and EGL platform adaptation.
- **Turnip Vulkan ICD:** a separate future deliverable. Do not claim Vulkan support merely
  because Freedreno GLES works; the upstream hmos2sweet patch set currently focuses on
  GLES and removes the Vulkan ICD configuration from the converted image.
- **Loader and platform integration:** track EGL, GLES, GBM/native-buffer integration,
  and Vulkan loader/ICD configuration as distinct items.

## Build prerequisites and limitations

The shell includes the general Linux, Python, EROFS, Android platform-tools, LLVM/Clang,
Mesa and cross-compilation dependencies used by the upstream scripts.

The upstream project also downloads its Android-extended EROFS utilities through
`tools/fetch_tools.sh`. Run that only after cloning the upstream source and inspect
the script/version/checksum before executing it.

This is a **toolchain shell**, not yet a complete Courbet ROM builder. In particular,
the upstream build scripts hard-code Sweet kernel repository/configuration details and
cross-binutils prefixes. A Courbet-specific manifest, kernel build wrapper and
cross-tool prefix validation are required before attempting a full build. The shell
must not be treated as proof that those device-specific inputs are correct.

## Suggested workspace layout

Keep external source checkouts and large generated files out of the NixOS system tree:

```
work/courbet-harmonyos/
├── sources/
│   ├── hmos2sweet/
│   ├── android-kernel-courbet/
│   └── mesa/
├── firmware/
│   └── courbet/             # user-provided, legally obtained files
├── patches/
│   ├── kernel/
│   ├── display/
│   └── graphics/
├── build/
└── out/
```

Do not commit OTA packages, proprietary firmware, vendor blobs, generated images,
keys, or personal device dumps.

## Safety boundary

Use source inspection, static validation and build-artifact checks first. No installation
or partition-writing command is part of this environment. The upstream clean-install
script is destructive to Android data; do not run it as part of build validation.
