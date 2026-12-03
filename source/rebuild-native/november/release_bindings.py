"""Read the published MineSwitch Java binding jars from its application resources."""
import argparse
import hashlib
import io
from pathlib import Path
import shutil
import struct
from urllib.request import Request, urlopen
import zipfile


RELEASE = "https://github.com/gentooenjoyer123/mineswitch/releases/download/2/MineSwitch.nro"
RELEASE_HASH = "af7c3665d6f398a93a72ca700bd72901290ee91b4b81867704d5a69e9060c2e2"
CLASSES = {
    "lwjgl": "org/lwjgl/system/HorizonLibrary.class",
    "lwjgl-opengl": "org/lwjgl/opengl/GL.class",
    "lwjgl-openal": "org/lwjgl/openal/ALC.class",
}


def resource_files(file):
    """Yield RomFS path, absolute offset and size for files in the NRO."""
    file.seek(0, 2)
    total = file.tell()
    file.seek(0x10)
    if file.read(4) != b"NRO0":
        raise ValueError("Missing NRO header")
    file.seek(0x18)
    assets, = struct.unpack("<I", file.read(4))
    file.seek(assets)
    if file.read(4) != b"ASET":
        raise ValueError("Missing NRO asset header")
    file.seek(assets + 40)
    relative, size = struct.unpack("<QQ", file.read(16))
    start = assets + relative
    if size < 80 or start + size > total:
        raise ValueError("Invalid RomFS section")
    file.seek(start)
    header, _, _, directory, dir_size, _, _, files, file_size, data = struct.unpack("<10Q", file.read(80))
    if header != 80 or directory + dir_size > size or files + file_size > size or data > size:
        raise ValueError("Invalid RomFS tables")
    file.seek(start + directory)
    dirs = file.read(dir_size)
    file.seek(start + files)
    entries = file.read(file_size)

    def parents(offset):
        parts, visited = [], set()
        while offset:
            if offset in visited or offset + 24 > len(dirs):
                raise ValueError("Invalid parent directory")
            visited.add(offset)
            parent, _, _, _, _, length = struct.unpack_from("<6I", dirs, offset)
            if offset + 24 + length > len(dirs):
                raise ValueError("Invalid directory name")
            parts.append(dirs[offset + 24:offset + 24 + length].decode("utf-8"))
            offset = parent
        return list(reversed(parts))

    offset = 0
    while offset < len(entries):
        parent, _, position, length, _, name_length = struct.unpack_from("<IIQQII", entries, offset)
        end = offset + 32 + name_length
        if end > len(entries) or data + position + length > size:
            raise ValueError("Invalid RomFS file entry")
        name = entries[offset + 32:end].decode("utf-8")
        yield "/".join([*parents(parent), name]), start + data + position, length
        offset = (end + 3) & ~3


def export(source, target):
    expected = {f"jdk/mineswitch/libraries/{name}-3.3.3-horizon.jar": (name, cls)
                for name, cls in CLASSES.items()}
    result = {}
    with source.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != RELEASE_HASH:
            raise ValueError("The NRO differs from the pinned MineSwitch release 2")
        for path, offset, size in resource_files(stream):
            if path not in expected:
                continue
            name, cls = expected[path]
            if name in result:
                raise ValueError(f"Duplicate resource {name}")
            stream.seek(offset)
            payload = stream.read(size)
            with zipfile.ZipFile(io.BytesIO(payload)) as jar:
                if jar.testzip() is not None or cls not in jar.namelist():
                    raise ValueError(f"Invalid Horizon binding in {path}")
            result[name] = payload
    if set(result) != set(CLASSES):
        raise ValueError(f"The release is missing {sorted(set(CLASSES) - set(result))}")
    target.mkdir(parents=True, exist_ok=True)
    for name, payload in result.items():
        dest = target / f"{name}-3.3.3-horizon.jar"
        dest.write_bytes(payload)
        print(hashlib.sha256(payload).hexdigest(), dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--nro", type=Path, help="Use a local copy of MineSwitch release 2")
    args = parser.parse_args()
    source = args.nro
    if source is None:
        args.output.mkdir(parents=True, exist_ok=True)
        source = args.output / "MineSwitch-release2.nro"
        if not source.exists():
            temp = source.with_suffix(".partial")
            try:
                with urlopen(Request(RELEASE, headers={"User-Agent": "MineSwitch2-builder"}), timeout=90) as response:
                    with temp.open("wb") as output:
                        shutil.copyfileobj(response, output)
                with temp.open("rb") as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != RELEASE_HASH:
                        raise ValueError("Downloaded application archive failed SHA-256 validation")
                temp.replace(source)
            finally:
                temp.unlink(missing_ok=True)
    export(source, args.output)
