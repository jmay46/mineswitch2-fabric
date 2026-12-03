MineSwitch 2 Client
Minecraft Java Edition 1.21.1 with Fabric Loader 0.16.14

On Windows

1. Extract the whole ZIP to a short local path, for example C:\MineSwitch2.
2. Open sphaira on the Switch 2, start USB MTP, and connect it to this PC.
3. Double-click Install-on-Switch.cmd. The installer uses Python 3.11 or newer, reuses a local Minecraft or CurseForge cache when available, and downloads missing files from their published sources. The first install needs about 1 GB of free space on both the PC and the microSD, plus room for worlds. Keep MTP open until the installer reports the NRO checksum matched.
4. Exit MTP. Launch MineSwitch 2 Client in sphaira using the same application mode you used for the renderer. Choose Play Demo World. First startup and world generation use the interpreter and can take time.

The starter .mrpack installs the published FerriteCore memory optimization mod. Fabric launches the regular Java client in Mojang's demo mode. Saves live under /switch/mineswitch2-client/instance/saves. Full account sign-in and an on-console pack browser are future work.

If you use a card reader, double-click Prepare-Client.cmd. Copy the complete prepared-sd/switch/mineswitch2-client folder into the card's switch folder. Use the complete folder when moving the application.

Controls

Menus       Tap the screen, or move the pointer with the left stick and press A.
            The D-pad moves focus, X confirms the focused button, and B goes back.
In the game Left stick moves. Right stick looks. B jumps. X opens inventory.
            ZR breaks or attacks. ZL uses or places. L and R change hotbar slots.
            Press the left stick to sprint. Hold the right stick to sneak.
            Plus opens the pause menu. Use Save and Quit before closing a world.

For a pack providing its own controller mod, put an empty file named use-controller-mod.txt beside the NRO to pass the controller through to the mod. The built-in mappings were cross-compiled and tested with simulated input. Console behavior depends on the hardware run.

Packs and troubleshooting

The included build accepts Minecraft 1.21.1 Fabric 0.16.14 packs. To prepare another pack on the PC, use a fresh staging folder. Example from the extracted directory in PowerShell

    python .\assembly\setup_client.py --pack "C:\Packs\my-pack.mrpack" --sd-root ".\my-prepared-sd"

Desktop-native mods and larger packs require their own compatibility checks. An existing instance and its saves are kept separate when a different pack is staged. The current console launcher targets the fixed folder /switch/mineswitch2-client. Back up your instance before manually changing packs.

Startup details go to client-startup.log in the app folder. Minecraft writes instance/logs/latest.log. A small observer mod records the loaded mods, presented title and world frames, and completed saves in instance/logs/client-progress.tsv.

Validation

The native application was built for the Switch 2 OUN0 platform and includes the 22-module OpenJDK 21 Zero image, OunceVK OpenGL, GLFW, STB and OpenAL. The desktop companion test used the same genuine Minecraft release, Fabric loader, starter modpack and game bootstrap. It rendered the title, created and saved a local world, and reopened the same world in a second launch. Switch 2 gameplay, audio and performance require an on-device run of this full-client build.

The native executable is runtime/mineswitch2-client.nro. Matching Java bindings, native rebuild sources and license notices are included. Minecraft client data is staged privately on your PC.
