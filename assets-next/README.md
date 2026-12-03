# Minecraft 1.21.1 private client data

`stage_assets.py` prepares and checks the complete vanilla data used by the MineSwitch 2 Fabric client. It reads the client, platform-neutral Java libraries and resource objects from a normal Minecraft installation. A fresh SD staging directory keeps game files separate from existing instances, mods and saves.

## Prepare a Switch 2 tree

Use Python 3.11 or later. Supply your private staging directory, the MineSwitch release OpenGL and OpenAL jars, and the callback-enabled core jar built for this client. The normal Minecraft launcher directory is the default source. For Prism, Modrinth or a shared cache, repeat `--minecraft-dir` with each directory that contains `assets`, `libraries` or `versions`.

```sh
python assets-next/stage_assets.py --sd-root private/sd --minecraft-dir /path/to/.minecraft --horizon-bindings /path/to/bindings --horizon-core /path/to/lwjgl-3.3.3-horizon-client.jar --fetch-missing
python assets-next/stage_assets.py --sd-root private/sd --check
```

Without `--fetch-missing`, preparation is offline. With it, the script obtains missing official files from the URLs in the pinned Mojang version manifest and asset index. Each file is verified before being installed. Interrupted runs reuse completed files. The default uses 12 concurrent workers. Add `--workers 4` for a slower disk or network.

With `--plan`, the script prepares just the two public catalogs and prints the planned inventory. With `--check`, it opens the existing SD tree read-only, rehashes every required item and verifies the classpath and summary. Omit `--horizon-bindings` to prepare stock Java libraries for a desktop smoke test. A desktop run also needs matching LWJGL native libraries for its operating system.

## Layout shared with the launcher

The app home is `switch/mineswitch2-client` beneath the supplied SD root.

| App-relative path | Contents |
| --- | --- |
| `versions/1.21.1/1.21.1.jar` | Original client matching Mojang's SHA-1 |
| `versions/1.21.1/1.21.1.json` | Pinned Mojang version manifest |
| `libraries/` | Horizon-applicable Java dependencies in Maven layout |
| `libraries/horizon/` | Callback-enabled client core and the pinned release OpenGL and OpenAL jars in the Switch profile |
| `assets/indexes/17.json`, `assets/objects/` | All indexed resources in Mojang's normal layout |
| `assets/log_configs/client-1.12.xml` | Official Log4j configuration |
| `vanilla-classpath.txt` | One app-relative POSIX path per line, starting with the game client |
| `vanilla-stage.json` | Binding profile, version, file counts and asset hash pins |
| `instance/` | Reserved for the separate Fabric launcher and modpack installer |

The separate launcher prepends its bootstrap and Fabric profile entries, then appends the paths from `vanilla-classpath.txt`. The target classpath uses semicolons. For the client arguments, the instance directory is `/switch/mineswitch2-client/instance`, assets are in `/switch/mineswitch2-client/assets`, and the asset index is `17`.

The pinned catalogs describe 46 neutral library entries and 3,913 asset names. Deduplication by SHA-1 gives 3,890 resource objects totaling 828,855,319 bytes. The SD staging tree contains private game content. Distribute the source script and instructions separately from that tree.

The upstream MineSwitch project already includes a console launcher with pack import and an official asset downloader. This host preparer adds private local cache reuse, a fixed Switch 2 directory, exact Horizon binding verification and a full offline content check. Authentication and game launching belong to the companion launcher. [Upstream preparation](https://github.com/gentooenjoyer123/mineswitch/blob/6d7a397f8553b48171b13c666b13b14b0990f103/minecraft/prepare.py) · [Mojang version metadata](https://piston-meta.mojang.com/v1/packages/dfd8a7b2515a97eeea2c32af7645bc7794911eec/1.21.1.json)
