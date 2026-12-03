#!/usr/bin/env bash
# Extend an already configured Switch 2 Zero build in a separate image.
set -euo pipefail

fail() { printf '%s\n' "$*" >&2; exit 1; }
[[ $# == 2 ]] || fail "Usage: bash fabric-game-image.sh /path/to/patched/mineswitch fabric|prelaunch|client"
repo=$(cd -- "$1" && pwd -P)
profile=$2
case "$profile" in
    fabric|prelaunch|client) ;;
    *) fail "Choose fabric for loader discovery, prelaunch for the client hook, or client for the full JDK." ;;
esac
revision=6d7a397f8553b48171b13c666b13b14b0990f103
[[ $(git -C "$repo" rev-parse HEAD) == "$revision" ]] || fail "Expected MineSwitch revision $revision"
git -C "$repo" diff --quiet "$revision" -- minecraft/module-policy.json runtime/modules-minecraft-1.21.1.txt ||
    fail "The Minecraft profile differs from the pinned upstream copy."
export DEVKITPRO=${DEVKITPRO:-"$repo/.toolchain/opt/devkitpro"}
export DEVKITA64=${DEVKITA64:-"$DEVKITPRO/devkitA64"}
export MINESWITCH_BOOT_JDK=${MINESWITCH_BOOT_JDK:-${JAVA_HOME:-/usr/lib/jvm/java-21-openjdk-amd64}}
export MINESWITCH_JDK_SOURCE="$repo/.upstream/openjdk21"
export MINESWITCH_JDK_CONF=switch2-aarch64-zero-release
export MINESWITCH_JVM_VARIANT=zero
export MINESWITCH_LIBFFI="$repo/.research/vm-probe-libffi-switch2/stage"
export MINESWITCH_GENERATED_DIR="$repo/runtime/generated-switch2-$profile"
export MINESWITCH_NATIVE_SPECS=none
[[ -s "$MINESWITCH_JDK_SOURCE/build/$MINESWITCH_JDK_CONF/spec.gmk" ]] ||
    fail "Run the base Java 21 Switch 2 build first."
[[ -x "$MINESWITCH_BOOT_JDK/bin/jlink" ]] || fail "Set MINESWITCH_BOOT_JDK to a Linux JDK 21."
if [[ "$profile" == fabric ]]; then
    export MINESWITCH_MODULES=java.base,java.logging,jdk.zipfs
elif [[ "$profile" == prelaunch ]]; then
    export MINESWITCH_MODULES=java.base,java.logging,jdk.zipfs,java.sql,java.compiler
else
    unset MINESWITCH_MODULES
    export MINESWITCH_MODULES_FILE="$repo/runtime/modules-minecraft-1.21.1.txt"
fi
cd -- "$repo"
bash runtime/build-image.sh
python3 - "$profile" "$MINESWITCH_GENERATED_DIR" <<'PY'
import json
from pathlib import Path
import sys

profile, folder = sys.argv[1], Path(sys.argv[2])
manifest = json.loads((folder / "module-image.json").read_text())
registry = json.loads((folder / "native_registry.json").read_text())
modules = set(manifest["module_closure"])
if manifest["platform"] != "horizon-aarch64" or registry["jvm_variant"] != "zero":
    sys.exit("Expected a Horizon AArch64 Zero image.")
if modules != set(registry["modules"]) or not {"java.base", "java.logging", "jdk.zipfs"} <= modules:
    sys.exit("The module image and native registry must cover logging and the ZIP filesystem.")
for lib in registry["libraries"]:
    if not Path(lib["archive"]).is_file():
        sys.exit(f'Missing target archive for {lib["name"]}')
if profile == "client":
    policy = json.loads(Path("minecraft/module-policy.json").read_text())
    boot_roots = set(policy["boot_roots"])
    if not boot_roots <= modules or boot_roots & policy["excluded_boot_modules"].keys():
        sys.exit("Target image does not satisfy Minecraft's boot-module policy.")
    options = policy["vm_options"]
elif profile == "prelaunch":
    expected = {"java.base", "java.logging", "jdk.zipfs", "java.sql", "java.compiler"}
    if set(manifest["requested_roots"]) != expected or not expected <= modules:
        sys.exit("Prelaunch runtime does not contain the expected roots.")
    if {"java.desktop", "jdk.jfr"} & modules:
        sys.exit("Unexpected desktop or JFR module in the small prelaunch profile.")
    options = ["--add-modules=" + ",".join(sorted(expected))]
else:
    options = ["--add-modules=java.logging,jdk.zipfs"]
(folder / "module-options.txt").write_text("\n".join(options) + "\n", encoding="utf-8")
print(f"Built the {profile} JDK image with {len(modules)} modules at {folder}")
PY
