#!/usr/bin/env python3
"""Prepare the official private Minecraft 1.21.1 data tree for MineSwitch 2."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import tempfile
import time
from urllib import error, request

APP = "switch/mineswitch2-client"
VERSION = "1.21.1"
PIN = "dfd8a7b2515a97eeea2c32af7645bc7794911eec"
INDEX_PIN = "4fc3285e30475a125296ed16c2c79a7a9bc3668c"
GAME = f"versions/{VERSION}/{VERSION}.jar"
METADATA = f"versions/{VERSION}/{VERSION}.json"
INDEX = "assets/indexes/17.json"
CLASSPATH = "vanilla-classpath.txt"
HORIZON = {
    "lwjgl": "6faf84933e1e22441947043dca3a443ab6bd5ba8824a5424988129641f9d6214",
    "lwjgl-opengl": "51fcb4710c33bc4ad637bc8edf2bbd86966445f08584fb1bc4a4d10e206bb6a6",
    "lwjgl-openal": "735014d456175fd61ca4049309d6ec724748468906efda17b90421b955d29e14",
}


def default_cache():
    if sys.platform == "win32" and os.environ.get("APPDATA"):
        return Path(os.environ["APPDATA"]) / ".minecraft"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/minecraft"
    return Path.home() / ".minecraft"


@dataclass(frozen=True)
class File:
    path: str
    digest: str
    size: int | None
    url: str | None = None
    aliases: tuple = ()


def matches(path, item):
    if not path.is_file() or (item.size is not None and path.stat().st_size != item.size):
        return False
    algo = "sha1" if len(item.digest) == 40 else "sha256"
    with path.open("rb") as source:
        return hashlib.file_digest(source, algo).hexdigest() == item.digest


def install(item, destination, caches, download, check):
    target = destination / item.path
    if not target.resolve().is_relative_to(destination.resolve()):
        raise ValueError(f"{item.path} resolves outside the target directory")
    if matches(target, item):
        return "verified"
    if check:
        raise FileNotFoundError(f"Missing or invalid {item.path}")
    sources = (root / candidate for root in caches for candidate in (item.path, *item.aliases))
    local = next((p for p in sources if matches(p, item)), None)
    if local is None and not (download and item.url):
        raise FileNotFoundError(f"Missing or invalid {item.path}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".stage-", delete=False) as tmp:
        pending = Path(tmp.name)
    try:
        if local is not None:
            shutil.copyfile(local, pending)
        else:
            for attempt in range(3):
                try:
                    with request.urlopen(item.url, timeout=45) as response, pending.open("wb") as output:
                        shutil.copyfileobj(response, output, length=256 * 1024)
                    if not matches(pending, item):
                        raise OSError(f"Digest or size mismatch for {item.path}")
                    break
                except (OSError, error.URLError) as problem:
                    if attempt == 2:
                        raise OSError(f"{item.path}: {problem}") from problem
                    time.sleep(1 + attempt)
        if local is not None and not matches(pending, item):
            raise OSError(f"Local file changed while copying {item.path}")
        os.replace(pending, target)
        return "copied" if local is not None else "downloaded"
    finally:
        pending.unlink(missing_ok=True)


def allowed(rules):
    # Minecraft 1.21.1's rules only name an OS; Horizon matches no desktop OS.
    result = not rules
    for rule in rules:
        if set(rule) - {"os", "action"} or set(rule.get("os", {})) - {"name"} or rule["action"] not in {"allow", "disallow"}:
            raise ValueError(f"Unsupported pinned library rule {rule!r}")
        if rule.get("os", {}).get("name", "horizon") == "horizon":
            result = rule["action"] == "allow"
    return result


def descriptor(path, artifact, aliases=()):
    rel = PurePosixPath(path)
    if rel.is_absolute() or ".." in rel.parts or "\\" in path or not re.fullmatch("[a-f0-9]{40}", artifact["sha1"]):
        raise ValueError(f"Invalid manifest artifact {path}")
    return File(path, artifact["sha1"], artifact["size"], artifact["url"], aliases)


def create_plan(version, index, profile):
    if (version["id"], version["javaVersion"]["majorVersion"], version["downloads"]["client"]["sha1"]) != (
            VERSION, 21, "30c73b1c5da787909b2f73340419fdf13b9def88"):
        raise ValueError("Unexpected Minecraft client identity")
    files = [descriptor(GAME, version["downloads"]["client"], ("client-1.21.1.jar", "client.jar"))]
    cp = [GAME]
    for lib in version["libraries"]:
        if not allowed(lib.get("rules", [])):
            continue
        group, name, ver, *classifiers = lib["name"].split(":")
        if classifiers:
            raise ValueError(f"Unexpected applicable classifier {lib['name']}")
        if profile == "horizon" and group == "org.lwjgl" and name in HORIZON:
            filename = f"{name}-{ver}-horizon-client.jar" if name == "lwjgl" else f"{name}-{ver}-horizon.jar"
            path = "libraries/horizon/" + filename
            files.append(File(path, HORIZON[name], None, aliases=(filename,)))
        else:
            artifact = lib["downloads"]["artifact"]
            path = "libraries/" + artifact["path"]
            files.append(descriptor(path, artifact))
        cp.append(path)
    config = version["logging"]["client"]["file"]
    files.append(descriptor("assets/log_configs/" + config["id"], config, ("logging/" + config["id"],)))
    sizes = {}
    for obj in index["objects"].values():
        digest, size = obj["hash"], obj["size"]
        if not re.fullmatch("[a-f0-9]{40}", digest) or size < 0 or size != sizes.setdefault(digest, size):
            raise ValueError("Invalid Mojang asset index entry")
    for digest, size in sizes.items():
        key = digest[:2] + "/" + digest
        files.append(File("assets/objects/" + key, digest, size, "https://resources.download.minecraft.net/" + key))
    if len(set(cp)) != len(cp) or len({file.path for file in files}) != len(files):
        raise ValueError("Duplicate target path or classpath entry")
    return files, cp, sizes


def write_output(path, data, check):
    encoded = data.encode()
    if path.is_file() and path.read_bytes() == encoded:
        return
    if check:
        raise ValueError(f"Missing or stale {path.name}")
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".stage-", delete=False) as file:
        pending = Path(file.name)
        file.write(encoded)
    try:
        os.replace(pending, path)
    finally:
        pending.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sd-root", required=True, type=Path, help="Private staging root containing switch/")
    parser.add_argument("--minecraft-dir", action="append", type=Path, default=[], help="Existing .minecraft or shared launcher cache; repeatable")
    parser.add_argument("--horizon-bindings", type=Path, help="Switch 2 bindings directory with pinned OpenGL, OpenAL and optionally client core")
    parser.add_argument("--horizon-core", type=Path, help="Verified callback-enabled client core jar when located separately")
    parser.add_argument("--fetch-missing", action="store_true", help="Fetch missing files only from their pinned official sources")
    parser.add_argument("--check", action="store_true", help="Fully verify a previously staged tree without modifying it")
    parser.add_argument("--plan", action="store_true", help="Read the version and index; report the inventory before staging the game")
    parser.add_argument("--workers", type=int, default=12, choices=range(1,65), metavar="1-64")
    opts = parser.parse_args()
    if opts.check and (opts.fetch_missing or opts.plan):
        parser.error("--check is read-only and cannot be combined with --fetch-missing or --plan")
    target = opts.sd_root.resolve() / APP
    caches = [p.resolve() for p in (opts.minecraft_dir or [default_cache()])]
    if opts.horizon_bindings:
        caches.insert(0, opts.horizon_bindings.resolve())
    if opts.horizon_core:
        if not opts.horizon_bindings:
            parser.error("--horizon-core requires --horizon-bindings")
        if opts.horizon_core.name != "lwjgl-3.3.3-horizon-client.jar" or not matches(opts.horizon_core, File("", HORIZON["lwjgl"], None)):
            parser.error("--horizon-core must name the exact verified lwjgl-3.3.3-horizon-client.jar")
        caches.insert(0, opts.horizon_core.resolve().parent)
    profile = "horizon" if opts.horizon_bindings else "stock"
    summary = target / "vanilla-stage.json"
    if opts.check and not opts.horizon_bindings and summary.is_file():
        profile = json.loads(summary.read_bytes())["javaBindings"]
        if profile not in {"horizon", "stock"}:
            raise ValueError("Unknown staged Java binding profile")
    metadata = File(METADATA, PIN, 38472, f"https://piston-meta.mojang.com/v1/packages/{PIN}/1.21.1.json", ("1.21.1.json", "version.json"))
    install(metadata, target, caches, opts.fetch_missing, opts.check)
    version = json.loads((target / METADATA).read_bytes())
    index_meta = version["assetIndex"]
    if (index_meta["id"], index_meta["sha1"]) != ("17", INDEX_PIN):
        raise ValueError("Unexpected 1.21.1 asset index")
    install(descriptor(INDEX, index_meta, ("17.json",)), target, caches, opts.fetch_missing, opts.check)
    index = json.loads((target / INDEX).read_bytes())
    files, cp, objects = create_plan(version, index, profile)
    manifest = {"version":VERSION, "assetIndex":"17", "javaBindings":profile, "instance":"instance",
                "assetsDir":"assets", "client":GAME, "classpath":CLASSPATH,
                "loggingConfig":"assets/log_configs/" + version["logging"]["client"]["file"]["id"],
                "versionSha1":PIN, "assetIndexSha1":INDEX_PIN,
                "libraryCount":len(cp)-1, "logicalAssets":len(index["objects"]),
                "uniqueAssets":len(objects), "uniqueAssetBytes":sum(objects.values())}
    print(f"Minecraft {VERSION}, {profile}: {len(cp)-1} libraries, {len(index['objects'])} asset names, "
          f"{len(objects)} unique objects ({sum(objects.values()):,} bytes).", flush=True)
    if opts.plan:
        return
    counts = Counter()
    failures = []
    with ThreadPoolExecutor(max_workers=opts.workers) as pool:
        jobs = [pool.submit(install, item, target, caches, opts.fetch_missing, opts.check) for item in files]
        for number, job in enumerate(as_completed(jobs), 1):
            try:
                counts[job.result()] += 1
            except (OSError, ValueError) as problem:
                failures.append(str(problem))
            if number % 400 == 0:
                print(f"{number}/{len(files)} checked, {len(failures)} errors", flush=True)
    if failures:
        raise ValueError(f"{len(failures)} entries failed. First problems:\n" + "\n".join(sorted(failures)[:12]))
    write_output(target / CLASSPATH, "\n".join(cp) + "\n", opts.check)
    write_output(summary, json.dumps(manifest, indent=2, sort_keys=True) + "\n", opts.check)
    print(f"{target}: {dict(counts)}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as problem:
        sys.exit(str(problem))
