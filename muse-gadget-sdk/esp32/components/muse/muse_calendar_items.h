#pragma once
#include <stdbool.h>
#define MUSE_CALENDAR_ITEMS 6
typedef struct { char title[192]; char when[128]; } muse_calendar_item_t;
typedef struct {
    int count;
    char timezone[64];
    char message[256];
    muse_calendar_item_t items[MUSE_CALENDAR_ITEMS];
} muse_calendar_items_t;
bool muse_calendar_parse(const char *text, muse_calendar_items_t *out);
