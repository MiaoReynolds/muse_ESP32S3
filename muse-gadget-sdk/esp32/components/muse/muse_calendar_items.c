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

static bool valid_day(const char *day)
{
    if (!day || strlen(day) != 10 || day[4] != '-' || day[7] != '-') return false;
    for (int i = 0; i < 10; i++) {
        if (i != 4 && i != 7 && (day[i] < '0' || day[i] > '9')) return false;
    }
    unsigned year = (day[0]-'0')*1000 + (day[1]-'0')*100 + (day[2]-'0')*10 + day[3]-'0';
    unsigned month = (day[5]-'0')*10 + day[6]-'0';
    unsigned date = (day[8]-'0')*10 + day[9]-'0';
    static const unsigned days[] = {31,28,31,30,31,30,31,31,30,31,30,31};
    if (!year || !month || month > 12 || !date) return false;
    bool leap = year % 4 == 0 && (year % 100 != 0 || year % 400 == 0);
    return date <= days[month-1] + (month == 2 && leap);
}

static bool parse(const char *text, muse_calendar_items_t *out, bool require_ok)
{
    memset(out, 0, sizeof(*out));
    /* Tolerate a Markdown fence, but never treat a prose paragraph as events. */
    const char *start = text ? strchr(text, '{') : NULL;
    cJSON *root = start ? cJSON_Parse(start) : NULL;
    cJSON *events = cJSON_GetObjectItemCaseSensitive(root, "events");
    const char *day = cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(root, "day"));
    const cJSON *status = cJSON_GetObjectItemCaseSensitive(root, "status");
    const char *outcome = cJSON_GetStringValue(status);
    bool ok = outcome && !strcmp(outcome, "ok");
    bool valid = cJSON_IsObject(root) && cJSON_IsArray(events) && valid_day(day) &&
                 (ok || (!require_ok && !status));
    if (valid) {
        memcpy(out->day, day, sizeof(out->day));
        copy(out->timezone, sizeof(out->timezone), cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(root, "timezone")));
        copy(out->message, sizeof(out->message), cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(root, "message")));
        cJSON *event;
        cJSON_ArrayForEach(event, events) {
            const char *date = cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(event, "date"));
            if (!valid_day(date)) { valid = false; break; }
            if (strcmp(date, day)) continue;
            const char *title = cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(event, "title"));
            const char *when = cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(event, "when"));
            if (!title || !title[0] || !when || !when[0]) { valid = false; break; }
            if (out->count == MUSE_CALENDAR_ITEMS) continue;
            muse_calendar_item_t *item = &out->items[out->count++];
            copy(item->title, sizeof(item->title), title);
            copy(item->when, sizeof(item->when), when);
        }
        /* Old caches could contain a failed query as an empty list with a message. */
        if (!ok && !out->count && out->message[0] &&
            strcmp(out->message, "今天没有日程") && strcmp(out->message, "No events")) valid = false;
        /* A reply containing only other dates cannot confirm today's empty agenda. */
        if (!out->count && cJSON_GetArraySize(events) > 0) valid = false;
    }
    cJSON_Delete(root);
    if (!valid) memset(out, 0, sizeof(*out));
    return valid;
}

bool muse_calendar_parse(const char *text, muse_calendar_items_t *out)
{
    return parse(text, out, false);
}

bool muse_calendar_parse_update(const char *text, muse_calendar_items_t *out)
{
    return parse(text, out, true);
}

static bool same_item(const muse_calendar_item_t *a, const muse_calendar_item_t *b)
{
    return !strcmp(a->title, b->title) && !strcmp(a->when, b->when);
}

bool muse_calendar_same_cards(const muse_calendar_items_t *a, const muse_calendar_items_t *b)
{
    if (a->count != b->count) return false;
    if (!a->count) return !strcmp(a->timezone, b->timezone);
    for (int i = 0; i < a->count; i++) {
        if (!same_item(&a->items[i], &b->items[i])) return false;
    }
    return true;
}

int muse_calendar_anchor(const muse_calendar_items_t *old, const muse_calendar_items_t *next, int index)
{
    if (index >= 0 && index < old->count && !strcmp(old->day, next->day)) {
        for (int i = 0; i < next->count; i++) {
            if (same_item(&old->items[index], &next->items[i])) return i;
        }
    }
    return index;
}
