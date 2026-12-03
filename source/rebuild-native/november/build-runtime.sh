#!/usr/bin/env bash
# Build the interpreter-only runtime used by the headless Switch 2 experiment.
set -euo pipefail

if [[ $# != 1 ]]; then
    echo "Usage: bash build-runtime.sh /path/to/patched/mineswitch" >&2
    exit 2
fi
repo=$(cd -- "$1" && pwd)
sdk=${DEVKITPRO:?Set DEVKITPRO to a devkitPro installation with libounce}
boot=${MINESWITCH_BOOT_JDK:-${JAVA_HOME:-}}
if [[ -z "$boot" || ! -x "$boot/bin/javac" ]]; then
    echo "Set MINESWITCH_BOOT_JDK to a Linux x86_64 JDK 21." >&2
    exit 1
fi
sdk=$(cd -- "$sdk" && pwd)
boot=$(cd -- "$boot" && pwd)
if [[ ! -f "$sdk/libounce/switch2_cpu.mk" || ! -f "$sdk/libounce/switch.specs" || ! -f "$sdk/libounce/lib/libounce_core.a" ]]; then
    echo "The selected devkitPro installation needs the Switch 2 libounce package." >&2
    exit 1
fi
if ! grep -q 'MINESWITCH_SWITCH2_CPU' "$repo/runtime/configure-horizon.sh" ||
   ! grep -q 'MINESWITCH_SWITCH2_CPU' "$repo/vm-probe/bootstrap-libffi.py"; then
    echo "Apply 01-switch2-runtime.patch to the pinned MineSwitch checkout first." >&2
    exit 1
fi

# Use the CPU flags shipped with this SDK. Leave host compiler flags untouched.
cpu=$(sed -n 's/^SWITCH2_CPU[[:space:]]*:=[[:space:]]*//p' "$sdk/libounce/switch2_cpu.mk")
if [[ -z "$cpu" || "$cpu" == *$'\n'* ]]; then
    echo "Could not read the installed Switch 2 CPU configuration." >&2
    exit 1
fi
export DEVKITPRO="$sdk"
export DEVKITA64=${DEVKITA64:-"$sdk/devkitA64"}
export MINESWITCH_BOOT_JDK="$boot"
export MINESWITCH_SWITCH2_CPU="$cpu"
export MINESWITCH_JVM_VARIANT=zero
export MINESWITCH_JDK_CONF=switch2-aarch64-zero-release
export MINESWITCH_JDK_SOURCE="$repo/.upstream/openjdk21"
export MINESWITCH_GENERATED_DIR="$repo/runtime/generated-switch2-zero"
export MINESWITCH_LIBFFI="$repo/.research/vm-probe-libffi-switch2/stage"
export MINESWITCH_MODULES=java.base
export MINESWITCH_NATIVE_SPECS=none

cd -- "$repo"
# The JNI launcher links MineSwitch's newlib overlay. Check its existing SDK
# pin before downloading OpenJDK or spending time building the target image.
python3 - "$DEVKITA64" <<'PY'
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sdk = Path(sys.argv[1])
pin = json.loads(Path("runtime/memory/newlib/provenance.json").read_text())["installed_sdk"]
compiler = sdk / "bin/aarch64-none-elf-gcc"
libc = sdk / "aarch64-none-elf/lib/pic/libc.a"
if not compiler.is_file() or not libc.is_file():
    raise SystemExit(f"Missing devkitA64 compiler or PIC libc in {sdk}")
version = subprocess.check_output([compiler, "-dumpfullversion"], text=True).strip()
with libc.open("rb") as stream:
    digest = hashlib.file_digest(stream, "sha256").hexdigest()
if version != pin["gcc_version"] or digest != pin["libc_sha256"]:
    raise SystemExit(
        f"MineSwitch's launcher requires devkitA64 GCC {pin['gcc_version']} "
        f"and PIC libc SHA-256 {pin['libc_sha256']}. "
        f"The selected SDK reports {version} and {digest}."
    )
PY
python3 runtime/bootstrap-openjdk.py
python3 vm-probe/bootstrap-libffi.py
# Upstream config.guess labels WSL as a Windows build host. The compiler
# tools and boot JDK here are Linux ELF binaries, including under WSL2.
bash runtime/configure-horizon.sh --build=x86_64-pc-linux-gnu
bash runtime/build-image.sh
