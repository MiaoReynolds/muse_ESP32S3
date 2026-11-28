#pragma once
#include <stdbool.h>
#include <stdint.h>
static inline bool muse_calendar_refresh_due(int64_t now, int64_t last,
    bool loading, bool was_visible, bool visible, bool failed)
{
    (void)was_visible;
    (void)failed;
    if (!visible || loading) return false;
    if (!last) return true;
    int64_t elapsed = now - last;
    return elapsed >= 900000000;
}
