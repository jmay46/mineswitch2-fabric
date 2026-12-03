import org.lwjgl.glfw.*;
import org.lwjgl.opengl.GLDebugMessageARBCallbackI;
import org.lwjgl.opengl.GLDebugMessageCallbackI;
import org.lwjgl.system.Callback;
import org.lwjgl.system.CallbackI;
import org.lwjgl.system.JNI;
import org.lwjgl.system.MemoryStack;
import org.lwjgl.system.MemoryUtil;
import org.lwjgl.system.libffi.FFICIF;
import org.lwjgl.system.libffi.LibFFI;

/** Runs against the actual patched class, JNI implementation and desktop GLFW. */
public final class AotJavaHostProbe {
    static void expect(boolean condition) {
        if (!condition) throw new AssertionError("GLFW callback argument or identity mismatch");
    }

    static long tracked(CallbackI listener) {
        long address = listener.address();
        expect(address != 0 && Callback.get(address) == listener);
        return address;
    }

    static void driveDebug(FFICIF cif, long address) {
        try (MemoryStack stack = MemoryStack.stackPush()) {
            long message = MemoryUtil.memAddress(stack.UTF8("test"));
            LibFFI.ffi_call(cif, address, null, stack.pointers(
                    MemoryUtil.memAddress(stack.ints(11)), MemoryUtil.memAddress(stack.ints(22)),
                    MemoryUtil.memAddress(stack.ints(0x81234567)), MemoryUtil.memAddress(stack.ints(33)),
                    MemoryUtil.memAddress(stack.ints(4)), stack.pointers(message).address(),
                    stack.pointers(0x4523L).address()));
        }
    }

    static void checkDebug(int source, int type, int id, int severity, int len, long message, long user) {
        expect(source == 11 && type == 22 && id == 0x81234567 && severity == 33);
        expect(len == 4 && "test".equals(MemoryUtil.memUTF8(message, len)) && user == 0x4523L);
    }

    public static void main(String[] args) {
        int[] calls = new int[7];
        GLFWErrorCallback error = GLFWErrorCallback.create((code, description) -> {
            expect(code == GLFW.GLFW_INVALID_ENUM);
            expect(!GLFWErrorCallback.getDescription(description).isEmpty());
            calls[0]++;
        });
        error.set();
        try {
            GLFW.glfwInitHint(0x7fffffff, 0);
            expect(calls[0] == 1 && GLFW.glfwGetError(null) == GLFW.GLFW_INVALID_ENUM);
        } finally {
            GLFW.glfwSetErrorCallback(null);
            error.free();
        }

        long window = 0x789abc12L;
        GLFWKeyCallbackI key = (w, k, scan, action, mods) -> {
            expect(w == window && k == -123 && scan == 53 && action == 1 && mods == 4); calls[1]++;
        };
        GLFWCharCallbackI character = (w, c) -> { expect(w == window && c == 0x1f535); calls[2]++; };
        GLFWWindowFocusCallbackI focus = (w, state) -> { expect(w == window && state); calls[3]++; };
        GLFWCursorPosCallbackI cursor = (w, x, y) -> { expect(w == window && x == 22.5 && y == -134.125); calls[4]++; };
        GLDebugMessageCallbackI gl = (source, type, id, severity, len, message, user) -> {
            checkDebug(source, type, id, severity, len, message, user); calls[5]++;
        };
        GLDebugMessageARBCallbackI arb = (source, type, id, severity, len, message, user) -> {
            checkDebug(source, type, id, severity, len, message, user); calls[6]++;
        };
        long[] addresses = {tracked(key), tracked(character), tracked(focus), tracked(cursor), tracked(gl), tracked(arb)};
        try {
            for (int i = 0; i < addresses.length; i++)
                for (int j = 0; j < i; j++) expect(addresses[i] != addresses[j]);
            JNI.invokePV(window, -123, 53, 1, 4, addresses[0]);
            JNI.invokePV(window, 0x1f535, addresses[1]);
            JNI.invokePV(window, 1, addresses[2]);
            JNI.invokePV(window, 22.5, -134.125, addresses[3]);
            driveDebug(gl.getCallInterface(), addresses[4]);
            driveDebug(arb.getCallInterface(), addresses[5]);
            for (int count : calls) expect(count == 1);
        } finally {
            for (long address : addresses) Callback.free(address);
        }
        System.out.println("AOT_JAVA_HOST_PASS glfw_error=1 key=1 char=1 focus=1 cursor=1 gl_debug_dispatches=2");
    }
}
