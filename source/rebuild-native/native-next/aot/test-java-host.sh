#!/usr/bin/env bash
# Build an actual LWJGL Linux JNI core with the same AOT adapter as the Switch target.
# Run from any directory. Required arguments are documented in README.md.
set -euo pipefail
if [[ $# != 5 ]]; then
    echo "Usage: test-java-host.sh LWJGL_SRC PATCHED_JAR_FOLDER LINUX_NATIVES JDK LIBFFI_USR_PREFIX" >&2
    exit 2
fi
stage=$(cd -- "$(dirname -- "$0")" && pwd -P)
core=$(cd -- "$1/modules/lwjgl/core/src" && pwd -P)
jars=$(cd -- "$2" && pwd -P)
natives=$(cd -- "$3" && pwd -P)
jdk=$(cd -- "$4" && pwd -P)
ffi=$(cd -- "$5" && pwd -P)
host_cc=${HOST_CC:-cc}
arch=$("$host_cc" -print-multiarch)
if [[ $arch != x86_64-linux-gnu ]]; then echo 'The host validation ABI adapter targets Linux x86-64.' >&2; exit 2; fi
build=$(mktemp -d)
trap 'rm -rf -- "$build"' EXIT
cat > "$build/host-ffi.h" <<'HEADER'
#include <ffi.h>
enum {
    FFI_SYSV=-1, FFI_STDCALL=-1, FFI_THISCALL=-1, FFI_FASTCALL=-1, FFI_MS_CDECL=-1,
    FFI_PASCAL=-1, FFI_REGISTER=-1, FFI_VFP=-1
};
HEADER
python3 - "$core/generated/c/org_lwjgl_system_libffi_LibFFI.c" "$build/LibFFI.c" <<'PY'
from pathlib import Path
import sys
source = Path(sys.argv[1]).read_text()
old = 'return (jint)ffi_prep_closure_loc(closure, cif, fun, user_data, codeloc);'
new = 'return (jint)mineswitch_glfw_prepare_static_callback(closure, cif, fun, user_data, codeloc);'
assert source.count(old) == 1
Path(sys.argv[2]).write_text('#include "core-static-callbacks.h"\n' + source.replace(old, new))
PY
cflags=(-std=gnu11 -O2 -fPIC -pthread -D_GNU_SOURCE -DLWJGL_LINUX -I"$core/main/c/linux" -I"$core/main/c"
        -I"$ffi/include/$arch" -I"$jdk/include" -I"$jdk/include/linux" -I"$stage")
sources=("$core"/main/c/*.c "$core"/generated/c/*.c "$core/generated/c/linux/org_lwjgl_system_linux_DynamicLinkLoader.c"
         "$stage/core-static-callbacks.c" "$stage/../aot-jni.c" "$build/LibFFI.c")
objects=()
for source in "${sources[@]}"; do
    name=$(basename -- "$source")
    if [[ $name == org_lwjgl_system_libffi_LibFFI.c ]]; then continue; fi
    flags=()
    if [[ $name == LibFFI.c ]]; then flags=(-include "$build/host-ffi.h"); fi
    obj="$build/${name%.c}.o"
    "$host_cc" "${cflags[@]}" "${flags[@]}" -c "$source" -o "$obj"
    objects+=("$obj")
done
# Bind the host core's own LWJGL allocator and adapter, just as the target static link does.
"$host_cc" -shared -pthread -Wl,-Bsymbolic-functions -Wl,-z,defs "${objects[@]}" "$ffi/lib/$arch/libffi_pic.a" \
    -ldl -o "$build/liblwjgl.so"
ln -s -- "$natives/libglfw.so" "$build/libglfw.so"
cp="$jars/lwjgl-3.3.3-horizon-client.jar:$jars/lwjgl-glfw-3.3.3.jar:$jars/lwjgl-opengl-3.3.3-horizon.jar"
"$jdk/bin/java" --module jdk.compiler/com.sun.tools.javac.Main --release 21 -cp "$cp" -d "$build" \
    "$stage/AotJavaHostProbe.java"
"$jdk/bin/java" -Xverify:all -Dorg.lwjgl.system.allocator=system -Dorg.lwjgl.librarypath="$build" \
    -cp "$build:$cp" AotJavaHostProbe
