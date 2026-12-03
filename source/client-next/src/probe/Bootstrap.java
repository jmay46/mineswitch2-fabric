package probe;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import net.fabricmc.loader.impl.launch.knot.KnotClient;

/** Boots the normal Fabric game client. It delegates session arguments supplied by a parent launcher. */
public final class Bootstrap {
    public static void main(String[] supplied) throws Exception {
        Path home = Path.of(".").toAbsolutePath().normalize();
        Path instance = home.resolve("instance");
        Files.createDirectories(instance);
        String[] arguments = supplied;
        if (supplied.length == 0) {
            String user = "DemoPlayer";
            var demo = new ArrayList<>(List.of("--demo", "--username", user,
                    "--uuid", UUID.nameUUIDFromBytes(("OfflinePlayer:" + user)
                            .getBytes(StandardCharsets.UTF_8)).toString(),
                    "--accessToken", "0", "--userType", "legacy",
                    "--version", "1.21.1", "--versionType", "release", "--gameDir", instance.toString(),
                    "--assetsDir", home.resolve("assets").toString(), "--assetIndex", "17",
                    "--width", "1280", "--height", "720"));
            Path quickPlay = home.resolve("quickplay-world.txt");
            if (Files.isRegularFile(quickPlay)) {
                String name = Files.readString(quickPlay).strip();
                if (name.isEmpty() || name.equals(".") || name.equals("..") || name.contains("/")
                        || name.contains("\\") || name.indexOf(':') >= 0 || name.chars().anyMatch(Character::isISOControl)
                        || !Files.isRegularFile(instance.resolve("saves").resolve(name).resolve("level.dat"))) {
                    throw new IllegalArgumentException("quickplay-world.txt must name an existing local save folder");
                }
                demo.add("--quickPlaySingleplayer");
                demo.add(name);
            }
            arguments = demo.toArray(String[]::new);
        }
        System.out.println("Starting Fabric's normal Minecraft 1.21.1 client");
        KnotClient.main(arguments);
    }
}
