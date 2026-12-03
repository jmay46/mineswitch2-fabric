/* Exercise the actual GLFW/OpenGL C typedefs and LWJGL's real libffi argument types. */
#define GLFW_INCLUDE_NONE
#include <GLFW/glfw3.h>
#include <GL/glcorearb.h>
#include "core-static-callbacks.h"
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

enum Kind {
    ERROR, CLOSE, REFRESH, POS, SIZE, FRAMEBUFFER, FOCUS, ICONIFY, MAXIMIZE, ENTER, CHAR,
    SCALE, CURSOR, SCROLL, MOUSE, KEY, CHAR_MODS, DROP, MONITOR, JOYSTICK, GL_DEBUG, KIND_COUNT
};
static const char *const shapes[KIND_COUNT] = {
    "ip","p","p","pii","pii","pii","pu","pu","pu","pu","pu",
    "pff","pdd","pdd","piii","piiii","pui","pip","pi","ii","uuuuipp"
};
typedef union { int i; unsigned u; void *p; float f; double d; } Value;
typedef struct {
    enum Kind kind;
    ffi_cif cif;
    ffi_type *types[7];
    Value values[7];
    ffi_closure *slot;
    void *code;
    unsigned calls;
} Fixture;
static int window_token, monitor_token, debug_token;
static const char *paths[] = { "one", "two" };
static char dispatch_message[] = "GLFW and GL diagnostic";

static ffi_type *type(char c) {
    switch (c) {
        case 'i': return &ffi_type_sint32;
        case 'u': return &ffi_type_uint32;
        case 'p': return &ffi_type_pointer;
        case 'd': return &ffi_type_double;
        case 'f': return &ffi_type_float;
        default: return NULL;
    }
}

static void capture(ffi_cif *cif, void *result, void **args, void *data) {
    Fixture *f = data;
    assert(cif == &f->cif && result != NULL);
    for (unsigned i = 0; i < cif->nargs; ++i)
        assert(memcmp(args[i], &f->values[i], cif->arg_types[i]->size) == 0);
    ++f->calls;
}

static void describe(Fixture *f, enum Kind kind, int salt) {
    memset(f, 0, sizeof(*f));
    f->kind = kind;
    const char *shape = shapes[kind];
    for (unsigned i = 0; shape[i]; ++i) {
        f->types[i] = type(shape[i]);
        switch (shape[i]) {
            case 'i': f->values[i].i = -65537 - (int)i - salt; break;
            case 'u': f->values[i].u = 0xd0180722u + i + (unsigned)salt; break;
            case 'p': f->values[i].p = &window_token; break;
            case 'f': f->values[i].f = 7.5f + i + (float)salt; break;
            case 'd': f->values[i].d = -0x1.0045879abcdep+24 + i - salt; break;
        }
    }
    if (kind == FOCUS || kind == ICONIFY || kind == MAXIMIZE || kind == ENTER) f->values[1].u = 1;
    if (kind == ERROR) f->values[1].p = dispatch_message;
    if (kind == MONITOR) f->values[0].p = &monitor_token;
    if (kind == DROP) { f->values[1].i = 2; f->values[2].p = paths; }
    if (kind == GL_DEBUG) { f->values[5].p = dispatch_message; f->values[6].p = &debug_token; }
    assert(ffi_prep_cif(&f->cif, FFI_DEFAULT_ABI, (unsigned)strlen(shape), &ffi_type_void, f->types) == FFI_OK);
}

static void bind(Fixture *f, MineswitchClosureHandler handler) {
    int hint = f->kind == CHAR ? MINESWITCH_CALLBACK_GLFW_CHAR : MINESWITCH_CALLBACK_DEFAULT;
    f->slot = mineswitch_glfw_alloc_typed_kind(&f->cif, sizeof(ffi_closure), &f->code, hint);
    assert(f->slot != NULL && f->code != NULL && (void *)f->slot != f->code);
    assert(mineswitch_glfw_prepare_static_callback(f->slot, &f->cif, handler, f, f->code) == FFI_OK);
    assert(f->slot->cif == &f->cif && f->slot->user_data == f && f->slot->fun == handler);
    assert(ffi_data_to_code_pointer(f->slot) == f->code);
}

static void invoke(Fixture *f) {
    void *p = f->code;
    Value *a = f->values;
    GLFWwindow *w = (GLFWwindow *)&window_token;
    switch (f->kind) {
        case ERROR: ((GLFWerrorfun)p)(a[0].i, a[1].p); break;
        case CLOSE: ((GLFWwindowclosefun)p)(w); break;
        case REFRESH: ((GLFWwindowrefreshfun)p)(w); break;
        case POS: ((GLFWwindowposfun)p)(w, a[1].i, a[2].i); break;
        case SIZE: ((GLFWwindowsizefun)p)(w, a[1].i, a[2].i); break;
        case FRAMEBUFFER: ((GLFWframebuffersizefun)p)(w, a[1].i, a[2].i); break;
        case FOCUS: ((GLFWwindowfocusfun)p)(w, (int)a[1].u); break;
        case ICONIFY: ((GLFWwindowiconifyfun)p)(w, (int)a[1].u); break;
        case MAXIMIZE: ((GLFWwindowmaximizefun)p)(w, (int)a[1].u); break;
        case ENTER: ((GLFWcursorenterfun)p)(w, (int)a[1].u); break;
        case CHAR: ((GLFWcharfun)p)(w, a[1].u); break;
        case SCALE: ((GLFWwindowcontentscalefun)p)(w, a[1].f, a[2].f); break;
        case CURSOR: ((GLFWcursorposfun)p)(w, a[1].d, a[2].d); break;
        case SCROLL: ((GLFWscrollfun)p)(w, a[1].d, a[2].d); break;
        case MOUSE: ((GLFWmousebuttonfun)p)(w, a[1].i, a[2].i, a[3].i); break;
        case KEY: ((GLFWkeyfun)p)(w, a[1].i, a[2].i, a[3].i, a[4].i); break;
        case CHAR_MODS: ((GLFWcharmodsfun)p)(w, a[1].u, a[2].i); break;
        case DROP: ((GLFWdropfun)p)(w, a[1].i, a[2].p); break;
        case MONITOR: ((GLFWmonitorfun)p)(a[0].p, a[1].i); break;
        case JOYSTICK: ((GLFWjoystickfun)p)(a[0].i, a[1].i); break;
        case GL_DEBUG:
            ((GLDEBUGPROC)p)(a[0].u, a[1].u, a[2].u, a[3].u, a[4].i, a[5].p, a[6].p); break;
        default: assert(0);
    }
}

