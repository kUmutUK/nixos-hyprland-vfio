# Courbet HarmonyOS build environment

A standalone, pinned Nix development environment for researching and building the experimental HarmonyOS 5 port for the Xiaomi Mi 11 Lite 4G (courbet, Snapdragon 732G / Adreno 618).

This flake is deliberately separate from the host NixOS configuration. It does not add packages to environment.systemPackages, change the host kernel, modify VFIO/RADV, or change boot entries.

## Enter the environment

Run from the root of nixos-hyprland-vfio:

~~~sh
nix develop ./nixos/courbet-hmos
courbet-hmos-doctor
~~~

The environment is pinned to the same Nixpkgs revision used by nixos/flake.nix. Its host platform is x86_64-linux; it provides LLVM/Clang, AArch64 and ARM32 cross-tool aliases used by the upstream scripts, Android platform tools, EROFS prerequisites, Python modules, Meson and Ninja.

Large work trees are kept outside this repository:

- WORK: HarmonyOS conversion/build work directory.
- OH_SRC: OpenHarmony 5.1 source checkout.
- SYSROOT: HarmonyOS sysroot generated from supplied OTA images.
- MESA_SRC: Mesa source tree.
- COURBET_HMOS_OUT: local output directory.
- COURBET_HMOS_SOURCES: pinned source checkout directory, default ~/src/courbet-hmos.

All paths can be overridden before entering the shell.

## Pinned research sources

List the exact reviewed revisions:

~~~sh
courbet-hmos-fetch-sources --list
~~~

Fetch the three source repositories at those exact commits:

~~~sh
courbet-hmos-fetch-sources
~~~

The fetcher never resets or overwrites an existing checkout. If a destination already exists at another revision, it stops and leaves it untouched. It does not download a HarmonyOS OTA, Android ROM, proprietary firmware, or any phone image.

The pins are recorded in sources.lock.json:

- qualixxe/hmos-courbet: primary experimental Courbet port.
- tsryzenstech/hmos2sweet: original Sweet conversion framework and patch reference.
- qualixxe/mainline-courbet: Courbet-specific device tree, DSI/DSC panel and mainline bring-up reference.

## What is and is not ready

The environment is ready for source inspection, Python patch tooling, Mesa/OpenHarmony component compilation, image-format analysis and controlled local builds.

The upstream hmos-courbet branch is not yet a complete Courbet device port. Its build code still contains Sweet-specific items such as hardware=sweet, the xiaomi-sdmmagpie.dtb boot DTB, Sweet panel geometry and Sweet-oriented kernel configuration. The kernel script checks out a Sweet-oriented downstream kernel baseline and applies Sweet configuration fragments. Do not treat build/build_kernel.sh as a Courbet kernel build target until those pieces have been replaced with a verified Courbet downstream kernel/DTS/config set.

The existing mainline Courbet kernel is useful as a hardware reference for the display pipeline (DPU, DSI, DSC and panel timings); it is not a drop-in HarmonyOS kernel replacement. HarmonyOS currently depends on downstream Android kernel interfaces and vendor components that need separate compatibility work.

### Graphics separation

- Freedreno: Adreno OpenGL ES driver path used by the current HarmonyOS port work.
- Turnip: separate Adreno Vulkan driver path; not integrated by this environment and not implied to work in HarmonyOS.
- RADV: AMD Vulkan driver from the desktop project; it does not serve the phone's Adreno GPU.

The current hmos-courbet GPU patch removes the Vulkan ICD so the graphics service stays on GLES. This setup therefore reports GLES/Freedreno separately and does not advertise a working Turnip stack.

## EROFS utilities

The conversion scripts expect extract.erofs, mkfs.erofs, fsck.erofs, dump.erofs and debugfs. debugfs is provided by Nixpkgs' e2fsprogs. After fetching the pinned hmos-courbet checkout, its upstream tools/fetch_tools.sh can install the checksum-verified Android-enabled EROFS utility bundle into that source checkout:

~~~sh
cd "$COURBET_HMOS_SOURCE"
tools/fetch_tools.sh
~~~

This is an explicit, source-local action; entering the Nix shell does not download it automatically.

## Validation

Run the environment checks:

~~~sh
nix flake check ./nixos/courbet-hmos
courbet-hmos-doctor
courbet-hmos-doctor --json
~~~

The doctor checks build tools, Python modules, disk space and known Sweet leftovers in the selected Courbet source checkout. Sweet leftovers are reported as porting blockers, not as host-toolchain failures. The text audit is not proof that a ROM will boot.

The upstream project recommends at least 25 GiB free space for the conversion flow; more is needed for source builds and multiple full image trees.

## Non-goals and safety boundary

This flake does not:

- run nixos-rebuild or alter your host generation;
- alter the existing host kernel, bootloader, Secure Boot keys, RADV, desktop Mesa package, VM XML or VFIO settings;
- fetch or redistribute Huawei/Xiaomi firmware, ROMs or proprietary blobs;
- unlock the bootloader, invoke adb reboot bootloader, or flash/erase any phone partition.

The current stage is a reproducible build workstation. Courbet-specific kernel, display, touch, audio, modem, firmware and partition integration remain separate engineering tasks.
