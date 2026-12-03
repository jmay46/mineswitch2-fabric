"""Prepare a complete private SD directory for the Switch 2 Fabric client."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

KIT = Path(__file__).resolve().parent.parent
APP = Path("switch/mineswitch2-client")
DEFAULT_PACK = KIT / "assembly/packs/MineSwitch2-Starter-1.21.1.mrpack"
PINNED = {"minecraft": "1.21.1", "fabric-loader": "0.16.14"}
IMPORT = runpy.run_path(str(KIT / "assembly/prepare_pack.py"))["prepare"]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@contextmanager
def exclusive(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            if not lock.tell():
                lock.write(b"0")
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def local_caches(work):
    profile = Path.home()
    appdata = Path(os.environ.get("APPDATA", profile))
    defaults = [
        appdata / ".minecraft", profile / ".minecraft", profile / "curseforge/minecraft/Install",
        work / "game-client-stage/private", work / "game-stage/private",
        work / "game-render-stage/target/switch/mineswitch2-game-render",
    ]
    return [p for p in defaults if p.is_dir()]


def import_instance(pack, app):
    with ZipFile(pack) as z:
        index = json.loads(z.read("modrinth.index.json"))
    if index.get("dependencies") != PINNED:
        raise ValueError(f"This build requires Minecraft 1.21.1 and Fabric Loader 0.16.14; the pack requests {index.get('dependencies')}")
    checksum = digest(pack)
    instance = app / "instance"
    receipt = instance / ".mineswitch-pack.json"
    if instance.exists():
        if not receipt.is_file() or json.loads(receipt.read_text())["archiveSha256"] != checksum:
            raise ValueError("This staging folder already has a different instance. Choose a fresh --sd-root to keep it.")
        manifest = json.loads(receipt.read_text())
        for name, expected in manifest["mods"].items():
            p = instance / name
            if not p.is_file() or digest(p) != expected:
                raise ValueError(f"Pack file has changed: {name}. Choose a fresh staging folder to reinstall.")
        return manifest
    app.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=app) as tmp:
        dst = Path(tmp) / "instance"
        imported = IMPORT(pack, dst)
        if (dst / receipt.name).exists() or (dst / "mods/switch-client-observer.jar").exists():
            raise ValueError("The supplied pack already contains a file reserved for the client progress mod.")
        options = dst / "options.txt"
        if not options.exists():
            options.write_text("version:3955\nonboardAccessibility:false\nrenderDistance:4\nsimulationDistance:5\n"
                               "maxFps:30\ngraphicsMode:0\nmipmapLevels:0\nrenderClouds:false\n"
                               "guiScale:2\nfullscreen:false\npauseOnLostFocus:false\n", encoding="utf-8")
        mods = {p.relative_to(dst).as_posix(): digest(p) for p in sorted((dst / "mods").glob("*.jar"))}
        manifest = {"archiveSha256": checksum, "name": imported["name"], "mods": mods}
        (dst / receipt.name).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        dst.rename(instance)
    return manifest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sd-root", type=Path, default=KIT / "prepared-sd")
    p.add_argument("--pack", type=Path, default=DEFAULT_PACK)
    p.add_argument("--minecraft-dir", type=Path, action="append", default=[])
    p.add_argument("--work", type=Path, default=Path.home()/"Documents/Codex/2026-11-29/new-chat/work",
                   help="Previous local MineSwitch project for reusable assets and Fabric cache")
    p.add_argument("--offline", action="store_true", help="Only use existing files for game assets")
    p.add_argument("--install", action="store_true", help="Copy the verified staging folder to the connected Windows MTP device")
    args = p.parse_args()
    if args.install and os.name != "nt":
        p.error("USB installation uses Windows MTP. Prepare the SD directory here or run the installer on Windows.")
    if sys.version_info < (3, 11):
        p.error("Python 3.11 or newer is required.")
    root = args.sd_root.resolve()
    app = root / APP
    runtime = KIT / "runtime"
    # Validate published native/Java components before starting any game download.
    hashes = json.loads((KIT / "runtime-checksums.json").read_bytes())
    for name, expected in hashes.items():
        if digest(KIT / name) != expected:
            raise ValueError(f"The kit file {name} failed verification.")
    with exclusive(root.parent / ("." + root.name + ".mineswitch.lock")):
        pack = import_instance(args.pack, app)
        print("Pack:", pack["name"], "-", len(pack["mods"]), "mod JAR(s)", flush=True)
        cmd = [sys.executable, str(KIT/"assets-next/stage_assets.py"), "--sd-root", str(root),
               "--horizon-bindings", str(runtime / "bindings"), "--horizon-core",
               str(runtime/"bindings/lwjgl-3.3.3-horizon-client.jar")]
        for cache in args.minecraft_dir + local_caches(args.work):
            cmd.extend(["--minecraft-dir", str(cache)])
        if not args.offline:
            cmd.append("--fetch-missing")
        subprocess.run(cmd, check=True)
        compose = runpy.run_path(str(KIT/"client-next/assemble.py"))["compose"]
        remaps = [args.work/"game-render-stage/target/switch/mineswitch2-game-render/.fabric/remappedJars/minecraft-1.21.1-0.16.14/client-intermediary.jar",
                  args.work/"game-stage/private/client-intermediary-local.jar"]
        remap = next((f for f in remaps if f.is_file()), None)
        compose(app, runtime/"fabric", "switch", KIT/"client-next/dist", remap)
        target = app / "mineswitch2-client.nro"
        with tempfile.TemporaryDirectory(dir=app) as tmp:
            staged = Path(tmp)/target.name
            shutil.copyfile(runtime/target.name, staged)
            if digest(staged) != hashes["runtime/" + target.name]:
                raise ValueError("Native launcher copy failed verification.")
            staged.replace(target)
    print(f"SD package ready at {app}", flush=True)
    if args.install:
        subprocess.run(["powershell.exe", "-NoProfile", "-File", str(KIT/"Install-on-Switch.ps1"),
                        "-SdRoot", str(root)], check=True)


if __name__ == "__main__":
    main()
