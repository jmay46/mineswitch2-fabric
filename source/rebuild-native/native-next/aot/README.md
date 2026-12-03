# Static callbacks for GLFW and OpenGL

This adapter lets LWJGL 3.3.3 call Java listeners from ordinary compiled C functions on Switch 2. It provides 16 independently usable addresses for each of 14 C prototypes, with separate writable `ffi_closure` metadata. The supported interfaces cover window creation and resize, keyboard, mouse, monitor, joystick, file drop and OpenGL debug output.

## Java integration

LWJGL must select the type **before** saving the callable address in `Callback.create`. The native entry for `GlfwStaticCallbacks.nAllocate(JJJI)J` calls `mineswitch_glfw_alloc_typed_kind(cif, size, codeOut, hint)`. Hint 1 identifies `GLFWCharCallbackI`. The other supported listeners use hint 0. The upstream layout check in `Callback.<clinit>` still uses `ffi_closure_alloc` and sees distinct code and writable addresses. Java can then store each actual closure object in its regular pointer registry.

`GLFWcharfun` takes an unsigned C character code. The focus, iconify, maximize and cursor-enter listeners take a signed C integer. LWJGL presents both cases with the same `(pointer, uint32)` descriptor. Passing the char hint keeps the native function pointer type correct in each case. Other mappings match the generated LWJGL descriptor and the native typedef directly.

During preparation, `mineswitch_glfw_prepare_static_callback` verifies the same signature and code address, then records the real CIF, LWJGL callback handler and Java global reference. Dispatch passes the original values through libffi's array-of-argument-addresses convention. Callers must unregister a listener before releasing it and synchronize its lifetime with the issuing GLFW or GL API. The adapter releases its lock before calling Java and delays reuse until any in-progress dispatch on the slot returns.

| Binding family | Native entry parameters after normalization |
| --- | --- |
| GLFW error | signed int, string pointer |
| Window close and refresh | window pointer |
| Window position, size and framebuffer size | window pointer, two signed ints |
| Window focus, iconify, maximize and cursor enter | window pointer, signed boolean int |
| Unicode character | window pointer, unsigned int |
| Window content scale | window pointer, two floats |
| Cursor position and scroll | window pointer, two doubles |
| Mouse button | window pointer, three signed ints |
| Key | window pointer, four signed ints |
| Unicode character with modifiers | window pointer, unsigned int, signed int |
| File drop | window pointer, signed int, path-list pointer |
| Monitor | monitor pointer, signed int |
| Joystick | two signed ints |
| OpenGL core, KHR and ARB debug | four unsigned ints, signed int, message pointer, caller data pointer |

Allocation reports `ENOTSUP` for an unrecognized CIF, return type, ABI or hint, `ENOMEM` if the selected group is full, and `EINVAL` for a missing output pointer or unexpected metadata size. The caller receives a null code address on failure when an output location was supplied. Additional listener families need explicit C prototypes and test coverage.

## Verification

The host test compiles against the real GLFW and OpenGL headers, prepares real libffi CIFs and calls each entry through its public C typedef. Its checks cover all 20 GLFW listeners, OpenGL debug, exact pointer and scalar values, 1,600 concurrent dispatches, reentrant release, slot exhaustion and mismatched preparation. Each C prototype also cross-compiled with the Switch 2 devkit, producing 224 local entry functions in an AArch64 ELF object. These tests cover native dispatch. A console run is needed to confirm actual input events in Minecraft.

With system libffi development headers installed, run the following command from the workspace root.

```sh
bash native-next/aot/test-core-static-callbacks.sh \
    upstream/.upstream/glfw-switch/include \
    upstream/.toolchain/graphics-20261123.1/prefix/include
```

Pass a third argument pointing at the extracted Debian libffi package's `usr` directory when using a private host development package.

The Java host test builds the pinned upstream Linux LWJGL JNI core with this same C adapter and the target JNI allocation helper. It runs the patched Horizon binding under `-Xverify:all` on Linux. Desktop GLFW emits an invalid-enum error that reaches its Java listener. Native calls then exercise key, Unicode, focus, cursor and both OpenGL debug callback variants through their original LWJGL callback classes. The synthetic input calls verify their arguments and closure registry identity. For this test, the five paths point to the LWJGL 3.3.3 source, the patched and accompanying binding JARs, the matching desktop GLFW shared library folder, a JDK 21 and the extracted host libffi development package.

```sh
bash native-next/aot/test-java-host.sh native-next/.upstream/lwjgl3 \
    native-next/.upstream/jars desktop-check/private/natives host/boot \
    native-next/.upstream/libffi/usr
```
