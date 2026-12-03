/* Match LWJGL 3.3.3's aarch64/ffitarget.h convention for unavailable ABIs,
 * while taking all real types, layouts and supported ABI values from the SDK's
 * actual libffi 3.4.8 headers. FFI_SYSV and FFI_WIN64 exist on AArch64. */
#include <ffi.h>
#if !defined(__aarch64__) || !defined(__SWITCH2__)
#error "These LWJGL ABI constants describe the Switch 2 AArch64 target."
#endif
enum {
    FFI_GNUW64 = -1, FFI_UNIX64 = -1, FFI_EFI64 = -1,
    FFI_STDCALL = -1, FFI_THISCALL = -1, FFI_FASTCALL = -1,
    FFI_MS_CDECL = -1, FFI_PASCAL = -1, FFI_REGISTER = -1, FFI_VFP = -1
};
_Static_assert(FFI_DEFAULT_ABI == FFI_SYSV, "Unexpected target libffi ABI");
