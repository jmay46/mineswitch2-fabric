#include <assert.h>
#include <stdint.h>
#include <string.h>
#include <stdio.h>
typedef uint64_t u64;
typedef struct { int x,y; } HidAnalogStickState;
typedef struct { int count; struct { unsigned x,y; } touches[1]; } HidTouchScreenState;
typedef struct { u64 buttons; HidAnalogStickState sticks[2]; } PadState;
typedef struct { int cursorMode; struct { int width,height; } nx; double virtualCursorPosX, virtualCursorPosY; } _GLFWwindow;
enum { GLFW_KEY_W,GLFW_KEY_S,GLFW_KEY_A,GLFW_KEY_D,GLFW_KEY_SPACE,GLFW_KEY_E,GLFW_KEY_LEFT_CONTROL,GLFW_KEY_LEFT_SHIFT,GLFW_KEY_ESCAPE,GLFW_KEY_ENTER,GLFW_KEY_UP,GLFW_KEY_DOWN,GLFW_KEY_LEFT,GLFW_KEY_RIGHT };
enum { HidKeyboardKey_W,HidKeyboardKey_S,HidKeyboardKey_A,HidKeyboardKey_D,HidKeyboardKey_Space,HidKeyboardKey_E,HidKeyboardKey_LeftControl,HidKeyboardKey_LeftShift,HidKeyboardKey_Escape,HidKeyboardKey_Return,HidKeyboardKey_UpArrow,HidKeyboardKey_DownArrow,HidKeyboardKey_LeftArrow,HidKeyboardKey_RightArrow };
enum { GLFW_RELEASE,GLFW_PRESS,GLFW_CURSOR_DISABLED };
enum { GLFW_MOUSE_BUTTON_LEFT,GLFW_MOUSE_BUTTON_RIGHT };
enum { HidNpadButton_A=1,HidNpadButton_B=2,HidNpadButton_X=4,HidNpadButton_StickL=8,HidNpadButton_StickR=16,HidNpadButton_ZR=32,HidNpadButton_ZL=64,HidNpadButton_L=128,HidNpadButton_R=256,HidNpadButton_Up=512,HidNpadButton_Down=1024,HidNpadButton_Left=2048,HidNpadButton_Right=4096,HidNpadButton_Plus=8192 };
static int keys[14],mouse[2],clicks;static double scroll;
static u64 _glfwPlatformGetTimerFrequency(void){return 1000;}
static u64 _glfwPlatformGetTimerValue(void){static u64 tick;return tick+=40;}
static inline u64 padGetButtons(const PadState* p){return p->buttons;}
static inline HidAnalogStickState padGetStickPos(const PadState* p,int i){return p->sticks[i];}
static void _glfwInputKey(_GLFWwindow*w,int key,int scan,int val,int mods){keys[key]=val;}
static void _glfwInputCursorPos(_GLFWwindow*w,double x,double y){w->virtualCursorPosX=x;w->virtualCursorPosY=y;}
static void _glfwInputMouseClick(_GLFWwindow*w,int btn,int val,int mods){mouse[btn]=val;clicks++;}
static void _glfwInputScroll(_GLFWwindow*w,double x,double y){scroll+=y;}
#include "../rebuild-native/assembly/controls/client_input.h"
int main(void){
 _GLFWwindow win={.nx={1280,720}}; PadState pad={0}; HidTouchScreenState touch={.count=1,.touches={{100,200}}};
 resetClientControls(); clientInput(&win,&pad,&touch);
 assert(mouse[0]&&win.virtualCursorPosX==100&&win.virtualCursorPosY==200);
 pad.buttons=HidNpadButton_A; clientInput(&win,&pad,NULL); assert(mouse[0]&&clicks==1);
 pad.buttons=0; clientInput(&win,&pad,NULL); assert(!mouse[0]&&clicks==2);
 win.cursorMode=GLFW_CURSOR_DISABLED;pad.buttons=HidNpadButton_ZR|HidNpadButton_L;pad.sticks[0].y=22000;pad.sticks[1].x=20000;
 clientInput(&win,&pad,NULL);assert(mouse[0]&&keys[GLFW_KEY_W]&&scroll==1&&win.virtualCursorPosX>100);
 clientInput(&win,&pad,NULL);assert(scroll==1);
 clientInput(&win,NULL,NULL);assert(!mouse[0]&&!keys[GLFW_KEY_W]);
 pad.buttons=HidNpadButton_B; clientInput(&win,&pad,NULL);assert(keys[GLFW_KEY_SPACE]);win.cursorMode=0;
 clientInput(&win,&pad,NULL);assert(!keys[GLFW_KEY_SPACE]&&!keys[GLFW_KEY_ESCAPE]);pad.buttons=0;clientInput(&win,&pad,NULL);
 pad.buttons=HidNpadButton_B; clientInput(&win,&pad,NULL);assert(keys[GLFW_KEY_ESCAPE]);puts("Input mapping transitions passed");
}
