#!/usr/bin/env bash
# Link the production-path client with genuine target archives and the pack's desktop-free native registry.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(realpath "${1:?pinned MineSwitch checkout}")
work=$(realpath "${2:?native build directory}")
image="$repo/runtime/generated-switch2-client"
jdk="$repo/.upstream/openjdk21/build/switch2-aarch64-zero-release"
export DEVKITPRO="$repo/.toolchain/opt/devkitpro" DEVKITA64="$repo/.toolchain/opt/devkitpro/devkitA64"
export PATH="$DEVKITA64/bin:$DEVKITPRO/tools/bin:$PATH"
ffi="$repo/.research/vm-probe-libffi-switch2/stage"
gpu="$repo/.toolchain/graphics-20261123.1/prefix"
python3 "$here/prepare-launch.py" "$repo" "$work"
test -s "$image/romfs/jdk/files.manifest"
test -s "$image/modules.list"
python3 - "$repo" "$image" <<'PY'
import json,sys
from pathlib import Path
repo,image=map(Path,sys.argv[1:])
roots=set(json.loads((repo/'minecraft/module-policy.json').read_text())['boot_roots'])
mods=set((image/'modules.list').read_text().split())
if not roots|{'jdk.jfr','jdk.unsupported'}<=mods: raise SystemExit(f'Incomplete client JDK image: {sorted(roots-mods)}')
PY
mkdir -p "$work/registry"
python3 "$repo/runtime/generate-native-registry.py" --jvm-variant zero --build-dir "$jdk" \
  --modules-file "$image/modules.list" --extra-spec "$work/native-spec.json" --output "$work/registry/native_registry.c"
make -C "$work/launcher" -j "${MINESWITCH_BUILD_JOBS:-4}" ROOT="$repo" APP_MODE=switch2-probe \
    MINESWITCH_JVM_VARIANT=zero ALLOCATOR_BACKEND=newlib BUILD="$work/objects" OUTPUT="$work/mineswitch2-client" \
    JDK_BUILD="$jdk" REGISTRY="$work/registry/native_registry.c" ROMFS="$image/romfs" GPU_PREFIX="$gpu" \
    MINESWITCH_LIBFFI="$ffi" CLIENT_WORK="$work"
elf="$work/mineswitch2-client.elf"
map="$work/mineswitch2-client.map"
aarch64-none-elf-nm --defined-only "$elf" > "$work/client-symbols.txt"
for sym in Java_org_lwjgl_system_GlfwStaticCallbacks_nAllocate mineswitch_glfw_alloc_typed_kind \
    alcOpenDevice SDL_OpenAudioDevice _glfwPlatformCreateContext eglGetProcAddress \
    Java_org_lwjgl_stb_LibSTB_setupMalloc FT_Init_FreeType; do
  grep -Eq " [Tt] ${sym}$" "$work/client-symbols.txt" || { echo "Missing final client symbol $sym" >&2; exit 1; }
done
if grep -E '(libnx|libounce_malloc|libdrm_nouveau|libglapi)\.a\(' "$map" >/dev/null; then echo 'Legacy SDK/graphics objects in final client ELF' >&2; exit 1; fi
python3 - "$work" "$here" <<'PY'
import hashlib, json, os, sys, runpy
from pathlib import Path
work,here=map(Path,sys.argv[1:])
path=work/'mineswitch2-client.nro'
data=path.read_bytes()
checker=Path(os.environ.get('MINESWITCH_NRO_VALIDATOR',str(here/'check-nro.py')))
verify=runpy.run_path(str(checker))['check_nro']
markers=(b'probe/Bootstrap',b'/switch/mineswitch2-client/client.options',b'-XX:-UseCompressedClassPointers',
         b'Java_org_lwjgl_system_GlfwStaticCallbacks_nAllocate',b'/switch/mineswitch2-client/use-controller-mod.txt',
         b'client-startup.log', b'glfwCreateWindow', b'alcOpenDevice', b'FT_Init_FreeType')
print(verify(data,markers=markers))
print('CLIENT_NRO_LINK_PASS',hashlib.sha256(data).hexdigest(),path)
PY
