"""Assemble the Fabric side of a privately staged Minecraft 1.21.1 application directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
APP = "/switch/mineswitch2-client"
FABRIC = {
    "asm-9.8.jar": "876eab6a83daecad5ca67eb9fcabb063c97b5aeb8cf1fca7a989ecde17522051",
    "asm-analysis-9.8.jar": "e640732fbcd3c6271925a504f125e38384688f4dfbbf92c8622dfcee0d09edb9",
    "asm-commons-9.8.jar": "3301a1c1cb4c59fcc5292648dac1d7c5aed4c0f067dfbe88873b8cdfe77404f4",
    "asm-tree-9.8.jar": "14b7880cb7c85eed101e2710432fc3ffb83275532a6a894dc4c4095d49ad59f1",
    "asm-util-9.8.jar": "8ba0460ecb28fd0e2980e5f3ef3433a513a457bc077f81a53bdc75b587a08d15",
    "sponge-mixin-0.15.5+mixin.0.8.7.jar": "01dd2b778ed5283bce6b6b07d9690d86d956b17a7103efafad47073db1599584",
    "intermediary-1.21.1.jar": "6059157dfb4a536ec151697004f74f6004b7d346b289c2f89849e0e585aa36fa",
    "fabric-loader-0.16.14.jar": "9ed7b7f4197153ad97d71b4b9cd9148989e8f0c600934b035ce45f3ef003efc0",
}
REMAPPED = "instance/.fabric/remappedJars/minecraft-1.21.1-0.16.14/client-intermediary.jar"


def put(path, data):
    if path.exists() and path.read_bytes() == data:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(data)
        tmp = Path(temp.name)
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def compose(app, deps, profile, dist, remapped=None):
    app = app.resolve()
    manifest = json.loads((app / "vanilla-stage.json").read_bytes())
    wanted = "horizon" if profile == "switch" else "stock"
    if (manifest.get("version"), manifest.get("assetIndex"), manifest.get("javaBindings")) != ("1.21.1", "17", wanted):
        raise ValueError("Staged Java bindings/game version differ from the selected profile")
    vanilla = (app / "vanilla-classpath.txt").read_text(encoding="utf-8").splitlines()
    for line in vanilla:
        rel = PurePosixPath(line)
        if (not line or rel.is_absolute() or ".." in rel.parts or str(rel) != line or any(c in line for c in ":;\\")
                or not (app / rel).is_file()):
            raise ValueError(f"Missing or invalid staged Java classpath entry: {line!r}")
    game = app / "versions/1.21.1/1.21.1.jar"
    with game.open("rb") as stream:
        if hashlib.file_digest(stream, "sha1").hexdigest() != "30c73b1c5da787909b2f73340419fdf13b9def88":
            raise ValueError("Unexpected Minecraft 1.21.1 client")
    if game.relative_to(app).as_posix() not in vanilla:
        raise ValueError("Official client is missing from the classpath")
    if profile == "switch" and "libraries/horizon/lwjgl-3.3.3-horizon-client.jar" not in vanilla:
        raise ValueError("Switch client profile needs its static callback LWJGL binding")
    files = {Path("bootstrap.jar"): (dist / "bootstrap.jar").read_bytes(),
             Path("instance/mods/switch-client-observer.jar"): (dist / "switch-client-observer.jar").read_bytes()}
    cp = ["bootstrap.jar"]
    for name, digest in FABRIC.items():
        data = (deps / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Unexpected Fabric library: {name}")
        rel = "libraries/fabric-client/" + name
        files[Path(rel)] = data
        cp.append(rel)
    cp.extend(path for path in vanilla if not path.startswith("libraries/org/ow2/asm/"))
    if remapped is not None:
        # Supply a completed cache from this exact version after a normal Fabric PC launch.
        with zipfile.ZipFile(game) as raw, zipfile.ZipFile(remapped) as transformed:
            expected = sum(p.endswith(".class") for p in raw.namelist())
            actual = {p for p in transformed.namelist() if p.endswith(".class")}
            if (len(actual) != expected or {"net/minecraft/class_310.class", "net/minecraft/client/main/Main.class"} - actual
                    or transformed.testzip() is not None):
                raise ValueError("Invalid completed Minecraft 1.21.1 intermediary cache")
        files[Path(REMAPPED)] = remapped.read_bytes()
    for path, data in files.items():
        put(app / path, data)
    options = ["-Djava.awt.headless=true", "-Dfabric.noGui=true", "-Dorg.lwjgl.system.allocator=system",
               "-Dio.netty.transport.noNative=true", "-Djava.net.preferIPv4Stack=true"]
    if profile == "switch":
        options.insert(0, "-Djava.class.path=" + ";".join(APP + "/" + path for path in cp))
        options.append("-Dlog4j.configurationFile=" + APP + "/assets/log_configs/client-1.12.xml")
        put(app / "client.options", ("\n".join(options) + "\n").encode())
    put(app / "client-classpath.txt", ("\n".join(cp) + "\n").encode())
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path, help="The staged mineswitch2-client directory")
    parser.add_argument("fabric_deps", type=Path)
    parser.add_argument("--profile", choices=["switch", "desktop"], default="switch")
    parser.add_argument("--dist", type=Path, default=ROOT / "dist")
    parser.add_argument("--remapped-cache", type=Path)
    opts = parser.parse_args()
    print(compose(opts.app, opts.fabric_deps, opts.profile, opts.dist, opts.remapped_cache))
