#!/usr/bin/env bash
# Install the pinned compiler and static Switch 2 SDK into the selected MineSwitch checkout.
set -euo pipefail

fail() { printf '%s\n' "$*" >&2; exit 1; }
[[ $# == 1 ]] || fail "Usage: bash bootstrap-sdk.sh /path/to/patched/mineswitch"
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || fail "An x86_64 Linux build host is required."
repo=$(cd -- "$1" && pwd -P)
[[ "$repo" != *[[:space:]]* ]] || fail "Use a build path without whitespace for the upstream Makefiles."
for tool in git python3 make flock; do
    command -v "$tool" >/dev/null || fail "Missing host command: $tool"
done
python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' || fail "Use Python 3.12 or later."

mineswitch_rev=6d7a397f8553b48171b13c666b13b14b0990f103
libounce_rev=00c83479fa023404d71736eaa9afe95fbfc303e8
[[ $(git -C "$repo" rev-parse HEAD) == "$mineswitch_rev" ]] || fail "Expected MineSwitch at $mineswitch_rev."
git -C "$repo" diff --quiet "$mineswitch_rev" -- scripts/bootstrap-toolchain.py ||
    fail "The pinned toolchain download script has local edits."

workspace="$repo/.toolchain"
mkdir -p -- "$workspace"
exec 9>"$workspace/bootstrap-sdk.lock"
flock 9
export DEVKITPRO="$workspace/opt/devkitpro"
export DEVKITA64="$DEVKITPRO/devkitA64"
export PATH="$DEVKITA64/bin:$DEVKITPRO/tools/bin:$PATH"
# Upstream uses a streaming tar reader. Re-extracting its hard links on top
# of an existing SDK makes Python seek backwards in that stream. Reuse a
# completed installation and stage any fresh or partial install separately.
if [[ -x "$DEVKITA64/bin/aarch64-none-elf-g++" &&
      -s "$DEVKITA64/aarch64-none-elf/lib/pic/libc.a" &&
      -x "$DEVKITPRO/tools/bin/elf2nro" &&
      -s "$DEVKITPRO/portlibs/switch/lib/libmbedcrypto.a" &&
      ( -f "$workspace/pinned-base.ready" || -s "$DEVKITPRO/libounce/lib/libounce_core.a" ) ]]; then
    echo 'Reusing the installed devkitA64 toolchain.'
else
    staged=$(mktemp -d "$workspace/base-install.XXXXXXXX")
    mkdir -p "$staged/scripts" "$staged/.toolchain"
    cp "$repo/scripts/bootstrap-toolchain.py" "$staged/scripts/"
    # Upstream verifies a cached archive by SHA-256 before extraction.
    for archive in "$workspace"/*.tar.gz; do
        if [[ -f "$archive" ]]; then ln -- "$archive" "$staged/.toolchain/"; fi
    done
    python3 "$staged/scripts/bootstrap-toolchain.py"
    if [[ -e "$workspace/opt" ]]; then
        mv -T -- "$workspace/opt" "$staged/previous-sdk"
    fi
    mv -T -- "$staged/.toolchain/opt" "$workspace/opt"
    for archive in "$staged/.toolchain/"*.tar.gz; do
        if [[ -f "$archive" && ! -e "$workspace/${archive##*/}" ]]; then
            ln -- "$archive" "$workspace/"
        fi
    done
fi
for file in "$DEVKITA64/base_rules" "$DEVKITPRO/tools/bin/elf2nro" \
            "$DEVKITPRO/tools/bin/nacptool" "$DEVKITPRO/portlibs/switch/include/mbedtls/sha256.h" \
            "$DEVKITPRO/portlibs/switch/lib/libmbedcrypto.a"; do
    [[ -f "$file" ]] || fail "Pinned SDK is missing $file"
done
python3 - "$DEVKITA64" "$repo/runtime/memory/newlib/provenance.json" <<'PY'
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sdk, provenance = map(Path, sys.argv[1:])
pin = json.loads(provenance.read_text())["installed_sdk"]
gcc = sdk / "bin/aarch64-none-elf-gcc"
version = subprocess.check_output([gcc, "-dumpfullversion"], text=True).strip()
with (sdk / "aarch64-none-elf/lib/pic/libc.a").open("rb") as stream:
    checksum = hashlib.file_digest(stream, "sha256").hexdigest()
if version != pin["gcc_version"] or checksum != pin["libc_sha256"]:
    sys.exit(f"Compiler/allocator mismatch: GCC {version}, PIC libc SHA-256 {checksum}")
PY
touch "$workspace/pinned-base.ready"

source_dir="$workspace/libounce-$libounce_rev"
if [[ ! -e "$source_dir" ]]; then
    staged=$(mktemp -d "$workspace/libounce-fetch.XXXXXXXX")
    git clone --depth 1 --branch 20261127 https://github.com/ouncebrew/libounce.git "$staged"
    [[ $(git -C "$staged" rev-parse HEAD) == "$libounce_rev" ]] || fail "The libounce tag does not match its pinned commit."
    mv -T -- "$staged" "$source_dir"
fi
[[ $(git -C "$source_dir" rev-parse HEAD) == "$libounce_rev" ]] || fail "Expected libounce at $libounce_rev."
git -C "$source_dir" diff --quiet "$libounce_rev" -- || fail "The cached libounce source has local edits."

# install-switch2 also builds the required static dependencies. Avoid installing into a host SDK.
make -C "$source_dir" -j6 DESTDIR= install
for file in switch2_rules switch.specs switch.ld switch2_cpu.mk default_icon.jpg \
            include/switch.h lib/libounce_core.a; do
    [[ -s "$DEVKITPRO/libounce/$file" ]] || fail "libounce installation is missing $file"
done
printf 'Switch 2 SDK ready in %s\n' "$DEVKITPRO"
