import java.nio.file.Files;
import java.nio.file.Path;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Rewrites just Callback.create's allocation site. The registry probe keeps its original allocator. */
public final class PatchCallback {
    public static void main(String[] args) throws Exception {
        ClassReader reader = new ClassReader(Files.readAllBytes(Path.of(args[0])));
        ClassNode cls = new ClassNode();
        reader.accept(cls, 0);
        if (!cls.name.equals("org/lwjgl/system/Callback")) throw new IllegalArgumentException(cls.name);
        int changed = 0, probes = 0;
        for (MethodNode method : cls.methods) {
            for (AbstractInsnNode node : method.instructions.toArray()) {
                if (!(node instanceof MethodInsnNode call) || !call.name.equals("ffi_closure_alloc") ||
                        !call.owner.equals("org/lwjgl/system/libffi/LibFFI") ||
                        !call.desc.equals("(JLorg/lwjgl/PointerBuffer;)Lorg/lwjgl/system/libffi/FFIClosure;")) continue;
                if (method.name.equals("<clinit>")) { probes++; continue; }
                if (!method.name.equals("create") || !method.desc.equals("(Lorg/lwjgl/system/libffi/FFICIF;Ljava/lang/Object;)J"))
                    throw new IllegalStateException("Unknown closure allocation site: " + method.name);
                AbstractInsnNode out = node.getPrevious(), toLong = out.getPrevious(), size = toLong.getPrevious();
                if (out.getOpcode() != Opcodes.ALOAD || toLong.getOpcode() != Opcodes.I2L ||
                        !(size instanceof FieldInsnNode field) || field.getOpcode() != Opcodes.GETSTATIC ||
                        !field.owner.equals("org/lwjgl/system/libffi/FFIClosure") || !field.name.equals("SIZEOF"))
                    throw new IllegalStateException("Unexpected closure allocation bytecode");
                method.instructions.set(size, new VarInsnNode(Opcodes.ALOAD, 0));
                method.instructions.remove(toLong);
                method.instructions.insertBefore(call, new VarInsnNode(Opcodes.ALOAD, 1));
                call.owner = "org/lwjgl/system/GlfwStaticCallbacks";
                call.name = "allocate";
                call.desc = "(Lorg/lwjgl/system/libffi/FFICIF;Lorg/lwjgl/PointerBuffer;Ljava/lang/Object;)Lorg/lwjgl/system/libffi/FFIClosure;";
                changed++;
            }
        }
        if (changed != 1 || probes != 1) throw new IllegalStateException("Wrong number of closure allocation sites");
        ClassWriter writer = new ClassWriter(reader, 0);
        cls.accept(writer);
        Files.write(Path.of(args[1]), writer.toByteArray());
    }
}
