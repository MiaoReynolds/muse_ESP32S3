#include "muse_calendar.h"
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "freertos/FreeRTOS.h"
#include "freertos/portmacro.h"
#include "esp_timer.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "nvs.h"
#include "muse_text.h"
#include "muse_calendar_items.h"
#include "muse_theme_lvgl.h"
#include "muse_calendar_refresh.h"

/* The same dark surfaces and lavender accent as Settings / Latest reply. */
#define COLOR_TEXT 0xf2efff
#define COLOR_DIM 0x8b84a8
#define COLOR_CARD 0x1c1630
#define COLOR_EDGE 0x2e2552
#define COLOR_ACCENT 0xa77dff

#define CAL_CAP 4096
#define CARD_PITCH 86
static portMUX_TYPE s_lock = portMUX_INITIALIZER_UNLOCKED;
static muse_calendar_items_t s_agenda, s_items;
static unsigned s_revision, s_shown, s_agenda_revision, s_shown_agenda;
static bool s_agenda_valid, s_cache_dirty;
static bool s_failed, s_loading, s_visible;
static int64_t s_started, s_last_refresh;
static lv_obj_t *s_tile, *s_scroll, *s_status;
static bool s_cards_rendered;
static bool s_curve_pending;
static const lv_font_t *(*s_font)(const char *);

static bool plausible_today(const char *day, time_t now)
{
    if (now < 1700000000) return true;  /* SNTP has not set the clock yet. */
    /* The calendar's civil day can be on either side of the UTC date. */
    time_t earlier = now - 86400, later = now + 86400;
    struct tm utc;
    char first[11], last[11];
    if (!gmtime_r(&earlier, &utc) || !strftime(first, sizeof(first), "%Y-%m-%d", &utc) ||
        !gmtime_r(&later, &utc) || !strftime(last, sizeof(last), "%Y-%m-%d", &utc)) return true;
    return strcmp(day, first) >= 0 && strcmp(day, last) <= 0;
}

/* Only the session task writes NVS. UI reads a bounded snapshot under the lock. */
void muse_calendar_result(const char *text)
{
    /* Successful replies come only from the session task. The UI can report
     * a failed submission with NULL and never touches the parser workspace. */
    static muse_calendar_items_t candidate;
    time_t updated = time(NULL);
    bool ok = text && strnlen(text, CAL_CAP) < CAL_CAP &&
              muse_calendar_parse_update(text, &candidate) && plausible_today(candidate.day, updated);
    bool cached_plausible = ok && plausible_today(s_agenda.day, updated);
    bool store = false;
    portENTER_CRITICAL(&s_lock);
    if (ok) {
        if (s_agenda_valid && !strcmp(candidate.timezone, s_agenda.timezone) &&
            cached_plausible && strcmp(candidate.day, s_agenda.day) < 0) {
            ok = false;
        } else if (!s_agenda_valid || strcmp(candidate.day, s_agenda.day) ||
                   strcmp(candidate.timezone, s_agenda.timezone) ||
                   !muse_calendar_same_cards(&s_agenda, &candidate)) {
            s_agenda = candidate;
            s_agenda_valid = true;
            s_agenda_revision++;
            s_cache_dirty = true;
        }
        store = ok && s_cache_dirty;
    }
    s_failed = !ok;
    s_loading = false;
    s_revision++;
    portEXIT_CRITICAL(&s_lock);
    if (store) {
        nvs_handle_t h;
        esp_err_t err = nvs_open("muse_calendar", NVS_READWRITE, &h);
        if (err == ESP_OK) {
            err = nvs_set_str(h, "today_agenda", text);
            if (err == ESP_OK) {
                nvs_set_i64(h, "updated", (int64_t)updated);  /* boot refresh hint */
                err = nvs_commit(h);
            }
            nvs_close(h);
        }
        s_cache_dirty = err != ESP_OK;
        if (err != ESP_OK) ESP_LOGW("muse_calendar", "cache write failed: %s", esp_err_to_name(err));
    }
}

static void refresh(void)
{
    int64_t now = esp_timer_get_time();
    portENTER_CRITICAL(&s_lock);
    bool busy = s_loading || (s_last_refresh && now - s_last_refresh < 10000000);
    if (!busy) {
        s_loading = true;
        s_failed = false;
        s_started = s_last_refresh = now;
        s_revision++;
    }
    portEXIT_CRITICAL(&s_lock);
    if (!busy && !muse_calendar_request()) muse_calendar_result(NULL);
}

lv_obj_t *muse_calendar_tile(void) { return s_tile; }

/* Resize opaque cards instead of scaling their rasterized subtrees. Vertical
 * geometry stays fixed; only visible cards are updated, at most 30 times/s. */
static void schedule_curve(lv_event_t *event)
{
    (void)event;
    s_curve_pending = true;
}

