"""Prepare a fresh Fabric client instance from a Modrinth modpack on the PC."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import stat
import tempfile
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile


SOURCES = {"cdn.modrinth.com", "github.com", "raw.githubusercontent.com", "gitlab.com"}
REDIRECTS = SOURCES | {"objects.githubusercontent.com", "release-assets.githubusercontent.com"}
RESERVED = {"con", "prn", "aux", "nul", "conin$", "conout$"}
RESERVED.update(f"{name}{i}" for name in ("com", "lpt") for i in "123456789¹²³")


def check_url(url, hosts):
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.hostname not in hosts or parsed.username is not None
            or parsed.password is not None or parsed.port not in (443, None)):
        raise ValueError(f"Unsupported download origin: {parsed.hostname}")
    return url


class PublicRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, check_url(newurl, REDIRECTS))


def relative_parts(name):
    parts = name.split("/")
    for part in parts:
        if (not part or part in (".", "..") or part.endswith((" ", "."))
                or re.search(r'[\x00-\x1f<>:"\\|?*]', part)
                or part.split(".")[0].casefold() in RESERVED):
            raise ValueError(f"Invalid client path: {name!r}")
    return parts


def fetch(entry, target):
    size = entry["fileSize"]
    hashes = entry["hashes"]
    if type(size) is not int or size < 0:
        raise ValueError(f"Invalid size for {entry['path']}")
    for alg, length in (("sha1", 40), ("sha512", 128)):
        if not re.fullmatch(f"[0-9a-fA-F]{{{length}}}", hashes[alg]):
            raise ValueError(f"Invalid {alg} for {entry['path']}")
    opener = build_opener(PublicRedirect())
    errors = []
    for url in entry["downloads"]:
        try:
            request = Request(check_url(url, SOURCES), headers={"User-Agent": "MineSwitch2-Pack-Prep/0.1"})
            with opener.open(request, timeout=45) as source, target.open("wb") as sink:
                sha1, sha512, total = hashlib.sha1(), hashlib.sha512(), 0
                while chunk := source.read(256 * 1024):
                    total += len(chunk)
                    if total > size:
                        raise ValueError("response exceeded declared size")
                    sha1.update(chunk)
                    sha512.update(chunk)
                    sink.write(chunk)
            if (total != size or sha1.hexdigest() != hashes["sha1"].lower()
                    or sha512.hexdigest() != hashes["sha512"].lower()):
                raise ValueError("size or checksum mismatch")
            return
        except (URLError, TimeoutError, ValueError, ConnectionError) as error:
            errors.append(str(error))
    raise ValueError(f"Could not verify {entry['path']}: " + "; ".join(errors))


def prepare(pack, destination, include_optional=False):
    destination = Path(destination).absolute()
    if destination.exists():
        raise FileExistsError(f"Choose a new instance directory: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(pack) as archive, tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        root = Path(temporary) / "instance"
        root.mkdir()
        names = archive.namelist()
        if names.count("modrinth.index.json") != 1:
            raise ValueError("Expected one modrinth.index.json at the archive root")
        index = json.loads(archive.read("modrinth.index.json").decode("utf-8"))
        if index["game"] != "minecraft" or index["formatVersion"] != 1:
            raise ValueError("Expected a Minecraft Modrinth format 1 modpack")
        dependencies = index["dependencies"]
        if set(dependencies) != {"minecraft", "fabric-loader"} or not all(dependencies.values()):
            raise ValueError(f"This client preparer supports Minecraft with Fabric Loader; got {dependencies}")

        # Reject aliases on FAT/exFAT and Windows, including in parent directories.
        spelling = {}
        def target_for(name):
            parts = relative_parts(name)
            for level in range(1, len(parts) + 1):
                prefix = "/".join(parts[:level])
                if spelling.setdefault(prefix.casefold(), prefix) != prefix:
                    raise ValueError(f"Conflicting filename case in {name!r}")
            path = root.joinpath(*parts)
            path.parent.mkdir(parents=True, exist_ok=True)
            return path

        seen = set()
        downloaded = 0
        for entry in index["files"]:
            client = entry.get("env", {}).get("client", "required")
            if client not in ("required", "unsupported", "optional"):
                raise ValueError(f"Unknown client support value: {client!r}")
            if client == "unsupported" or (client == "optional" and not include_optional):
                continue
            name = entry["path"]
            if name in seen:
                raise ValueError(f"Repeated download path: {name!r}")
            seen.add(name)
            fetch(entry, target_for(name))
            downloaded += 1

        overrides = 0
        for prefix in ("overrides/", "client-overrides/"):
            seen.clear()
            for item in archive.infolist():
                if not item.filename.startswith(prefix) or item.is_dir():
                    continue
                if stat.S_ISLNK(item.external_attr >> 16) or item.filename in seen:
                    raise ValueError(f"Invalid override: {item.filename!r}")
                seen.add(item.filename)
                target = target_for(item.filename[len(prefix):])
                with archive.open(item) as source, target.open("wb") as sink:
                    shutil.copyfileobj(source, sink)
                overrides += 1
        root.rename(destination)
    return {"name": index["name"], "dependencies": dependencies,
            "downloads": downloaded, "overrides": overrides, "path": str(destination)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    parser.add_argument("destination", type=Path, help="new instance directory")
    parser.add_argument("--include-optional", action="store_true", help="also install optional client files")
    args = parser.parse_args()
    print(json.dumps(prepare(args.pack, args.destination, args.include_optional), indent=2))
