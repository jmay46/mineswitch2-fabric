#!/usr/bin/env bash
set -euo pipefail
repo=$(realpath "${1:?MineSwitch checkout}")
work=$(realpath -m "${2:?Private build output}")
source=$(realpath "${3:-$repo/.upstream/glfw-switch}")
here=$(cd "$(dirname "$0")" && pwd)
export DEVKITPRO="$repo/.toolchain/opt/devkitpro" DEVKITA64="$repo/.toolchain/opt/devkitpro/devkitA64"
export LWJGL_EGL_PREFIX=${LWJGL_EGL_PREFIX:-$repo/.toolchain/graphics-20261123.1/prefix}
export LWJGL_SWITCH2_CPU
LWJGL_SWITCH2_CPU=$(sed -n 's/^SWITCH2_CPU[[:space:]]*:=[[:space:]]*//p' "$DEVKITPRO/libounce/switch2_cpu.mk")
mkdir -p "$work"
controls=${MINESWITCH_CONTROLS:-$here/../assembly/controls}
private="$work/glfw-client-src"
if [[ ! -s "$private/src/CMakeLists.txt" ]]; then
    python3 - "$source" "$private" <<'PY_COPY'
import shutil, sys
shutil.copytree(sys.argv[1], sys.argv[2], dirs_exist_ok=True,ignore=shutil.ignore_patterns('.git'))
PY_COPY
fi
python3 "$controls/apply_controls.py" "$private"
cmake=$(command -v cmake || bash "$here/ensure-cmake.sh" "$work")
"$cmake" -S "$private" -B "$work/glfw-client" -G "Unix Makefiles" \
    -DCMAKE_TOOLCHAIN_FILE="$here/glfw-switch2.cmake" -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
    -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DGLFW_EGL_STATIC=ON -DGLFW_VULKAN_STATIC=OFF \
    -DGLFW_BUILD_EXAMPLES=OFF -DGLFW_BUILD_TESTS=OFF -DGLFW_BUILD_DOCS=OFF -DGLFW_INSTALL=OFF
"$cmake" --build "$work/glfw-client" --parallel "${MINESWITCH_BUILD_JOBS:-4}" --target glfw
grep -Eq '^#define[[:space:]]+_GLFW_SWITCH([[:space:]]|$)' "$work/glfw-client/src/glfw_config.h"
grep -Eq '^#define[[:space:]]+_GLFW_EGL_STATIC([[:space:]]|$)' "$work/glfw-client/src/glfw_config.h"