static void curve_cards(void)
{
    s_curve_pending = false;
    int center = lv_obj_get_height(s_tile) / 2;
    int scroll = lv_obj_get_scroll_y(s_scroll);
    uint32_t count = lv_obj_get_child_count(s_scroll);
    for (uint32_t i = 0; i < count; i++) {
        lv_obj_t *bubble = lv_obj_get_child(s_scroll, i);
        int y = lv_obj_get_y(s_scroll) + lv_obj_get_style_pad_top(s_scroll, 0)
              + (int)i * CARD_PITCH + 38 - scroll;
        if (y + 38 < lv_obj_get_y(s_scroll) || y - 38 > lv_obj_get_y(s_scroll) + lv_obj_get_height(s_scroll)) continue;
        int distance = y - center;
        if (distance < 0) distance = -distance;
        if (distance > 180) distance = 180;
        int width = (350 - distance * distance * 108 / (180 * 180)) & ~3;
        if (lv_obj_get_width(bubble) != width) {
            lv_obj_set_width(bubble, width);
            lv_obj_set_x(bubble, (350 - width) / 2);
            lv_obj_set_width(lv_obj_get_child(bubble, 1), width - 46);
            lv_obj_set_width(lv_obj_get_child(bubble, 2), width - 46);
        }
    }
}

static void set_card_label(lv_obj_t *label, const char *text)
{
    if (strcmp(lv_label_get_text(label), text)) {
        lv_obj_set_style_text_font(label, s_font(text), 0);
        lv_label_set_text(label, text);
    }
}

