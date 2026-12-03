"""Prepare an isolated Switch 2 client launcher from the tested November Zero sources."""
from pathlib import Path
import argparse
import json
import tempfile
import shutil


def change(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Unexpected baseline in native launcher near {old!r}')
    return text.replace(old, new)


def put(dest, content):
    if not dest.exists() or dest.read_bytes() != content:
        dest.write_bytes(content)


def prepare(repo, work):
    source = repo / 'runtime/launcher'
    launcher = work / 'launcher'
    launcher.mkdir(exist_ok=True)
    results = {f.name: f.read_bytes() for f in [*source.glob('*.c'),*source.glob('*.h'),source/'Makefile']}
    app = results['app_home.h'].decode()
    results['app_home.h'] = change(app, '"/switch/mineswitch2-probe"','"/switch/mineswitch2-client"').encode()
    main = results['main.c'].decode()
    if '#endif\n        {.optionString="-XX:-UseCompressedClassPointers"}' not in main:
        raise ValueError('The working November Switch 2 class-space patch is required')
    for old, new in [
        ('static bool launch_graphics;', 'static bool launch_graphics=true;'),
        ('static const char* launch_options_file;', 'static const char* launch_options_file=MINESWITCH_APP_HOME "/client.options";'),
        ('"-Xmx64m"', '"-Xmx1024m"'),
        ('default_heap_max=67108864', 'default_heap_max=1073741824'),
        ('-Xlog:gc=info,gc+init=info,os+thread=debug,startuptime=info,class+path=info,class+init=info:stderr:uptime,level,tags',
         '-Xlog:gc=info,startuptime=info:stderr:uptime,level,tags')]:
        main = change(main,old,new)
    policy = json.loads((repo/'minecraft/module-policy.json').read_text())
    boot = policy['vm_options']
    if 'jdk.jfr' in policy['boot_roots'] or len(boot) != 2:
        raise ValueError('Unexpected Minecraft boot module policy')
    main = change(main, '{.optionString="--add-modules=ALL-SYSTEM"}', ',\n        '.join('{.optionString='+json.dumps(s)+'}' for s in boot))
    results['main.c'] = main.encode()
    tee = results['log_tee.c'].decode()
    results['log_tee.c'] = tee.replace('vm-startup.log','client-startup.log').encode()
    make = results['Makefile'].decode()
    for old, new in [
        ('APP_TITLE := MineSwitch 2 Java Probe', 'APP_TITLE := MineSwitch 2 Client'),
        ('ifneq ($(strip $(MINESWITCH_EXTRA_ARCHIVES)),)\n$(error Generate the headless registry with MINESWITCH_NATIVE_SPECS=none)',
         'ifneq ($(words $(MINESWITCH_EXTRA_ARCHIVES)),6)\n$(error The client requires all six native libraries)'),
        ('$(MINESWITCH_LIBFFI)/lib/libffi.a $(OVERLAY_LIBPATHS)',
         '$(MINESWITCH_LIBFFI)/lib/libffi.a -L$(GPU_PREFIX)/lib -lEGL -L$(PORTLIBS)/lib -lSDL2 $(OVERLAY_LIBPATHS)'),
        ('$(ROOT)/runtime/lwjgl/build/lwjgl/horizon_ffi_closure.o', '$(CLIENT_WORK)/lwjgl/core-static-callbacks.o')]:
        make = change(make,old,new)
    results['Makefile'] = make.encode()
    for name,content in results.items(): put(launcher / name,content)
    spec = json.loads((repo/'runtime/lwjgl/registry-libraries.json').read_text())
    sdk = repo/'.toolchain/opt/devkitpro'
    libpath = {'lwjgl':work/'liblwjgl.a','lwjgl_opengl':work/'liblwjgl_opengl.a','lwjgl_stb':work/'liblwjgl_stb.a',
               'glfw':work/'glfw-client/src/libglfw3.a', 'GL':repo/'.toolchain/graphics-20261123.1/prefix/lib/libouncevk-gl.a',
               'openal':sdk/'portlibs/switch/lib/libopenal.a'}
    if {r['name'] for r in spec} != set(libpath): raise ValueError('Changed upstream registry spec')
    for entry in spec:
        path=libpath[entry['name']]
        if not path.is_file(): raise FileNotFoundError(path)
        entry['archive']=str(path)
        if entry['name']=='lwjgl':
            entry['required_symbols'].append('Java_org_lwjgl_system_GlfwStaticCallbacks_nAllocate')
    put(work/'native-spec.json', json.dumps(spec,indent=2).encode())


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo',type=lambda p:Path(p).resolve())
    parser.add_argument('work',type=lambda p:Path(p).resolve())
    prepare(**vars(parser.parse_args()))