static void negative_and_capacity(void) {
    Fixture key, cursor, character;
    describe(&key, KEY, 0); describe(&cursor, CURSOR, 0); describe(&character, CHAR, 0);
    void *entry = (void *)(uintptr_t)1;
    assert(mineswitch_glfw_alloc_typed_kind(&key.cif, sizeof(ffi_closure), &entry, 1) == NULL);
    assert(entry == NULL && errno == ENOTSUP);
    ffi_cif wrong;
    assert(ffi_prep_cif(&wrong, FFI_DEFAULT_ABI, 0, &ffi_type_double, NULL) == FFI_OK);
    assert(mineswitch_glfw_alloc_typed(&wrong, sizeof(ffi_closure), &entry) == NULL && errno == ENOTSUP);
    assert(mineswitch_glfw_alloc_typed(&key.cif, sizeof(ffi_closure)-1, &entry) == NULL && errno == EINVAL);
    void *addr[16]; ffi_closure *slots[16];
    for (int i = 0; i < 16; ++i) {
        slots[i] = mineswitch_glfw_alloc_typed(&key.cif, sizeof(ffi_closure), &addr[i]);
        assert(slots[i] && addr[i]);
        for (int j = 0; j < i; ++j) assert(addr[j] != addr[i]);
    }
    assert(mineswitch_glfw_alloc_typed(&key.cif, sizeof(ffi_closure), &entry) == NULL && errno == ENOMEM);
    bind(&character, capture); invoke(&character); ffi_closure_free(character.slot);
    assert(mineswitch_glfw_prepare_static_callback(slots[0], &cursor.cif, capture, &key, addr[0]) != FFI_OK);
    assert(mineswitch_glfw_prepare_static_callback(slots[0], &key.cif, capture, &key, addr[1]) != FFI_OK);
    for (int i = 0; i < 16; ++i) ffi_closure_free(slots[i]);
    /* Unprepared layout-only allocation performed by Callback.<clinit>. */
    void *probe = ffi_closure_alloc(sizeof(ffi_closure), &entry);
    assert(probe && entry && probe != entry);
    ffi_closure_free(probe);
    assert(ffi_data_to_code_pointer(probe) == NULL);
}

static void release_in_callback(ffi_cif *cif, void *ret, void **args, void *data) {
    Fixture *f = data;
    capture(cif, ret, args, data);
    ffi_closure_free(f->slot);
    void *other_code;
    void *other = mineswitch_glfw_alloc_typed(cif, sizeof(ffi_closure), &other_code);
    assert(other && other != (void *)f->slot && other_code != f->code);
    ffi_closure_free(other);
}

static void *worker(void *number) {
    int id = *(int *)number;
    for (int i = 0; i < 200; ++i) {
        Fixture f;
        describe(&f, CURSOR, id + i); bind(&f, capture); invoke(&f);
        assert(f.calls == 1); ffi_closure_free(f.slot);
    }
    return NULL;
}

int main(void) {
    Fixture fixture[KIND_COUNT];
    for (int i = 0; i < KIND_COUNT; ++i) {
        describe(&fixture[i], (enum Kind)i, i);
        bind(&fixture[i], capture);
        for (int j = 0; j < i; ++j) assert(fixture[i].code != fixture[j].code);
    }
    for (int i = KIND_COUNT-1; i >= 0; --i) {
        invoke(&fixture[i]); assert(fixture[i].calls == 1);
        ffi_closure_free(fixture[i].slot);
    }
    negative_and_capacity();
    Fixture reentrant;
    describe(&reentrant, MOUSE, 5); bind(&reentrant, release_in_callback); invoke(&reentrant);
    assert(reentrant.calls == 1 && ffi_data_to_code_pointer(reentrant.slot) == NULL);
    pthread_t threads[8]; int ids[8];
    for (int t = 0; t < 8; ++t) {
        ids[t] = t; assert(pthread_create(&threads[t], NULL, worker, &ids[t]) == 0);
    }
    for (int t = 0; t < 8; ++t) assert(pthread_join(threads[t], NULL) == 0);
    size_t live, banks;
    horizon_ffi_closure_counts(&live, &banks);
    assert(live == 0 && banks == 0);
    puts("AOT_TYPED_CALLBACK_HOST_PASS glfw=20 opengl_debug=1 concurrent_dispatches=1600 reentrant_free=1");
}
