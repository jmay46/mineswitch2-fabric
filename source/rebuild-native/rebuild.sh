#!/usr/bin/env bash
# Build on Linux with a Linux JDK 21, Python 3.12+, GNU make, git, and the dependencies of OpenJDK 21.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
rev=6d7a397f8553b48171b13c666b13b14b0990f103
cache="${XDG_CACHE_HOME:-$HOME/.cache}/mineswitch2-build"
repo=${1:-$cache/mineswitch-$rev}
if [[ ! -e "$repo" ]]; then
  mkdir -p "$(dirname "$repo")"
  git clone https://github.com/gentooenjoyer123/mineswitch.git "$repo"
  git -C "$repo" checkout --detach "$rev"
fi
repo=$(cd "$repo" && pwd)
[[ $(git -C "$repo" rev-parse HEAD) == "$rev" ]]
work=${2:-$repo/.toolchain/real-client}
mkdir -p "$work"
work=$(cd "$work" && pwd)
activate() {
  local file=$1
  if git -C "$repo" apply --reverse --check "$file" 2>/dev/null; then return; fi
  git -C "$repo" apply --check "$file"
  git -C "$repo" apply "$file"
}
for p in 01-switch2-runtime 02-openjdk-build-order; do activate "$here/november/$p.patch"; done
if ! git -C "$repo" apply --reverse --check "$here/november/04-switch2-class-space.patch" 2>/dev/null &&
   ! git -C "$repo" apply --reverse --check "$here/november/03-vm-startup-log.patch" 2>/dev/null; then
  activate "$here/november/launcher-switch2.patch"
fi
activate "$here/november/03-vm-startup-log.patch"
activate "$here/november/04-switch2-class-space.patch"
export DEVKITPRO="$repo/.toolchain/opt/devkitpro" DEVKITA64="$repo/.toolchain/opt/devkitpro/devkitA64"
export MINESWITCH_BOOT_JDK="${MINESWITCH_BOOT_JDK:-${JAVA_HOME:-/usr/lib/jvm/java-21-openjdk-amd64}}"
export PATH="$MINESWITCH_BOOT_JDK/bin:$DEVKITA64/bin:$DEVKITPRO/tools/bin:$PATH"
if [[ ! -s "$DEVKITPRO/libounce/lib/libounce_core.a" ]]; then bash "$here/november/bootstrap-sdk.sh" "$repo"; fi
jdk="$repo/.upstream/openjdk21/build/switch2-aarch64-zero-release"
if [[ ! -s "$jdk/spec.gmk" ]]; then bash "$here/november/build-runtime.sh" "$repo"; fi
if [[ ! -s "$repo/runtime/memory/newlib/build/libmineswitch_newlib.a" ]]; then python3 "$repo/runtime/memory/newlib/build.py"; fi
if [[ ! -s "$repo/runtime/generated-switch2-client/romfs/jdk/files.manifest" ]]; then
  bash "$here/november/fabric-game-image.sh" "$repo" client
fi
export MINESWITCH_CONTROLS="$here/assembly/controls"
bash "$here/native-next/build-native.sh" "$repo" "$work"
python3 "$here/november/release_bindings.py" "$work/java"
python3 "$here/native-next/patch-binding.py" "$work/java/lwjgl-3.3.3-horizon.jar" "$work/java/lwjgl-3.3.3-horizon-client.jar"
