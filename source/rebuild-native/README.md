# Rebuild the Switch 2 Minecraft client native launcher

The included source builds the public native application from the pinned MineSwitch and LWJGL source trees. The native app opens the client’s options file, starts the bundled Java 21 runtime and calls the provided Fabric bootstrap. The game data, mod JARs, Modrinth importer and client-side Java bootstrap are furnished by the parent installation kit.

On Ubuntu x86-64 with a Linux JDK 21 and the usual OpenJDK build dependencies installed, run:

```sh
bash rebuild.sh
```

The default checkout is `$HOME/.cache/mineswitch2-build/mineswitch-6d7a397f8553b48171b13c666b13b14b0990f103`, or the equivalent under `XDG_CACHE_HOME`. Previous November builds in that checkout are reused. The build output defaults to the checkout’s `.toolchain/real-client` directory. To choose a different checkout and output, pass both paths to `rebuild.sh`. `MINESWITCH_BOOT_JDK` can select a Linux JDK 21 installation.

The command creates `mineswitch2-client.nro` and `java/lwjgl-3.3.3-horizon-client.jar`. The script extracts the licensed LWJGL bindings from the published MineSwitch release and derives the client binding locally. The bootstrap SDK and compiler, GLFW, OpenJDK and native libraries are fetched or built in the checkout. The hashes and versions used for this build are recorded in `BUILD.json`. The NRO SHA-256 identifies the tested build artifact. Changed source paths, compiler tools or timestamps can affect a rebuilt artifact's bytes. The build checks its native exports, SDK link map, NRO platform extension and embedded Java file manifest independently.

The first successful cloud build used the actual pinned SDK and produced a 61,316,917-byte NRO, with 22 Java modules and a static registry containing 5,859 functions in 28 native library handles. A host test of the original LWJGL Java bindings and typed native callback adapter delivered genuine GLFW and OpenGL debug callbacks to Java. See `native-next/aot/README.md` for the typed callback test commands. The release's physical title-screen and world receipts are collected separately.

`native-next` contains the Switch 2 Java/native changes and build tools. `assembly/controls` adapts GLFW input in a private source copy. `november` contains the baseline launcher and OpenJDK patches, SDK/image build scripts and release archive reader. The licenses folder includes upstream notices for the source dependencies.
