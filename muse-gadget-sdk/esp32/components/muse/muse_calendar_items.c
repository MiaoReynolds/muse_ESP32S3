#include "muse_calendar_items.h"
#include "cJSON.h"
#include <string.h>

static void copy(char *out, size_t cap, const char *text)
{
    if (!text) text = "";
    size_t n = strnlen(text, cap - 1);
    while (n && ((unsigned char)text[n] & 0xc0) == 0x80) n--;
    memcpy(out, text, n);
    out[n] = 0;
    /* A title always occupies exactly one visual line. */
    for (size_t i = 0; i < n; i++) if (out[i] == '\n' || out[i] == '\r' || out[i] == '\t') out[i] = ' ';
}

bool muse_calendar_parse(const char *text, muse_calendar_items_t *out)
{
    memset(out, 0, sizeof(*out));
    /* Tolerate a Markdown fence, but never treat a prose paragraph as events. */
    const char *start = text ? strchr(text, '{') : NULL;
    cJSON *root = start ? cJSON_Parse(start) : NULL;
    cJSON *events = cJSON_GetObjectItemCaseSensitive(root, "events");
    const char *day = cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(root, "day"));
    bool valid = cJSON_IsObject(root) && cJSON_IsArray(events) && day && strlen(day) == 10;
    if (valid) {
        copy(out->timezone, sizeof(out->timezone), cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(root, "timezone")));
        copy(out->message, sizeof(out->message), cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(root, "message")));
        cJSON *event;
        cJSON_ArrayForEach(event, events) {
            if (out->count == MUSE_CALENDAR_ITEMS) break;
            const char *date = cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(event, "date"));
            if (!date || strcmp(date, day)) continue;
            const char *title = cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(event, "title"));
            const char *when = cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(event, "when"));
            if (!title || !title[0] || !when || !when[0]) { valid = false; break; }
            muse_calendar_item_t *item = &out->items[out->count++];
            copy(item->title, sizeof(item->title), title);
            copy(item->when, sizeof(item->when), when);
        }
    }
    cJSON_Delete(root);
    if (!valid) memset(out, 0, sizeof(*out));
    return valid;
}
