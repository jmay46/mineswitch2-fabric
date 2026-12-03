/* LWJGL's generated memory-access binding requests POSIX-aligned allocation.
 * devkitA64/newlib exports memalign with the same free() ownership. */
#include <errno.h>
#include <malloc.h>
#include <stddef.h>

static inline int lwjgl_horizon_posix_memalign(void **result, size_t alignment, size_t size) {
    if (alignment < sizeof(void *) || (alignment & (alignment - 1)) != 0) {
        return EINVAL;
    }
    void *block = memalign(alignment, size);
    if (block == NULL && size != 0) return ENOMEM;
    *result = block;
    return 0;
}
#define posix_memalign lwjgl_horizon_posix_memalign
