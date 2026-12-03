# Minecraft 1.21.1 native client for Switch 2

The launcher runs Java 21 Zero, loads `/switch/mineswitch2-client/client.options`, calls `probe.Bootstrap` and hands the window to GLFW. The Java payload supplies Fabric’s normal client entry point. The native default heap ceiling is 1 GiB and the VM uses the pinned Minecraft boot-module policy.

This build registered 5,859 real native functions across 28 libraries. Its SDK link map includes libounce, OunceVK and SDL2 audio. The STB archive includes PNG/image input, TrueType and Vorbis. FreeType uses the JDK’s genuine target archive. The linked NRO contains 115 verified files in its Java image, including the module store. These build checks do not supply an on-device title or world receipt.

## Reproduce the build

Start with the original MineSwitch checkout at `6d7a397f8553b48171b13c666b13b14b0990f103`, the November Switch 2 Zero build patches, the installed matching SDK and OpenJDK source, the existing Switch 2 libffi and newlib allocator, and the full client Java runtime image at `runtime/generated-switch2-client`. Its boot roots come from `minecraft/module-policy.json`. Keep `assembly/controls` next to `native-next`, or set `MINESWITCH_CONTROLS` to that controls directory. On the Linux host use:

```sh
bash native-next/build-native.sh /absolute/path/to/mineswitch /absolute/path/to/client-build
python3 native-next/patch-binding.py lwjgl-3.3.3-horizon.jar lwjgl-3.3.3-horizon-client.jar
```

The NRO is written to `client-build/mineswitch2-client.nro`. The patched LWJGL core Java archive uses the native type-aware callback entry included in this NRO. It preserves every pre-existing class byte-for-byte except LWJGL’s allocation call in `Callback.create`. Verification starts from the SHA-256-pinned released Horizon binding and uses the Java verifier on the result. Distribute the patched core, released Horizon OpenGL/OpenAL jars and stock GLFW/STB/FreeType Java libraries through the client payload.

The GLFW input backend applies the project’s compiled handheld controls. A `use-controller-mod.txt` file in the client directory selects the external controller-mod route implemented by that backend.

## Validation

`aot/test-core-static-callbacks.sh` exercises callback argument and owner identity, slot reuse, reentrancy, concurrent dispatch and rejection of unsupported C function signatures. `aot/test-java-host.sh` exercises the patched LWJGL Java classes and their JNI bridge on Linux. The native target cross-build checks the required JNI exports for core, GL and STB. The separate platform link validates GLFW, OpenAL, SDL2 and OunceVK as a group. The final link checks those libraries again, along with FreeType, the handheld controls marker and the complete NRO runtime manifest.

The console evidence for this build consists of the receipts produced by a subsequent physical launch. Prior Switch 2 graphics, callback and Java prelaunch diagnostics exercised narrower paths.
