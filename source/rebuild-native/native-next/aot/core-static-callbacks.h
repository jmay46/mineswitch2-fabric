#ifndef MINESWITCH_GLFW_STATIC_CALLBACKS_H
#define MINESWITCH_GLFW_STATIC_CALLBACKS_H

#include <stddef.h>
#include <ffi.h>

enum MineswitchCallbackHint {
    MINESWITCH_CALLBACK_DEFAULT = 0,
    MINESWITCH_CALLBACK_GLFW_CHAR = 1
};

typedef void (*MineswitchClosureHandler)(ffi_cif *, void *, void **, void *);

/* The generated LWJGL Callback.create supplies its prepared CIF before it saves
 * the function pointer. ENOTSUP means this callback has no compiled prototype. */
void *mineswitch_glfw_alloc_typed_kind(const ffi_cif *cif, size_t size, void **code, int hint);
void *mineswitch_glfw_alloc_typed(const ffi_cif *cif, size_t size, void **code);
ffi_status mineswitch_glfw_prepare_static_callback(ffi_closure *closure, ffi_cif *cif,
    MineswitchClosureHandler handler, void *user_data, void *code);
void *ffi_data_to_code_pointer(void *data);
void horizon_ffi_closure_counts(size_t *live, size_t *pools);

#endif
