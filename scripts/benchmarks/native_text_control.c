/* Offline benchmark only. The caller provides n bytes of source/destination. */
#include <stddef.h>

size_t office_filter_controls(const unsigned char *src, size_t n, unsigned char *dst) {
    size_t j = 0;
    for (size_t i = 0; i < n; ++i) {
        unsigned char c = src[i];
        if (c >= 32 || c == 9 || c == 10) dst[j++] = c;
    }
    return j;
}
