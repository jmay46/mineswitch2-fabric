#!/usr/bin/env bash
set -eu
here=$(cd "$(dirname "$0")" && pwd)
repo=$(realpath "$1")
work=$(realpath "$2")
sdk="$repo/.toolchain/opt/devkitpro"
export DEVKITPRO="$sdk" DEVKITA64="$sdk/devkitA64"
gpu="$repo/.toolchain/graphics-20261123.1/prefix"
target="$sdk/devkitA64/bin/aarch64-none-elf"
port="$sdk/portlibs/switch"
map="$work/platform.map"
arch=(-mcpu=cortex-a78c+crypto -mtp=soft -fPIE -ftls-model=local-exec)
"$target-gcc" "${arch[@]}" -I"$repo/.upstream/glfw-switch/include" -I"$port/include" -c "$here/probe-platform.c" -o "$work/platform.o"
"$target-g++" "${arch[@]}" "-specs=$sdk/libounce/switch.specs" "-Wl,-Map,$map" -Wl,--gc-sections,--no-undefined \
  "$work/platform.o" -Wl,--start-group "$work/glfw-client/src/libglfw3.a" "$port/lib/libopenal.a" \
  "$port/lib/libSDL2.a" "-L$gpu/lib" -lEGL "-L$sdk/libounce/lib" -lounce_core -Wl,--end-group -o "$work/platform.elf"
if grep -E '(libnx|libounce_malloc|libdrm_nouveau|libglapi)\.a\(' "$map" >/dev/null; then echo 'Unexpected legacy SDK/graphics objects in platform link' >&2; exit 1; fi
"$target-nm" --defined-only "$work/platform.elf" > "$work/platform-symbols.txt"
for sym in alcOpenDevice alcCloseDevice SDL_OpenAudioDevice _glfwPlatformCreateContext eglGetProcAddress; do
  grep -Eq " [Tt] ${sym}$" "$work/platform-symbols.txt" || { echo "Missing $sym from platform link"; exit 1; }
done
echo 'CLIENT_PLATFORM_LINK_PASS glfw openal sdl2_audio ouncevk libounce_core'
