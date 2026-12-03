#include <jni.h>
#include <errno.h>
#include <stdint.h>
#include "core-static-callbacks.h"

JNIEXPORT jlong JNICALL Java_org_lwjgl_system_GlfwStaticCallbacks_nAllocate(
        JNIEnv *env, jclass clazz, jlong cif, jlong bytes, jlong out, jint hint) {
    (void)clazz;
    if (!cif || !out || bytes != sizeof(ffi_closure)) {
        jclass type = (*env)->FindClass(env, "java/lang/IllegalArgumentException");
        if (type) (*env)->ThrowNew(env, type, "Invalid LWJGL callback allocation arguments");
        return 0;
    }
    void *p = mineswitch_glfw_alloc_typed_kind((const ffi_cif *)(uintptr_t)cif,
                                               (size_t)bytes, (void **)(uintptr_t)out, hint);
    if (!p && errno == ENOTSUP) {
        jclass type = (*env)->FindClass(env, "java/lang/UnsupportedOperationException");
        if (type) (*env)->ThrowNew(env, type, "No compiled Switch callback matches this function signature");
    }
    return (jlong)(uintptr_t)p;
}
