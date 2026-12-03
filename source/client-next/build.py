"""Compile the normal client bootstrap and optional frame observer using the real Fabric artifacts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
LOADER = "fabric-loader-0.16.14.jar"
MIXIN = "sponge-mixin-0.15.5+mixin.0.8.7.jar"
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("fabric_deps", type=Path)
p.add_argument("--out", type=Path, default=ROOT / "dist")
args = p.parse_args()
out = args.out
out.mkdir(parents=True, exist_ok=True)
jars = []
for name, required in [(LOADER, "9ed7b7f4197153ad97d71b4b9cd9148989e8f0c600934b035ce45f3ef003efc0"),
                       (MIXIN, "01dd2b778ed5283bce6b6b07d9690d86d956b17a7103efafad47073db1599584")]:
    path = args.fabric_deps / name
    if hashlib.sha256(path.read_bytes()).hexdigest() != required:
        raise ValueError(f"Unexpected {name}")
    jars.append(path)


def zip_to(file, entries):
    with zipfile.ZipFile(file, "w") as z:
        for name, data in sorted(entries.items()):
            z.writestr(zipfile.ZipInfo(name), data)

with tempfile.TemporaryDirectory(dir=out) as tmp:
    classes = Path(tmp)
    # Some Java 21 distributions carry the standard compiler module without a separate javac binary.
    subprocess.run(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none", "-source", "21", "-target", "21", "-g:none",
                    "-cp", os.pathsep.join(map(str, jars)), "-d", classes, *sorted((ROOT / "src").rglob("*.java"))],
                   check=True)
    zip_to(out / "bootstrap.jar", {"probe/Bootstrap.class": (classes / "probe/Bootstrap.class").read_bytes()})
    files = {c.relative_to(classes).as_posix(): c.read_bytes() for c in (classes / "wonderworks").rglob("*.class")}
    files.update({path.name: path.read_bytes() for path in (ROOT / "metadata").glob("*.json")})
    mod = out / "switch-client-observer.jar"
    zip_to(mod, files)
    index = {"formatVersion": 1, "game": "minecraft", "versionId": "0.1.0", "name": "Switch Client Observer",
             "files": [], "dependencies": {"minecraft": "1.21.1", "fabric-loader": "0.16.14"}}
    zip_to(out / "Switch-Client-Observer-1.21.1.mrpack", {"modrinth.index.json": json.dumps(index).encode(),
                       "overrides/mods/switch-client-observer.jar": mod.read_bytes()})
