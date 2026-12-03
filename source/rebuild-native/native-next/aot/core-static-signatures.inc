/*
 * Each row holds a genuine callback prototype and the corresponding LWJGL CIF.
 * p: pointer, i: sint32, u: uint32, f: float, d: double. All return void.
 * Unqualified GLFWwindow/GLFWmonitor are GLFW's own opaque struct tags.
 */
SIG(error, "ip", 0, (int error, const char *message), (&error, &message))
SIG(window, "p", 0, (GLFWwindow *window), (&window))
SIG(window_pos, "pii", 0, (GLFWwindow *window, int x, int y), (&window, &x, &y))
SIG(window_boolean, "pu", 0, (GLFWwindow *window, int state), (&window, &state))
SIG(character, "pu", 1, (GLFWwindow *window, unsigned int codepoint), (&window, &codepoint))
SIG(window_scale, "pff", 0, (GLFWwindow *window, float x, float y), (&window, &x, &y))
SIG(cursor, "pdd", 0, (GLFWwindow *window, double x, double y), (&window, &x, &y))
SIG(mouse_button, "piii", 0, (GLFWwindow *window, int button, int action, int mods), (&window, &button, &action, &mods))
SIG(key, "piiii", 0, (GLFWwindow *window, int key, int scan, int action, int mods), (&window, &key, &scan, &action, &mods))
SIG(char_mods, "pui", 0, (GLFWwindow *window, unsigned int codepoint, int mods), (&window, &codepoint, &mods))
SIG(drop, "pip", 0, (GLFWwindow *window, int count, const char **paths), (&window, &count, &paths))
SIG(monitor, "pi", 0, (GLFWmonitor *monitor, int event), (&monitor, &event))
SIG(joystick, "ii", 0, (int joystick, int event), (&joystick, &event))
SIG(gl_debug, "uuuuipp", 0, (unsigned int source, unsigned int type, unsigned int id, unsigned int severity, int length, const char *message, const void *user), (&source, &type, &id, &severity, &length, &message, &user))
