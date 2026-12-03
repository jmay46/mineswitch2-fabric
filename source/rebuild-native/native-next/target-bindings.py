"""Build the real pinned Horizon LWJGL core, OpenGL and STB translation units for Switch 2."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess

HERE = Path(__file__).resolve().parent
MC_REV = '6d7a397f8553b48171b13c666b13b14b0990f103'
LWJGL_REV = 'f0ec1437a6149dae00eaa27c47268e5e4efb129f'


def patched(source, root, changes):
    text = source.read_text()
    for before, after in changes:
        if text.count(before) != 1:
            raise ValueError(f'Unsupported upstream source {source}: {before}')
        text = text.replace(before, after)
    dest = root / source.name
    if not dest.exists() or dest.read_text() != text:
        dest.write_text(text)
    return dest


def build(repo, src, work, sdk, driver, cpu):
    for path, rev in [(repo, MC_REV), (src, LWJGL_REV)]:
        if subprocess.check_output(['git', '-C', path, 'rev-parse', 'HEAD'], text=True).strip() != rev:
            raise ValueError(f'Unexpected source revision at {path}')
    jdk = repo / '.upstream/openjdk21'
    base = jdk / 'src/java.base'
    ffi = repo / '.research/vm-probe-libffi-switch2/stage'
    lw = src / 'modules/lwjgl'
    core = lw / 'core/src'
    upstream = repo / 'runtime/lwjgl/native'
    staging = work / 'adapted'
    staging.mkdir(parents=True, exist_ok=True)
    common = patched(core / 'main/c/common_tools.c', staging, [
        ('JavaVM *jvm;', 'static JavaVM *jvm;'), ('return JNI_VERSION_1_6;', 'return JNI_VERSION_1_8;'),
        ('JNICALL JNI_OnLoad(', 'JNICALL JNI_OnLoad_lwjgl('), ('JNICALL JNI_OnUnload(', 'JNICALL JNI_OnUnload_lwjgl(')])
    libffi = patched(core / 'generated/c/org_lwjgl_system_libffi_LibFFI.c', staging, [
        ('#include "ffi.h"', '#include "ffi.h"\n#include "core-static-callbacks.h"'),
        ('return (jint)ffi_prep_closure_loc(closure, cif, fun, user_data, codeloc);',
         'return (jint)mineswitch_glfw_prepare_static_callback(closure, cif, fun, user_data, codeloc);')])
    # This helper uses just two JVM exports; extract their exact pinned prototypes so it can compile
    # before the target JDK build has generated classfile_constants.h.
    import re
    jvm_header = (jdk / 'src/hotspot/share/include/jvm.h').read_text()
    decls = []
    for function in ['JVM_LoadLibrary', 'JVM_FindLibraryEntry']:
        hit = re.search(r'JNIEXPORT\s+void\s*\*\s*JNICALL\s+' + function + r'\s*\([^;]+\);', jvm_header)
        if not hit: raise ValueError(f'Missing pinned declaration {function}')
        decls.append(hit.group(0))
    horizon = patched(upstream / 'horizon_library.c', staging, [('#include "jvm.h"', '\n'.join(decls))])
    core_files = [common, libffi, horizon, HERE / 'aot/core-static-callbacks.c', HERE / 'aot-jni.c']
    core_files += [core / 'main/c' / name for name in ['org_lwjgl_system_Callback.c', 'org_lwjgl_system_ThreadLocalUtil.c',
                                                    'org_lwjgl_system_MemoryUtil.c']]
    core_files += [p for p in sorted((core / 'generated/c').glob('*.c')) if p.name != libffi.name]
    gl = sorted(p for p in (lw / 'opengl/src/generated/c').glob('*.c') if not p.name.startswith(
        ('org_lwjgl_opengl_WGL', 'org_lwjgl_opengl_GLX', 'org_lwjgl_opengl_CGL')))
    modules = {'lwjgl': core_files, 'lwjgl_opengl': gl, 'lwjgl_stb': sorted((lw / 'stb/src/generated/c').glob('*.c'))}
    includes = [core / 'main/c', HERE / 'aot', upstream, ffi / 'include', base / 'share/native/include', base / 'unix/native/include',
                jdk / 'src/hotspot/share/include', jdk / 'src/hotspot/os/posix/include',
                sdk / 'libounce/include', driver / 'include', lw / 'opengl/src/main/c', lw / 'stb/src/main/c']
    cc = sdk / 'devkitA64/bin/aarch64-none-elf-gcc'
    ar = sdk / 'devkitA64/bin/aarch64-none-elf-ar'
    nm = sdk / 'devkitA64/bin/aarch64-none-elf-nm'
    flags = [*shlex.split(cpu), '-mtp=soft', '-fPIC', '-ftls-model=local-exec', '-D__SWITCH__', '-D__SWITCH2__', '-D_GNU_SOURCE',
             '-D_REENTRANT', '-std=gnu11', '-O2', '-ffunction-sections', '-fdata-sections', '-Werror=implicit-function-declaration',
             '-include',core / 'main/c/linux/LinuxConfig.h']
    for inc in includes: flags.extend(['-I', inc])
    required = {'lwjgl': {'JNI_OnLoad_lwjgl', 'Java_org_lwjgl_system_GlfwStaticCallbacks_nAllocate',
                          'mineswitch_glfw_alloc_typed_kind', 'Java_org_lwjgl_system_HorizonLibrary_nSymbol'},
                'lwjgl_opengl': {'Java_org_lwjgl_opengl_GL11C_glClear'},
                'lwjgl_stb': {'Java_org_lwjgl_stb_LibSTB_setupMalloc', 'Java_org_lwjgl_stb_STBImage_nstbi_1load_1from_1memory__JIJJJI',
                              'Java_org_lwjgl_stb_STBTruetype_nstbtt_1InitFont', 'Java_org_lwjgl_stb_STBVorbis_nstb_1vorbis_1open_1memory__JIJJ'}}
    for name, sources in modules.items():
        folder = work / name
        folder.mkdir(exist_ok=True)
        def compile_one(source):
            target = folder / (source.stem + '.o')
            extra = []
            if source.name in {'org_lwjgl_system_MemoryAccessJNI.c','org_lwjgl_system_libc_LibCStdlib.c'}:
                extra = ['-include', HERE / 'newlib-memory.h']
            if name == 'lwjgl_stb': extra = ['-include', 'string.h']
            if source == libffi: extra = ['-include', HERE / 'core-ffi-abi.h']
            cmd = [cc,*flags,*extra,'-MD','-MF',target.with_suffix('.d'),'-c',source,'-o',target.with_suffix('.new.o')]
            key = hashlib.sha256(str(cmd).encode()).hexdigest()
            stamp = target.with_suffix('.key')
            deps = target.with_suffix('.d')
            if target.is_file() and stamp.is_file() and stamp.read_text() == key and deps.is_file():
                raw = deps.read_text().replace('\\\n',' ').partition(':')[2].strip()
                if raw and all(Path(s).is_file() and Path(s).stat().st_mtime_ns <= target.stat().st_mtime_ns for s in shlex.split(raw)):
                    return target
            stamp.unlink(missing_ok=True)
            proc = subprocess.run(cmd, capture_output=True)
            if proc.returncode:
                raise ValueError(f'{source.name}: {proc.stderr.decode(errors="replace")}') 
            target.with_suffix('.new.o').replace(target)
            stamp.write_text(key)
            return target
        if not sources: raise ValueError(f'No input for {name}')
        with ThreadPoolExecutor(max_workers=min(8, int(os.environ.get('MINESWITCH_BUILD_JOBS','4')))) as jobs:
            objects = list(jobs.map(compile_one, sources))
        output = work / f'lib{name}.a'
        temp = work / f'lib{name}.new.a'
        temp.unlink(missing_ok=True)
        subprocess.run([ar,'rcsD',temp,*objects],check=True)
        symbols = subprocess.check_output([nm,'--extern-only','--defined-only','--format=posix',temp],text=True)
        exported = {f[0] for l in symbols.splitlines() if len(f := l.split()) >= 2 and f[1] == 'T'}
        if missing := required[name] - exported:
            raise ValueError(f'{name}: missing {missing}')
        temp.replace(output)
        print(f'{name}: {len(objects)} AArch64 objects, {len(exported)} strong functions', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['repo','src','work','sdk','driver']:
        parser.add_argument(name, type=lambda p: Path(p).resolve())
    parser.add_argument('--cpu', required=True)
    build(**vars(parser.parse_args()))
