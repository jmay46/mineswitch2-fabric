#!/usr/bin/env bash
# Print the path to a private, pinned Switch 2 EGL/OpenGL prefix.
set -euo pipefail

fail() { printf '%s\n' "$*" >&2; exit 1; }
[[ $# == 1 ]] || fail "Usage: bash fabric-graphics-sdk.sh /path/to/mineswitch"
repo=$(cd -- "$1" && pwd -P)
sdk=${DEVKITPRO:-"$repo/.toolchain/opt/devkitpro"}
[[ -f "$sdk/libounce/lib/libounce_core.a" ]] || fail "Build the Switch 2 base SDK first."

version=20261123.1
package="ouncevk-$version-1-any.pkg.tar.zst"
sha=c2ee3f72e5d30e745eff5b82efdaeac1ffdcfd590a1cf63bac9ecc6f9507654a
cache="$repo/.toolchain/graphics-$version"
prefix="$cache/prefix"
mkdir -p -- "$cache"
exec 9>"$cache/stage.lock"
flock 9

if [[ -f "$prefix/.files.sha256" ]] && (cd "$prefix" && sha256sum -c --quiet .files.sha256); then
    printf '%s\n' "$prefix"
    exit 0
fi

stage=$(mktemp -d "$cache/stage.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
archive=${MINESWITCH_GRAPHICS_PACKAGE:-"$cache/$package"}
if [[ -n ${MINESWITCH_GRAPHICS_PACKAGE:-} ]]; then
    [[ -f "$archive" ]] || fail "Missing local OunceVK package: $archive"
fi
if [[ ! -f "$archive" ]]; then
    python3 - "$stage/download" "$package" <<'PY'
from pathlib import Path
import shutil
import sys
from urllib.request import Request, urlopen

out, name = sys.argv[1:]
url = "https://github.com/ouncebrew/ouncevk/releases/download/20261123.1/" + name
with urlopen(Request(url, headers={"User-Agent": "MineSwitch2-graphics-builder"}), timeout=90) as response:
    with Path(out).open("wb") as target:
        shutil.copyfileobj(response, target)
PY
    printf '%s  %s\n' "$sha" "$stage/download" | sha256sum --check --status ||
        fail "Downloaded OunceVK archive failed its pinned SHA-256."
    mv -- "$stage/download" "$archive"
fi
printf '%s  %s\n' "$sha" "$archive" | sha256sum --check --status ||
    fail "OunceVK package checksum mismatch: $archive"

if command -v zstd >/dev/null; then
    zstd -qdc -- "$archive" | tar -xf - -C "$stage" --no-same-owner
elif [[ -x /usr/lib/apt/apt-helper ]]; then
    /usr/lib/apt/apt-helper cat-file "$archive" | tar -xf - -C "$stage" --no-same-owner
else
    fail "Install zstd or use Ubuntu's apt-helper to read the OunceVK package."
fi
extracted="$stage/opt/devkitpro/portlibs/switch2"
for file in include/EGL/egl.h include/GL/glcorearb.h lib/libEGL.a lib/libouncevk-gl.a; do
    [[ -s "$extracted/$file" ]] || fail "The OunceVK package is missing $file"
done
grep -Fq -- '-louncevk-gl' "$extracted/lib/libEGL.a" ||
    fail "The EGL linker script does not select the Switch 2 GL driver."
(cd "$extracted" && find include lib -type f -print0 | sort -z | xargs -0 sha256sum > .files.sha256)
if [[ -e "$prefix" ]]; then mv -- "$prefix" "$stage/previous-prefix"; fi
mv -- "$extracted" "$prefix"
printf '%s\n' "$prefix"
