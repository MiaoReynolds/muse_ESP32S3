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
