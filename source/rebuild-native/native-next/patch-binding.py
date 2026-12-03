"""Add a signature-aware allocation site to the known MineSwitch LWJGL binding."""
import argparse
import hashlib
import os
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory
import zipfile

ROOT = Path(__file__).resolve().parent
ORIGINAL = '8b0ce4d892443074d43f65e49ad5860d8f12db59c8cf45bb4beee6c73db3123e'
CALLBACK = 'org/lwjgl/system/Callback.class'
HELPER = 'org/lwjgl/system/GlfwStaticCallbacks.class'


def build(source, target):
    if source.resolve() == target.resolve():
        raise ValueError('Choose a separate output for the client binding')
    if hashlib.sha256(source.read_bytes()).hexdigest() != ORIGINAL:
        raise ValueError('Unexpected input SHA-256 for released Horizon core binding')
    java = which('java') or 'java'
    javac = [java, '--module', 'jdk.compiler/com.sun.tools.javac.Main']
    exports = ['--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED',
               '--add-exports=java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED']
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        work = Path(tmp)
        with zipfile.ZipFile(source) as archive:
            original = work / 'original.class'
            original.write_bytes(archive.read(CALLBACK))
            subprocess.run([*javac, *exports, '-g:none', '-d', work, ROOT / 'tools/PatchCallback.java'], check=True)
            subprocess.run([java, *exports, '-cp', work, 'PatchCallback', original, work / 'patched.class'], check=True)
            subprocess.run([*javac, '-source', '21', '-target', '21', '-g:none', '-proc:none', '-cp', source, '-d', work,
                            ROOT / 'java/org/lwjgl/system/GlfwStaticCallbacks.java'], check=True)
            files = []
            out = work / 'client.jar'
            with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as result:
                for info in archive.infolist():
                    name = info.filename
                    if name in files or name == HELPER or name.upper().endswith(('.RSA', '.SF', '.DSA')):
                        raise ValueError(f'Unexpected signed or duplicate archive member: {name}')
                    files.append(name)
                    data = (work / 'patched.class').read_bytes() if name == CALLBACK else archive.read(name)
                    result.writestr(info, data)
                member = zipfile.ZipInfo(HELPER, (1980, 1, 1, 0, 0, 0))
                member.external_attr = 0o100644 << 16
                result.writestr(member, (work / HELPER).read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(source) as old, zipfile.ZipFile(out) as new:
            if new.testzip() or set(new.namelist()) != set(old.namelist()) | {HELPER}:
                raise ValueError('Corrupt typed callback binding')
            if any(old.read(p) != new.read(p) for p in old.namelist() if p != CALLBACK):
                raise ValueError('Unexpected changes to other Java classes')
        # Resolving the methods verifies classes and their stack map frames, without initializing platform natives.
        probe = work / 'VerifyBinding.java'
        probe.write_text('class VerifyBinding { public static void main(String[] args) throws Exception { for (String n : args) Class.forName(n,false,ClassLoader.getSystemClassLoader()).getDeclaredMethods(); } }')
        subprocess.run([java, '-Xverify:all', '--class-path', out, probe, 'org.lwjgl.system.Callback',
                        'org.lwjgl.system.GlfwStaticCallbacks'], check=True)
        os.replace(out, target)
    print(f'{hashlib.sha256(target.read_bytes()).hexdigest()}  {target}')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('target', type=Path)
    a = p.parse_args()
    build(a.source, a.target)
