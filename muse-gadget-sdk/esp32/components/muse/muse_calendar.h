#pragma once
#include <stdbool.h>
#include "lvgl.h"
#ifdef __cplusplus
extern "C" {
#endif
bool muse_calendar_request(void);
void muse_calendar_result(const char *text);
void muse_calendar_build(lv_obj_t *tv, unsigned column, const lv_font_t *(*font_for)(const char *));
void muse_calendar_tick(bool visible);
lv_obj_t *muse_calendar_tile(void);
#ifdef __cplusplus
}
#endif
