"""Check a finished MineSwitch 2 probe and prepare its SD-card layout."""
import argparse
import hashlib
import io
import os
from pathlib import Path
import struct
import tempfile
import zipfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def region(data, offset, length):
    require(0 <= offset <= len(data) and 0 <= length <= len(data) - offset,
            "Truncated section or out-of-bounds file offset")
    return data[offset:offset + length]


def words(fmt, data, offset=0):
    layout = struct.Struct("<" + fmt)
    return layout.unpack(region(data, offset, layout.size))


def rom_files(rom):
    # libounce nx/include/switch/runtime/devices/romfs_dev.h
    header, dh, dhs, dt, dts, fh, fhs, ft, fts, contents = words("10Q", rom)
    require(header == 0x50 and header <= contents <= len(rom), "Invalid RomFS header")
    region(rom, dh, dhs)
    region(rom, fh, fhs)
    directories, files = region(rom, dt, dts), region(rom, ft, fts)
    root_parent, _, first_dir, first_file, _, root_name_size = words("6I", directories)
    require(root_parent == 0 and root_name_size == 0, "Invalid RomFS root directory")
    pending = [(0, "", first_dir, first_file)]
    seen_dirs, seen_files, result = {0}, set(), {}
    while pending:
        parent, prefix, first_dir, first_file = pending.pop()
        for is_dir, entry, table, visited in (
            (True, first_dir, directories, seen_dirs),
            (False, first_file, files, seen_files),
        ):
            while entry != 0xffffffff:
                require(entry not in visited, "Repeated RomFS directory or file entry")
                visited.add(entry)
                layout = "6I" if is_dir else "IIQQII"
                owner, sibling, a, b, _, size = words(layout, table, entry)
                start = entry + struct.calcsize("<" + layout)
                name = bytes(region(table, start, size)).decode("utf-8")
                require(owner == parent and name not in ("", ".", "..") and "/" not in name,
                        "Invalid RomFS name or parent")
                path = prefix + name
                if is_dir:
                    pending.append((entry, path + "/", a, b))
                else:
                    require(path not in result, f"Duplicate RomFS file {path}")
                    result[path] = region(rom, contents + a, b)
                entry = sibling
    return result


def check_runtime(rom):
    files = rom_files(rom)
    required = {"jdk/files.manifest", "jdk/lib/modules", "jdk/lib/tzdb.dat",
                "jdk/lib/security/cacerts", "jdk/conf/security/java.security"}
    require(required <= files.keys(), "Incomplete JDK runtime in embedded RomFS")
    require(bytes(files["jdk/lib/modules"][:4]) == bytes.fromhex("dadafeca"),
            "Missing little-endian JDK modules image")
    listed = set()
    for line in bytes(files["jdk/files.manifest"]).decode("utf-8").splitlines():
        digest, size, name = line.split(" ", 2)
        path = "jdk/" + name
        require(path in files and path not in listed and path != "jdk/files.manifest",
                f"Invalid runtime manifest entry {name}")
        body = files[path]
        require(str(len(body)) == size and hashlib.sha256(body).hexdigest() == digest,
                f"Embedded JDK checksum or size mismatch for {name}")
        listed.add(path)
    require(listed == {p for p in files if p.startswith("jdk/")} - {"jdk/files.manifest"},
            "JDK manifest does not cover the embedded runtime")
    return len(listed)


def check_nro(raw, markers=(b"probe/Bootstrap", b"create_vm_begin")):
    # NroStart, NroHeader, NroAssetHeader and nroGetOunceInfo from libounce
    # 00c83479fa023404d71736eaa9afe95fbfc303e8, nx/{include/switch/nro.h,
    # source/runtime/nro_ounce.c}. The OUN0 record must be in the MOD0 chain.
    data = memoryview(raw)
    require(bytes(region(data, 0x10, 4)) == b"NRO0", "Missing NRO0 header")
    size, = words("I", data, 0x18)
    require(0x80 <= size <= len(data), "Invalid NRO executable size")
    program = data[:size]
    last_end = 0
    for at in (0x20, 0x28, 0x30):
        pos, length = words("2I", program, at)
        require(length and pos >= last_end and (at != 0x20 or pos == 0),
                "Invalid NRO text, rodata or data segment")
        region(program, pos, length)
        last_end = pos + length
    mod0, = words("I", program, 4)
    require(bytes(region(program, mod0, 4)) == b"MOD0", "Missing MOD0 header")
    for i in range(8):
        magic, platform, version = words("4sII", program, mod0 + 0x1c + i * 12)
        if magic == b"OUN0":
            require((platform, version) == (2, 1), f"Wrong OUN0 platform/version {platform}/{version}")
            break
        require(magic.startswith(b"LNY"), "Missing libounce Switch 2 platform record")
    else:
        raise ValueError("Missing OUN0 record in MOD0 extension chain")
    require(all(raw.find(s, 0, size) >= 0 for s in markers),
            "Executable lacks the MineSwitch 2 probe identifiers")
    assets = data[size:]
    magic, ver, icon, iconsz, nacp, nacpsz, fs, fssz = words("4sI6Q", assets)
    require((magic, ver) == (b"ASET", 0), "Missing NRO assets")
    end = 0x38
    for pos, length in ((icon, iconsz), (nacp, nacpsz), (fs, fssz)):
        require(length and pos >= end, "Missing or overlapping NRO asset")
        region(assets, pos, length)
        end = pos + length
    require(nacpsz == 0x4000, "Invalid application metadata size")
    count = check_runtime(region(assets, fs, fssz))
    return f"OUN0 platform 2, version 1; {count} verified JDK files in {fssz:,}-byte RomFS"


def package(nro, jars, output):
    data = nro.read_bytes()
    report = check_nro(data)
    entries = {"mineswitch2-probe.nro": data}
    for jar, cls in (("bootstrap.jar", "probe/Bootstrap.class"), ("extension.jar", "extension/Token.class")):
        body = (jars / jar).read_bytes()
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            require(archive.testzip() is None, f"Invalid CRC in {jar}")
            header = archive.read(cls)[:8]
            require(header == bytes.fromhex("cafebabe00000041"), f"{jar} does not contain the Java 21 probe class")
        entries[jar] = body
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as temp:
        staging = Path(temp.name)
    try:
        with zipfile.ZipFile(staging, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, body in entries.items():
                archive.writestr("switch/mineswitch2-probe/" + name, body)
        os.replace(staging, output)
    finally:
        staging.unlink(missing_ok=True)
    print(report)
    print(f"NRO {len(data):,} bytes; SHA-256 {hashlib.sha256(data).hexdigest()}")
    print(f"SD package: {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("--nro", "--jars", "--output"):
        parser.add_argument(flag, type=Path, required=True)
    args = parser.parse_args()
    try:
        package(args.nro, args.jars, args.output)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"Package validation failed: {exc}\n")
