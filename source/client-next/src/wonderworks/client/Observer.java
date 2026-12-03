package wonderworks.client;

import java.io.IOException;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.util.UUID;
import java.util.stream.Collectors;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.loader.api.FabricLoader;

/** Version-specific observer for normal client hooks. Each record follows the event it describes. */
public final class Observer implements ClientModInitializer {
    private static final String RUN = UUID.randomUUID().toString();
    private static Path receipt;
    private static boolean titleInFrame, worldInFrame, titleSeen;
    private static volatile boolean disabled;
    private static Object displayedServer;
    private static Path displayedSave;
    private static boolean sawSave, sawFlush;

    @Override public void onInitializeClient() {
        try {
            Path dir = FabricLoader.getInstance().getGameDir().resolve("logs");
            receipt = Files.createDirectories(dir).resolve("client-progress.tsv");
            String resolved = FabricLoader.getInstance().getAllMods().stream()
                    .map(container -> container.getMetadata())
                    .map(mod -> mod.getId() + "@" + mod.getVersion().getFriendlyString())
                    .sorted().collect(Collectors.joining(","));
            write("MOD_STARTED", resolved);
        } catch (Exception error) {
            disable(error);
        }
    }

    public static void renderedTitle() { titleInFrame = true; }
    public static void renderedWorld() { worldInFrame = true; }

    public static void swapped() {
        boolean title = titleInFrame, world = worldInFrame;
        titleInFrame = worldInFrame = false;
        if (disabled || receipt == null || (!title && !world)) return;
        if (title && displayedServer != null) resetWorld();
        if ((title && titleSeen) || (world && displayedServer != null)) return;
        try {
            Class<?> type = Class.forName("net.minecraft.class_310");
            Object client = type.getMethod("method_1551").invoke(null);
            // A loading overlay can cover the title, and the terrain screen can cover the world.
            if (type.getMethod("method_18506").invoke(client) != null) return;
            Object screen = type.getField("field_1755").get(client);
            if (title && Class.forName("net.minecraft.class_442").isInstance(screen)) {
                write("TITLE_FRAME", "");
                titleSeen = true;
            } else if (world && screen == null && type.getField("field_1724").get(client) != null) {
                Object server = type.getMethod("method_1576").invoke(client);
                if (server != null) worldDisplayed(server);
            }
        } catch (Exception error) {
            disable(error);
        }
    }

    private static synchronized void worldDisplayed(Object server) throws Exception {
        Class<?> worldPath = Class.forName("net.minecraft.class_5218");
        Method resolve = Class.forName("net.minecraft.server.MinecraftServer").getMethod("method_27050", worldPath);
        Path root = ((Path) resolve.invoke(server, worldPath.getField("field_24188").get(null)))
                .toAbsolutePath().normalize();
        Path saves = FabricLoader.getInstance().getGameDir().toAbsolutePath().normalize().resolve("saves");
        if (!saves.equals(root.getParent())) return;
        write("LOCAL_WORLD_FRAME", root.getFileName().toString());
        displayedServer = server;
        displayedSave = root;
        sawSave = sawFlush = false;
        titleSeen = false;
    }

    private static synchronized void resetWorld() {
        displayedServer = null;
        displayedSave = null;
        sawSave = sawFlush = false;
    }

    public static synchronized void saved(Object server, boolean flush, boolean succeeded) {
        if (disabled || !succeeded || server != displayedServer || displayedSave == null
                || (flush ? sawFlush : sawSave)) return;
        try {
            if (!Files.isRegularFile(displayedSave.resolve("level.dat"))) return;
            write(flush ? "LOCAL_WORLD_SAVE_FLUSHED" : "LOCAL_WORLD_SAVED", displayedSave.getFileName().toString());
            sawSave = true;
            if (flush) sawFlush = true;
        } catch (Exception error) {
            disable(error);
        }
    }

    private static synchronized void write(String event, String detail) throws IOException {
        String safe = detail.replace("%", "%25").replace("\t", "%09").replace("\n", "%0A").replace("\r", "%0D");
        Files.writeString(receipt, String.join("\t", Instant.now().toString(), RUN, event, safe) + "\n",
                StandardCharsets.UTF_8, StandardOpenOption.CREATE, StandardOpenOption.APPEND);
    }

    private static void disable(Exception error) {
        disabled = true;
        System.err.println("[client-observer] Failed to record progress: " + error);
    }
}
