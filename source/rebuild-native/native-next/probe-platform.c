/* Link the same libraries needed for the GLFW window and OpenAL backend ahead of the JDK. */
#define GLFW_INCLUDE_NONE
#include <GLFW/glfw3.h>
#include <AL/alc.h>
int main(void) {
    if (!glfwInit()) return 1;
    GLFWwindow *win = glfwCreateWindow(1280, 720, "client", 0, 0);
    if (win) { glfwMakeContextCurrent(win); glfwSwapBuffers(win); glfwDestroyWindow(win); }
    ALCdevice *device = alcOpenDevice(0);
    if (device) alcCloseDevice(device);
    glfwTerminate();
    return 0;
}