static void card(const char *title, const char *when, int index)
{
    lv_obj_t *existing = lv_obj_get_child(s_scroll, index);
    if (existing) {
        set_card_label(lv_obj_get_child(existing, 1), title);
        set_card_label(lv_obj_get_child(existing, 2), when);
        return;
    }
    lv_obj_t *bubble = lv_obj_create(s_scroll);
    lv_obj_remove_style_all(bubble);
    lv_obj_set_size(bubble, 350, 76);
    lv_obj_set_pos(bubble, 0, index * CARD_PITCH);
    lv_obj_set_style_radius(bubble, 18, 0);
    muse_theme_set_style_bg_color(bubble, lv_color_hex(COLOR_CARD), 0);
    lv_obj_set_style_bg_opa(bubble, LV_OPA_COVER, 0);
    lv_obj_set_style_border_width(bubble, 0, 0);
    lv_obj_remove_flag(bubble, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_add_flag(bubble, LV_OBJ_FLAG_SCROLL_CHAIN_VER | LV_OBJ_FLAG_SCROLL_CHAIN_HOR);
    lv_obj_t *dot = lv_obj_create(bubble);
    lv_obj_remove_style_all(dot);
    lv_obj_set_size(dot, 3, 28);
    lv_obj_set_pos(dot, 14, 24);
    lv_obj_set_style_radius(dot, 3, 0);
    muse_theme_set_style_bg_color(dot, lv_color_hex(index == 0 ? COLOR_ACCENT : COLOR_DIM), 0);
    lv_obj_set_style_bg_opa(dot, LV_OPA_COVER, 0);
    lv_obj_t *label = lv_label_create(bubble);
    lv_obj_set_size(label, 304, 25);
    lv_obj_set_pos(label, 28, 14);
    lv_label_set_long_mode(label, LV_LABEL_LONG_DOT);
    lv_obj_set_style_text_font(label, s_font(title), 0);
    muse_theme_set_style_text_color(label, lv_color_hex(COLOR_TEXT), 0);
    lv_label_set_text(label, title);
    label = lv_label_create(bubble);
    lv_obj_set_size(label, 304, 21);
    lv_obj_set_pos(label, 28, 42);
    lv_label_set_long_mode(label, LV_LABEL_LONG_DOT);
    lv_obj_set_style_text_font(label, s_font(when), 0);
    muse_theme_set_style_text_color(label, lv_color_hex(index == 0 ? 0xb7a2df : COLOR_DIM), 0);
    lv_label_set_text(label, when);
}

static void render_cards(bool valid, int scroll)
{
    int wanted = valid && s_items.count ? s_items.count : 1;
    while (lv_obj_get_child_count(s_scroll) > (uint32_t)wanted) {
        lv_obj_delete(lv_obj_get_child(s_scroll, -1));
    }
    if (valid && s_items.count) {
        for (int i = 0; i < s_items.count; i++) card(s_items.items[i].title, s_items.items[i].when, i);
    } else if (valid) {
        card("今天没有日程", s_items.timezone, 0);
    } else {
        card("还没有日程", "联网后将自动同步", 0);
    }
    lv_obj_update_layout(s_scroll);
    lv_obj_scroll_to_y(s_scroll, scroll, LV_ANIM_OFF);
    curve_cards();
}

void muse_calendar_build(lv_obj_t *tv, unsigned column, const lv_font_t *(*font_for)(const char *))
{
    s_font = font_for;
    nvs_handle_t h;
    if (nvs_open("muse_calendar", NVS_READONLY, &h) == ESP_OK) {
        char *text = heap_caps_malloc(CAL_CAP, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
        size_t n = CAL_CAP;
        if (text && nvs_get_str(h, "today_agenda", text, &n) == ESP_OK) {
            s_agenda_valid = muse_calendar_parse(text, &s_agenda);
        }
        free(text);
        int64_t updated = 0;
        nvs_get_i64(h, "updated", &updated);
        nvs_close(h);
        /* A reboot should not force a fresh query if a recent cache is dated. */
        time_t now = time(NULL);
        if (s_agenda_valid && now > 1700000000 && now >= updated && now - updated < 900) {
            int64_t age = (int64_t)(now - updated) * 1000000;
            s_last_refresh = esp_timer_get_time() - age;
            if (!s_last_refresh) s_last_refresh = 1;
        }
    }
    s_agenda_revision = 1;
    s_revision = 1;
    s_tile = lv_tileview_add_tile(tv, column, 0, column ? LV_DIR_HOR : LV_DIR_RIGHT);
    muse_theme_set_style_bg_color(s_tile, lv_color_black(), 0);
    lv_obj_set_style_bg_opa(s_tile, LV_OPA_COVER, 0);
    lv_obj_remove_flag(s_tile, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_t *title = lv_label_create(s_tile);
    lv_label_set_text(title, "今日日程");
    lv_obj_set_style_text_font(title, s_font("今日日程"), 0);
    muse_theme_set_style_text_color(title, lv_color_hex(COLOR_DIM), 0);
    lv_obj_align(title, LV_ALIGN_TOP_MID, 0, 55);
    s_status = lv_label_create(s_tile);
    lv_label_set_text(s_status, "");
    lv_obj_set_size(s_status, 320, 18);
    lv_label_set_long_mode(s_status, LV_LABEL_LONG_DOT);
    lv_obj_set_style_text_align(s_status, LV_TEXT_ALIGN_CENTER, 0);
    muse_theme_set_style_text_color(s_status, lv_color_hex(COLOR_DIM), 0);
    lv_obj_align(s_status, LV_ALIGN_TOP_MID, 0, 82);
    s_scroll = lv_obj_create(s_tile);
    lv_obj_remove_style_all(s_scroll);
    lv_obj_set_size(s_scroll, 350, 292);
    lv_obj_align(s_scroll, LV_ALIGN_TOP_MID, 0, 112);
    lv_obj_set_scroll_dir(s_scroll, LV_DIR_VER);
    lv_obj_set_scrollbar_mode(s_scroll, LV_SCROLLBAR_MODE_OFF);
    lv_obj_remove_flag(s_scroll, LV_OBJ_FLAG_SCROLL_ELASTIC);
    lv_obj_set_style_pad_top(s_scroll, 40, 0);
    lv_obj_set_style_pad_bottom(s_scroll, 40, 0);
    lv_obj_add_flag(s_scroll, LV_OBJ_FLAG_SCROLL_CHAIN_HOR);
    lv_obj_add_event_cb(s_scroll, schedule_curve, LV_EVENT_SCROLL, NULL);
    lv_obj_add_event_cb(s_scroll, schedule_curve, LV_EVENT_SCROLL_END, NULL);
}

void muse_calendar_tick(bool visible)
{
    if (!s_tile) return;
    int64_t now = esp_timer_get_time();
    portENTER_CRITICAL(&s_lock);
    bool due = muse_calendar_refresh_due(now, s_last_refresh, s_loading, s_visible, visible, s_failed);
    portEXIT_CRITICAL(&s_lock);
    if (due) refresh();
    s_visible = visible;
    bool loading, failed;
    bool redraw = false, valid = false;
    bool can_redraw = visible && !lv_obj_is_scrolling(s_scroll);
    int scroll = can_redraw ? lv_obj_get_scroll_y(s_scroll) : 0;
    portENTER_CRITICAL(&s_lock);
    /* The session has its own timeout; never launch a duplicate while it is waiting. */
    if (s_loading && !s_failed && esp_timer_get_time() - s_started > 120000000) {
        s_failed = true;
        s_revision++;
    }
    unsigned rev = s_revision;
    loading = s_loading; failed = s_failed;
    if (can_redraw && (!s_cards_rendered || s_shown_agenda != s_agenda_revision)) {
        redraw = !s_cards_rendered || strcmp(s_items.day, s_agenda.day) ||
                 !muse_calendar_same_cards(&s_items, &s_agenda);
        if (strcmp(s_items.day, s_agenda.day)) {
            scroll = 0;
        } else if (scroll > 0) {
            int index = scroll / CARD_PITCH;
            scroll += (muse_calendar_anchor(&s_items, &s_agenda, index) - index) * CARD_PITCH;
        }
        s_items = s_agenda;
        s_shown_agenda = s_agenda_revision;
        valid = s_agenda_valid;
    }
    portEXIT_CRITICAL(&s_lock);
    if (visible && s_curve_pending) curve_cards();
    if (redraw) {
        render_cards(valid, scroll);
        s_cards_rendered = true;
    }
    if (!visible || s_shown == rev) return;
    s_shown = rev;
    char status[128];
    if (failed) strlcpy(status, "暂未同步 - 保留上次日程", sizeof(status));
    else if (loading) strlcpy(status, "正在同步日程", sizeof(status));
    else strlcpy(status, "今天的安排 - 每15分钟更新", sizeof(status));
    lv_obj_set_style_text_font(s_status, s_font(status), 0);
    lv_label_set_text(s_status, status);
}
