/* Basic Minecraft controls for the Switch 2 full-client build; compiled inside GLFW's Switch backend. */
#include <stdio.h>
#include <stdint.h>

typedef enum ClientKey {
    Forward, Backward, MoveLeft, MoveRight, Jump, Inventory, Sprint, Sneak,
    Pause, Confirm, MenuUp, MenuDown, MenuLeft, MenuRight, ClientKeyCount
} ClientKey;

static const struct { int key, scan; } clientKeys[ClientKeyCount] = {
    {GLFW_KEY_W,HidKeyboardKey_W}, {GLFW_KEY_S,HidKeyboardKey_S},
    {GLFW_KEY_A,HidKeyboardKey_A}, {GLFW_KEY_D,HidKeyboardKey_D},
    {GLFW_KEY_SPACE,HidKeyboardKey_Space}, {GLFW_KEY_E,HidKeyboardKey_E},
    {GLFW_KEY_LEFT_CONTROL,HidKeyboardKey_LeftControl}, {GLFW_KEY_LEFT_SHIFT,HidKeyboardKey_LeftShift},
    {GLFW_KEY_ESCAPE,HidKeyboardKey_Escape}, {GLFW_KEY_ENTER,HidKeyboardKey_Return},
    {GLFW_KEY_UP,HidKeyboardKey_UpArrow}, {GLFW_KEY_DOWN,HidKeyboardKey_DownArrow},
    {GLFW_KEY_LEFT,HidKeyboardKey_LeftArrow}, {GLFW_KEY_RIGHT,HidKeyboardKey_RightArrow}
};

static struct ClientControls {
    _GLFWwindow* window;
    int mode;
    int enabled;
    unsigned keys;
    unsigned mouse;
    u64 buttons, blocked, tick;
} clientControls;

static void resetClientControls(void)
{
    memset(&clientControls, 0, sizeof(clientControls));
    clientControls.mode = -1;
    FILE* external = fopen("/switch/mineswitch2-client/use-controller-mod.txt", "rb");
    clientControls.enabled = (external == NULL);
    if (external) fclose(external);
}

static double clientAxis(int raw)
{
    const double limit = 32767.0, dead = 6000.0;
    const double magnitude = raw < 0 ? -(double)raw : (double)raw;
    if (magnitude <= dead) return 0.0;
    const double value = (magnitude >= limit) ? 1.0 : (magnitude - dead) / (limit - dead);
    return raw < 0 ? -value : value;
}

static void changeClientInputs(_GLFWwindow* w, unsigned keys, unsigned mouse)
{
    for (int i = 0; i < ClientKeyCount; ++i) {
        unsigned bit = 1u << i;
        if ((keys ^ clientControls.keys) & bit)
            _glfwInputKey(w, clientKeys[i].key, clientKeys[i].scan,
                          keys & bit ? GLFW_PRESS : GLFW_RELEASE, 0);
    }
    for (int i = 0; i < 2; ++i) {
        unsigned bit = 1u << i;
        if ((mouse ^ clientControls.mouse) & bit)
            _glfwInputMouseClick(w, i == 0 ? GLFW_MOUSE_BUTTON_LEFT : GLFW_MOUSE_BUTTON_RIGHT,
                                 mouse & bit ? GLFW_PRESS : GLFW_RELEASE, 0);
    }
    clientControls.keys = keys;
    clientControls.mouse = mouse;
}

static void clientInput(_GLFWwindow* w, const PadState* pad, const HidTouchScreenState* touch)
{
    u64 now = _glfwPlatformGetTimerValue();
    double dt = clientControls.tick ? (double)(now - clientControls.tick) / _glfwPlatformGetTimerFrequency() : 0.0;
    clientControls.tick = now;
    if (dt > 0.125) dt = 0.125;
    if (w != clientControls.window) {
        clientControls.window = w;
        clientControls.keys = clientControls.mouse = 0;
        clientControls.mode = -1;
        clientControls.buttons = clientControls.blocked = 0;
    }
    if (!w) return;
    u64 held = pad ? padGetButtons(pad) : 0;
    HidAnalogStickState left = {0}, right = {0};
    if (pad) {
        left = padGetStickPos(pad, 0);
        right = padGetStickPos(pad, 1);
    }
    if (clientControls.mode != w->cursorMode) {
        clientControls.blocked |= held & clientControls.buttons;
        clientControls.mode = w->cursorMode;
    }
    clientControls.blocked &= held;
    u64 buttons = held & ~clientControls.blocked;
    u64 pressed = buttons & ~clientControls.buttons;
    clientControls.buttons = held;
    unsigned keys = 0, mouse = 0;
    double dx = 0, dy = 0;
    const int playing = w->cursorMode == GLFW_CURSOR_DISABLED;
    if (playing) {
        if (left.y > 9500) keys |= 1u << Forward;
        if (left.y < -9500) keys |= 1u << Backward;
        if (left.x < -9500) keys |= 1u << MoveLeft;
        if (left.x > 9500) keys |= 1u << MoveRight;
        if (buttons & HidNpadButton_B) keys |= 1u << Jump;
        if (buttons & HidNpadButton_X) keys |= 1u << Inventory;
        if (buttons & HidNpadButton_StickL) keys |= 1u << Sprint;
        if (buttons & HidNpadButton_StickR) keys |= 1u << Sneak;
        if (buttons & HidNpadButton_ZR) mouse |= 1;
        if (buttons & HidNpadButton_ZL) mouse |= 2;
        if (pressed & HidNpadButton_L) _glfwInputScroll(w, 0.0, 1.0);
        if (pressed & HidNpadButton_R) _glfwInputScroll(w, 0.0, -1.0);
        dx = clientAxis(right.x) * 1050.0 * dt;
        dy = -clientAxis(right.y) * 1050.0 * dt;
    } else {
        if (buttons & (HidNpadButton_A | HidNpadButton_ZR)) mouse |= 1;
        if (buttons & HidNpadButton_B) keys |= 1u << Pause;
        if (buttons & HidNpadButton_X) keys |= 1u << Confirm;
        if (buttons & HidNpadButton_Up) keys |= 1u << MenuUp;
        if (buttons & HidNpadButton_Down) keys |= 1u << MenuDown;
        if (buttons & HidNpadButton_Left) keys |= 1u << MenuLeft;
        if (buttons & HidNpadButton_Right) keys |= 1u << MenuRight;
        dx = clientAxis(left.x) * 840.0 * dt;
        dy = -clientAxis(left.y) * 840.0 * dt;
    }
    if (buttons & HidNpadButton_Plus) keys |= 1u << Pause;
    if (!playing && touch && touch->count) {
        _glfwInputCursorPos(w, touch->touches[0].x * w->nx.width / 1280.0,
                            touch->touches[0].y * w->nx.height / 720.0);
        mouse |= 1;
    } else if (dx || dy) {
        double x = w->virtualCursorPosX + dx, y = w->virtualCursorPosY + dy;
        if (!playing) {
            if (x < 0) x = 0;
            if (y < 0) y = 0;
            if (x > w->nx.width - 1) x = w->nx.width - 1;
            if (y > w->nx.height - 1) y = w->nx.height - 1;
        }
        _glfwInputCursorPos(w, x, y);
    }
    changeClientInputs(w, keys, mouse);
}
