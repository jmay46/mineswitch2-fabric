"""Adapt a private copy of the pinned MineSwitch GLFW backend for Minecraft controls."""
from pathlib import Path
import argparse
import shutil

def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Unexpected GLFW source near " + before[:65])
    return text.replace(before, after)

def apply(src):
    src = Path(src) / "src"
    joystick, window = src / "switch_joystick.c", src / "switch_window.c"
    a, b = joystick.read_text(), window.read_text()
    marker = '#include "client_input.h"'
    if marker not in a:
        a = replace_once(a, "void _glfwInitSwitchJoysticks(void)\n{", marker + "\n\nvoid _glfwInitSwitchJoysticks(void)\n{\n    resetClientControls();")
        a = replace_once(a, "static void updateWindowInput(u64 buttons)", "static void updateWindowInput(u64 buttons, const PadState* pad)")
        a = replace_once(a, "    if (!window)\n    {\n        s_legacyButtons", "    if (clientControls.enabled) {\n        const int touched = window && hidGetTouchScreenStates(&touch, 1);\n        clientInput(window, pad, touched ? &touch : NULL);\n        return;\n    }\n    if (!window)\n    {\n        s_legacyButtons")
        a = replace_once(a, "    u64 primaryButtons = 0;", "    u64 primaryButtons = 0;\n    const PadState* primaryPad = NULL;")
        a = replace_once(a, "            primaryButtons = padGetButtons", "            primaryPad = &slot->pad;\n            primaryButtons = padGetButtons")
        a = replace_once(a, "    updateWindowInput(primaryButtons);", "    updateWindowInput(primaryButtons, primaryPad);")
    if "if (xpos) *xpos = window->virtualCursorPosX" not in b:
        b = replace_once(b, "double* xpos, double* ypos)\n{\n}", "double* xpos, double* ypos)\n{\n    if (xpos) *xpos = window->virtualCursorPosX;\n    if (ypos) *ypos = window->virtualCursorPosY;\n}")
        b = replace_once(b, "_glfwPlatformSetCursorPos(_GLFWwindow* window, double x, double y)\n{\n}", "_glfwPlatformSetCursorPos(_GLFWwindow* window, double x, double y)\n{\n    _glfwInputCursorPos(window, x, y);\n}")
    include = Path(__file__).with_name("client_input.h").read_bytes()
    for path, content in [(joystick, a.encode()), (window, b.encode()), (src / "client_input.h", include)]:
        if not path.exists() or path.read_bytes() != content:
            path.write_bytes(content)
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("glfw_source", type=Path)
    apply(parser.parse_args().glfw_source)
