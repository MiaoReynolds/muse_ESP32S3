"""Exercise the actual calendar parser with bounded UTF-8 card labels."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest
from host_cjson import cjson_source

ROOT = Path(__file__).resolve().parents[1]
JSON = ROOT / 'managed_components/espressif__cjson/cJSON'

class CalendarItems(unittest.TestCase):
    def test_failed_queries_and_repeated_cards_do_not_write_the_cache(self):
        source = (ROOT / 'components/muse/muse_calendar.c').read_text()
        start = source.index('static bool plausible_today(')
        production = source[start:source.index('\nstatic void refresh', start)]
        code = r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "muse_calendar_items.h"
#define CAL_CAP 4096
#define ESP_OK 0
#define ESP_LOGW(...) ((void)0)
#define NVS_READWRITE 1
#define portENTER_CRITICAL(lock) ((void)(lock))
#define portEXIT_CRITICAL(lock) ((void)(lock))
typedef int nvs_handle_t;
typedef int esp_err_t;
static int s_lock, writes, commits;
static bool s_cache_dirty, s_agenda_valid, s_failed, s_loading, fail_write;
static unsigned s_agenda_revision, s_revision;
static muse_calendar_items_t s_agenda;
static time_t fake_time(time_t *out){ (void)out; return 0; }
#define time fake_time
static int nvs_open(const char *name,int mode,nvs_handle_t *handle){
    assert(!strcmp(name,"muse_calendar") && mode==NVS_READWRITE);
    *handle=1;
    return ESP_OK;
}
static int nvs_set_str(nvs_handle_t h,const char *key,const char *text){
    assert(h==1 && !strcmp(key,"today_agenda") && text[0]);
    writes++;
    return fail_write ? -1 : ESP_OK;
}
static int nvs_set_i64(nvs_handle_t h,const char *key,int64_t time){
    (void)h; (void)key; (void)time; return ESP_OK;
}
static int nvs_commit(nvs_handle_t h){ (void)h; commits++; return ESP_OK; }
static void nvs_close(nvs_handle_t h){ (void)h; }
''' + production + r'''
int main(void){
    const char *meeting="{\"status\":\"ok\",\"day\":\"2026-11-26\",\"events\":[{\"date\":\"2026-11-26\",\"title\":\"Meeting\",\"when\":\"15:00\"}]}";
    const char *empty="{\"status\":\"ok\",\"day\":\"2026-11-26\",\"events\":[]}";
    muse_calendar_result(meeting);
    assert(s_agenda_valid && !s_failed && s_agenda.count==1 && writes==1 && commits==1);
    unsigned rev=s_agenda_revision;
    muse_calendar_result("{\"status\":\"error\"}");
    muse_calendar_result("{\"status\":\"ok\",\"day\":\"2026-11-25\",\"events\":[]}");
    assert(s_failed && s_agenda.count==1 && s_agenda_revision==rev && writes==1);
    muse_calendar_result(" { \"events\" : [{\"when\":\"15:00\",\"title\":\"Meeting\",\"date\":\"2026-11-26\"}],\"status\":\"ok\",\"day\":\"2026-11-26\"}");
    assert(!s_failed && s_agenda_revision==rev && writes==1);
    fail_write=true;
    muse_calendar_result(empty);
    assert(!s_failed && s_agenda.count==0 && s_cache_dirty && writes==2 && commits==1);
    fail_write=false;
    muse_calendar_result(empty);
    assert(!s_cache_dirty && s_agenda_revision==rev+1 && writes==3 && commits==2);
}
'''
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / 'test.c').write_text(code)
            subprocess.run([
                *shlex.split(os.environ.get('CC', 'cc')), '-std=gnu11',
                '-I', str(JSON), '-I', str(ROOT / 'components/muse'), str(path / 'test.c'),
                str(ROOT / 'components/muse/muse_calendar_items.c'), *cjson_source(JSON),
                '-o', str(path / 'test'),
            ], check=True)
            subprocess.run([str(path / 'test')], check=True)

    def test_cards_empty_invalid_and_utf8_bounds(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            (p / 'test.c').write_text(r'''
#include <assert.h>
#include <string.h>
#include "cJSON.h"
#include "muse_calendar_items.h"
#include "muse_calendar_refresh.h"
int main(void) {
    assert(muse_calendar_refresh_due(1,0,false,false,true,false));
    assert(!muse_calendar_refresh_due(999999999,1,false,true,false,false));
    assert(!muse_calendar_refresh_due(999999999,1,true,true,true,false));
    assert(!muse_calendar_refresh_due(20000000,1,false,false,true,false));
    assert(!muse_calendar_refresh_due(30000001,1,false,false,true,false));
    assert(!muse_calendar_refresh_due(299999999,1,false,true,true,false));
    assert(!muse_calendar_refresh_due(300000001,1,false,true,true,false));
    assert(!muse_calendar_refresh_due(60000001,1,false,true,true,true));
    assert(!muse_calendar_refresh_due(900000000,1,false,false,true,false));
    assert(muse_calendar_refresh_due(900000001,1,false,true,true,false));
    assert(muse_calendar_refresh_due(900000001,1,false,false,true,true));
    muse_calendar_items_t out;
    assert(muse_calendar_parse("{\"day\":\"2026-11-26\",\"timezone\":\"Asia/Singapore\",\"events\":[{\"date\":\"2026-11-26\",\"title\":\"Dentist\\ncheckup\",\"when\":\"15:00\"},{\"date\":\"2026-11-27\",\"title\":\"Tomorrow must be hidden\",\"when\":\"16:00\"}]}", &out));
    assert(out.count == 1 && !strcmp(out.items[0].title,"Dentist checkup"));
    assert(!strcmp(out.items[0].when,"15:00"));
    assert(muse_calendar_parse("{\"day\":\"2026-11-26\",\"events\":[],\"message\":\"No events\"}",&out));
    assert(out.count == 0 && !strcmp(out.message,"No events"));
    assert(!muse_calendar_parse("Old prose cache",&out) && !out.count);
    assert(!muse_calendar_parse("{\"day\":\"2026-11-26\",\"events\":[{\"date\":\"2026-11-26\",\"title\":\"Missing time\"}]}",&out));
    assert(!muse_calendar_parse_update("{\"day\":\"2026-11-26\",\"events\":[]}",&out));
    assert(!muse_calendar_parse("{\"day\":\"2026-11-26\",\"events\":[],\"message\":\"Unable to access calendar\"}",&out));
    assert(!muse_calendar_parse_update("{\"status\":\"error\",\"day\":\"2026-11-26\",\"events\":[]}",&out));
    assert(!muse_calendar_parse_update("{\"status\":\"ok\",\"day\":\"2026-02-29\",\"events\":[]}",&out));
    assert(muse_calendar_parse_update("{\"status\":\"ok\",\"day\":\"2028-02-29\",\"events\":[]}",&out));
    assert(!muse_calendar_parse_update("{\"status\":\"ok\",\"day\":\"2026-11-26\",\"events\":[{}]}",&out));
    muse_calendar_items_t old, added;
    assert(muse_calendar_parse_update(" ```json\n{\"status\":\"ok\",\"day\":\"2026-11-26\",\"events\":[{\"date\":\"2026-11-26\",\"title\":\"Meeting\",\"when\":\"15:00\"}]}\n```", &old));
    assert(muse_calendar_parse_update("{\"events\":[{\"title\":\"Meeting\",\"when\":\"15:00\",\"date\":\"2026-11-26\"}],\"message\":\"unused\",\"day\":\"2026-11-26\",\"status\":\"ok\"}", &added));
    assert(muse_calendar_same_cards(&old,&added));
    assert(muse_calendar_parse_update("{\"status\":\"ok\",\"day\":\"2026-11-26\",\"events\":[{\"date\":\"2026-11-26\",\"title\":\"Breakfast\",\"when\":\"08:00\"},{\"date\":\"2026-11-26\",\"title\":\"Meeting\",\"when\":\"15:00\"}]}", &added));
    assert(!muse_calendar_same_cards(&old,&added));
    assert(muse_calendar_anchor(&old,&added,0)==1);
    cJSON *root=cJSON_CreateObject(), *events=cJSON_AddArrayToObject(root,"events");
    cJSON_AddStringToObject(root,"day","2026-11-26");
    char title[1000];
    for(int i=0;i<300;i++) memcpy(title+i*3,"\xe4\xb8\xad",3);
    title[900]=0;
    for(int i=0;i<12;i++) {
        cJSON *item=cJSON_CreateObject();
        cJSON_AddStringToObject(item,"date","2026-11-26");
        cJSON_AddStringToObject(item,"title",title);
        cJSON_AddStringToObject(item,"when","All day");
        cJSON_AddItemToArray(events,item);
    }
    char *text=cJSON_PrintUnformatted(root);
    assert(muse_calendar_parse(text,&out) && out.count == 6);
    for(int i=0;i<6;i++) assert(strlen(out.items[i].title) == 189);
    cJSON_free(text); cJSON_Delete(root);
}
''')
            command = [*shlex.split(os.environ.get('CC', 'cc')), '-std=gnu11', '-Wall', '-Wextra', '-Werror',
                       '-I', str(JSON), '-I', str(ROOT / 'components/muse'), str(p / 'test.c'),
                       str(ROOT / 'components/muse/muse_calendar_items.c'), *cjson_source(JSON), '-o', str(p / 'test')]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run([str(p / 'test')], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
