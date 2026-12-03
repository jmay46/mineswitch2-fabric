package org.lwjgl.system;

import org.lwjgl.PointerBuffer;
import org.lwjgl.system.libffi.FFICIF;
import org.lwjgl.system.libffi.FFIClosure;

/** Allocate a compiled function with the callback signature before LWJGL saves its address. */
public final class GlfwStaticCallbacks {
    private GlfwStaticCallbacks() {}

    static FFIClosure allocate(FFICIF cif, PointerBuffer code, Object callback) {
        return FFIClosure.createSafe(nAllocate(cif.address(), FFIClosure.SIZEOF, code.address(),
                isCharCallback(callback.getClass()) ? 1 : 0));
    }

    // The generated char and Boolean GLFW CIFs both use uint32 for their second argument.
    private static boolean isCharCallback(Class<?> type) {
        for (Class<?> cls = type; cls != null; cls = cls.getSuperclass()) {
            if (cls.getName().equals("org.lwjgl.glfw.GLFWCharCallbackI")) return true;
            for (Class<?> iface : cls.getInterfaces()) if (isCharCallback(iface)) return true;
        }
        return false;
    }

    private static native long nAllocate(long cif, long bytes, long code, int hint);
}
