/* Ahead-of-time GLFW and OpenGL callback entry points for LWJGL 3.3.3. */
#include "core-static-callbacks.h"
#include <errno.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <string.h>

typedef struct GLFWwindow GLFWwindow;
typedef struct GLFWmonitor GLFWmonitor;
typedef void (*EntryPoint)(void);

_Static_assert(sizeof(int) == 4 && sizeof(unsigned int) == 4, "GLFW uses 32-bit int");
_Static_assert(sizeof(float) == 4 && sizeof(double) == 8, "Unexpected GLFW scalar ABI");

#define SIG(id, types, hint, parameters, arguments) SIGNATURE_##id,
enum Signature {
#include "core-static-signatures.inc"
    SIGNATURE_COUNT
};
#undef SIG

#define SIG(id, types, hint, parameters, arguments) [SIGNATURE_##id] = { types, hint },
static const struct {
    const char *types;
    int hint;
} signatures[SIGNATURE_COUNT] = {
#include "core-static-signatures.inc"
};
#undef SIG

/* Different simultaneously live callbacks of the same type require different
 * callable addresses. Each address below has a fixed, correctly typed body. */
#define SLOTS(X, id, parameters, arguments) \
    X(0,id,parameters,arguments)  X(1,id,parameters,arguments)  \
    X(2,id,parameters,arguments)  X(3,id,parameters,arguments)  \
    X(4,id,parameters,arguments)  X(5,id,parameters,arguments)  \
    X(6,id,parameters,arguments)  X(7,id,parameters,arguments)  \
    X(8,id,parameters,arguments)  X(9,id,parameters,arguments)  \
    X(10,id,parameters,arguments) X(11,id,parameters,arguments) \
    X(12,id,parameters,arguments) X(13,id,parameters,arguments) \
    X(14,id,parameters,arguments) X(15,id,parameters,arguments)

static void dispatch(enum Signature signature, unsigned index, void **arguments);
#define VALUES(...) __VA_ARGS__
#define MAKE_SLOT(n,id,parameters,arguments) \
    static void id##_##n parameters { \
        void *values[] = { VALUES arguments }; \
        dispatch(SIGNATURE_##id, n, values); \
    }
#define SIG(id, types, hint, parameters, arguments) SLOTS(MAKE_SLOT,id,parameters,arguments)
#include "core-static-signatures.inc"
#undef SIG
#undef MAKE_SLOT
#undef VALUES

