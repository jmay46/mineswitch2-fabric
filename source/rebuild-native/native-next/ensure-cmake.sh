#!/usr/bin/env bash
# Extract the manylinux CMake distribution into this build's private cache.
set -euo pipefail
cache=${1:?expected build cache}
stage=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
folder="$cache/cmake-3.31.6"
if [[ ! -x "$folder/bin/cmake" ]]; then
    [[ $(uname -sm) == "Linux x86_64" ]] || { echo 'This CMake fallback requires x86-64 Ubuntu.' >&2; exit 1; }
    python3 - "$folder" "$stage/.cache" <<'PY'
from hashlib import sha256
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

destination, local_cache = map(Path, sys.argv[1:])
filename = "cmake-3.31.6-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl"
url = "https://files.pythonhosted.org/packages/59/e8/096984b89133681533650b9078c5ed1c5c9b534e869b5487f22d4de1935c/" + filename
expected = "1c8b05df0602365da91ee6a3336fe57525b137706c4ab5675498f662ae1dbcec"
with TemporaryDirectory(dir=destination.parent) as temp:
    root = Path(temp)
    wheel = local_cache / filename
    if not wheel.is_file():
        wheel = root / filename
        with urlopen(url, timeout=120) as response, wheel.open("wb") as out:
            shutil.copyfileobj(response, out)
    if sha256(wheel.read_bytes()).hexdigest() != expected:
        raise SystemExit("CMake wheel failed SHA-256 verification")
    with ZipFile(wheel) as archive:
        for entry in archive.infolist():
            if not entry.filename.startswith("cmake/data/") or entry.is_dir():
                continue
            relative = Path(entry.filename.removeprefix("cmake/data/"))
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("Unexpected CMake distribution path")
            target = root / "distribution" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as data, target.open("wb") as out:
                shutil.copyfileobj(data, out)
            if entry.external_attr >> 16 & 0o111 or relative.parts[0] == "bin":
                target.chmod(0o755)
    extracted = root / "distribution"
    if not (extracted / "bin/cmake").is_file() or not (extracted / "share/cmake-3.31/Modules/CMake.cmake").is_file():
        raise SystemExit("Incomplete CMake wheel")
    extracted.rename(destination)
PY
fi
"$folder/bin/cmake" --version >&2
printf '%s\n' "$folder/bin/cmake"
