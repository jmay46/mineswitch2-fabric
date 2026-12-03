#!/usr/bin/env bash
# Reproduce the client NRO from an existing November Switch 2 Zero toolchain and full target image.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "${1:?Expected pinned MineSwitch checkout}" && pwd)
work=$(realpath -m "${2:-$repo/.toolchain/native-client}")
mkdir -p "$work"
exec 9>"$work/build.lock"
flock 9
revision=6d7a397f8553b48171b13c666b13b14b0990f103
lwjgl=f0ec1437a6149dae00eaa27c47268e5e4efb129f
[[ $(git -C "$repo" rev-parse HEAD) == "$revision" ]]
src=${LWJGL_SOURCE:-$work/lwjgl3}
if [[ ! -d "$src" ]]; then
    tmp=$(mktemp -d "$work/lwjgl-checkout.XXXXXXXX")
    git clone --depth 1 --branch 3.3.3 --filter=blob:none --sparse https://github.com/LWJGL/lwjgl3.git "$tmp"
    git -C "$tmp" sparse-checkout set modules/lwjgl/{core,stb,opengl}/src/{generated/c,main/c}
    [[ $(git -C "$tmp" rev-parse HEAD) == "$lwjgl" ]]
    mv "$tmp" "$src"
fi
[[ $(git -C "$src" rev-parse HEAD) == "$lwjgl" ]]
git -C "$src" diff --quiet "$lwjgl" -- modules/lwjgl
sdk="$repo/.toolchain/opt/devkitpro"
export LWJGL_EGL_PREFIX
LWJGL_EGL_PREFIX=$(bash "$here/fabric-graphics-sdk.sh" "$repo")
cpu=$(sed -n 's/^SWITCH2_CPU[[:space:]]*:=[[:space:]]*//p' "$sdk/libounce/switch2_cpu.mk")
python3 "$repo/runtime/glfw/bootstrap.py"
bash "$here/build-glfw.sh" "$repo" "$work"
python3 "$here/target-bindings.py" "$repo" "$src" "$work" "$sdk" "$LWJGL_EGL_PREFIX" --cpu="$cpu"
bash "$here/probe-platform.sh" "$repo" "$work"
bash "$here/link-client.sh" "$repo" "$work"