enum { SLOTS_PER_SIGNATURE = 16 };
#define ADDRESS(n,id,parameters,arguments) (EntryPoint)id##_##n,
#define SIG(id, types, hint, parameters, arguments) \
    [SIGNATURE_##id] = { SLOTS(ADDRESS,id,parameters,arguments) },
static EntryPoint const code_table[SIGNATURE_COUNT][SLOTS_PER_SIGNATURE] = {
#include "core-static-signatures.inc"
};
#undef SIG
#undef ADDRESS
#undef SLOTS

typedef struct {
    ffi_closure metadata;
    bool allocated;
    bool releasing;
    unsigned active;
    EntryPoint code;
    enum Signature signature;
} Slot;
static Slot table[SIGNATURE_COUNT][SLOTS_PER_SIGNATURE];
static atomic_flag table_lock = ATOMIC_FLAG_INIT;

static void lock_table(void) {
    while (atomic_flag_test_and_set_explicit(&table_lock, memory_order_acquire)) { }
}
static void unlock_table(void) {
    atomic_flag_clear_explicit(&table_lock, memory_order_release);
}

/* Scan by address instead of dereferencing an unchecked caller-provided pointer. */
static Slot *find_slot(const void *data) {
    for (unsigned row = 0; row < SIGNATURE_COUNT; ++row)
        for (unsigned col = 0; col < SLOTS_PER_SIGNATURE; ++col) {
            Slot *slot = &table[row][col];
            if (slot->allocated && &slot->metadata == data) return slot;
        }
    return NULL;
}

static char type_code(const ffi_type *type) {
    if (type == &ffi_type_pointer) return 'p';
    if (type == &ffi_type_sint32) return 'i';
    if (type == &ffi_type_uint32) return 'u';
    if (type == &ffi_type_float) return 'f';
    if (type == &ffi_type_double) return 'd';
    return '?';
}

static enum Signature classify(const ffi_cif *cif, int hint) {
    char types[8];
    if (!cif || cif->abi != FFI_DEFAULT_ABI || cif->rtype != &ffi_type_void ||
        !cif->arg_types || cif->nargs == 0 || cif->nargs >= sizeof(types)) return SIGNATURE_COUNT;
    for (unsigned i = 0; i < cif->nargs; ++i) types[i] = type_code(cif->arg_types[i]);
    types[cif->nargs] = 0;
    for (unsigned i = 0; i < SIGNATURE_COUNT; ++i) {
        if (hint == signatures[i].hint && strcmp(types, signatures[i].types) == 0)
            return (enum Signature)i;
    }
    return SIGNATURE_COUNT;
}

static void *allocate(enum Signature signature, size_t size, void **code) {
    if (!code) { errno = EINVAL; return NULL; }
    *code = NULL;
    if (size != sizeof(ffi_closure)) { errno = EINVAL; return NULL; }
    if (signature == SIGNATURE_COUNT) { errno = ENOTSUP; return NULL; }
    lock_table();
    for (unsigned i = 0; i < SLOTS_PER_SIGNATURE; ++i) {
        Slot *slot = &table[signature][i];
        if (slot->allocated) continue;
        slot->allocated = true;
        slot->signature = signature;
        slot->code = code_table[signature][i];
        *code = (void *)slot->code;
        unlock_table();
        return &slot->metadata;
    }
    unlock_table();
    errno = ENOMEM;
    return NULL;
}

void *mineswitch_glfw_alloc_typed_kind(const ffi_cif *cif, size_t size, void **code, int hint) {
    return allocate(classify(cif, hint), size, code);
}

void *mineswitch_glfw_alloc_typed(const ffi_cif *cif, size_t size, void **code) {
    return mineswitch_glfw_alloc_typed_kind(cif, size, code, MINESWITCH_CALLBACK_DEFAULT);
}

/* The original Callback class initializer first compares writable and callable
 * addresses to choose its pointer registry. Keep that probe and the old
 * standalone error-callback application working without a CIF argument. */
void *ffi_closure_alloc(size_t size, void **code) {
    return allocate(SIGNATURE_error, size, code);
}

ffi_status mineswitch_glfw_prepare_static_callback(ffi_closure *closure, ffi_cif *cif,
        MineswitchClosureHandler handler, void *user_data, void *code) {
    lock_table();
    Slot *slot = find_slot(closure);
    if (!slot || !handler || code != (void *)slot->code || slot->releasing || closure->fun ||
        classify(cif, signatures[slot->signature].hint) != slot->signature) {
        unlock_table();
        return FFI_BAD_TYPEDEF;
    }
    closure->cif = cif;
    closure->user_data = user_data;
    closure->fun = handler;
    unlock_table();
    return FFI_OK;
}

static void dispatch(enum Signature signature, unsigned index, void **arguments) {
    Slot *slot = &table[signature][index];
    lock_table();
    if (!slot->allocated || slot->releasing || !slot->metadata.fun) {
        unlock_table();
        return;
    }
    ++slot->active;
    ffi_cif *cif = slot->metadata.cif;
    MineswitchClosureHandler handler = slot->metadata.fun;
    void *user_data = slot->metadata.user_data;
    unlock_table();
    /* The Java callback may reenter GLFW or release its own closure. */
    ffi_arg unused_result = 0;
    handler(cif, &unused_result, arguments, user_data);
    lock_table();
    if (--slot->active == 0 && slot->releasing) memset(slot, 0, sizeof(*slot));
    unlock_table();
}

void *ffi_data_to_code_pointer(void *data) {
    lock_table();
    Slot *slot = find_slot(data);
    void *code = slot && !slot->releasing ? (void *)slot->code : NULL;
    unlock_table();
    return code;
}

void ffi_closure_free(void *data) {
    lock_table();
    Slot *slot = find_slot(data);
    if (slot) {
        slot->releasing = true;
        if (!slot->active) memset(slot, 0, sizeof(*slot));
    }
    unlock_table();
}

void horizon_ffi_closure_counts(size_t *live, size_t *pools) {
    size_t count = 0;
    lock_table();
    for (unsigned row = 0; row < SIGNATURE_COUNT; ++row)
        for (unsigned col = 0; col < SLOTS_PER_SIGNATURE; ++col)
            count += table[row][col].allocated ? 1u : 0u;
    unlock_table();
    *live = count;
    *pools = count ? 1 : 0;
}
