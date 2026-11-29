"""Run production gesture and volume-panel handlers against deterministic inputs."""
import os
from pathlib import Path
import shlex
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

def function(source, name):
    start = re.search(r'static (?:void|bool) ' + name + r'\([^;]*?\)\s*\{', source).start()
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]

class GardenControls(unittest.TestCase):
    def test_actual_handlers_route_gestures_and_panel_events(self):
        source = (ROOT / 'components/muse/muse_ui.c').read_text()
        code = r'''
#include <assert.h>
#include <stdio.h>
#include <stdarg.h>
#include <string.h>
#include <stdint.h>
#include "muse_volume_swipe.h"
#define CONFIG_MUSE_GARDEN 1
#include "muse_pixel.h"
#define LV_ABS abs
#define LV_MIN(a,b) ((a)<(b)?(a):(b))
#define LV_OBJ_FLAG_HIDDEN 1
#define LV_ANIM_OFF 0
typedef int lv_obj_t;
typedef int lv_indev_t;
typedef int lv_event_code_t;
typedef struct {int x,y;} lv_point_t;
typedef struct {int code;lv_obj_t *target;} lv_event_t;
enum {LV_EVENT_PRESSED=1,LV_EVENT_PRESSING,LV_EVENT_VALUE_CHANGED,LV_EVENT_LONG_PRESSED,
      LV_EVENT_RELEASED,LV_EVENT_PRESS_LOST,LV_EVENT_SHORT_CLICKED,LV_EVENT_INDEV_RESET};
static lv_obj_t objs[5], *s_volume_dismiss=&objs[0], *s_volume_hint=&objs[1],
    *s_volume_bar=&objs[2], *s_volume_percent=&objs[3];
static lv_obj_t food=25, mood=90, *s_food_bar=&food, *s_mood_bar=&mood;
static muse_food_t s_meal;
static float s_meal_start;
static unsigned s_meal_bites, crunches;
static void muse_voice_request_crunch(void){crunches++;}
static uint32_t random_value;
static uint32_t esp_random(void){return random_value++;}
static bool s_volume_panel_open,s_volume_panel_moved,s_volume_panel_muted_hold,s_volume_swiping,s_face_active=true;
static bool s_classic_active;
static int64_t s_last_avatar_frame_us, s_motion_fast_until_us;
static bool s_touch_talk_down;
static lv_indev_t touch, *s_mic_indev;
static int mic_presses,mic_releases;
static void muse_input_touch_talk(bool down){if(down)mic_presses++;else mic_releases++;}
static int s_volume_panel_value,s_garden_press_y;
static lv_point_t s_volume_panel_press,point;
static muse_volume_swipe_t s_volume_swipe;
static int saved=50,preview=50,slider=50,saves,action,happy;
static bool speaker=true,hidden=true,blocked;
static char label[32];
static int lv_event_get_code(lv_event_t *e){return e->code;}
static lv_obj_t *lv_event_get_target(lv_event_t *e){return e->target;}
static lv_obj_t *lv_event_get_current_target(lv_event_t *e){return e->target;}
static lv_indev_t *lv_indev_active(void){return &touch;}
static void lv_indev_get_point(void *indev,lv_point_t *p){(void)indev;*p=point;}
static void lv_obj_add_flag(lv_obj_t *o,int f){(void)f;if(o==s_volume_dismiss)hidden=true;}
static void lv_obj_remove_flag(lv_obj_t *o,int f){(void)f;if(o==s_volume_dismiss)hidden=false;}
static void lv_label_set_text(lv_obj_t *o,const char *s){(void)o;snprintf(label,sizeof(label),"%s",s);}
static void lv_label_set_text_fmt(lv_obj_t *o,const char *fmt,...){(void)o;va_list a;va_start(a,fmt);vsnprintf(label,sizeof(label),fmt,a);va_end(a);}
static int lv_slider_get_value(lv_obj_t *o){(void)o;return slider;}
static void lv_slider_set_value(lv_obj_t *o,int v,int anim){(void)o;(void)anim;slider=v;}
static int lv_bar_get_value(lv_obj_t *o){return *o;}
static void lv_bar_set_value(lv_obj_t *o,int v,int anim){(void)anim;*o=v;}
static int muse_settings_volume(void){return saved;}
static void muse_settings_set_volume(int v){saved=v;saves++;}
static bool muse_settings_speaker_on(void){return speaker;}
static void muse_settings_set_speaker_on(bool on){speaker=on;}
static void muse_audio_set_volume(int v){preview=v;}
muse_mode_t muse_state_mode(float *p){(void)p;return MUSE_MODE_IDLE;}
bool muse_state_asleep(void){return false;}
void muse_state_poke(void){}
void muse_state_make_happy(void){happy++;}
void muse_state_set_hint(const char *s){(void)s;}
static void show_speaker(bool on){assert(on==speaker);}
static void speaker_grow(bool grow){(void)grow;}
static void update_tileview_swipe(void){blocked=s_volume_panel_open||s_volume_swiping||s_touch_talk_down;}
static bool volume_swipe_allowed(void){return true;}
static int64_t esp_timer_get_time(void){return 1000000;}
void muse_pixel_interact(unsigned a,float now){(void)now;action=a;}
static void show_volume_hint(int v){slider=v;}
static void garden_volume_open(void);
static void garden_volume_close(void);
static int s_h=466;
''' + re.search(r'(?m)^#define GARDEN_IDLE_MIN_FRAME_US \d+$', source).group() + '\n' + '\n'.join(function(source, name) for name in (
            'avatar_page_active', 'release_touch_mic', 'on_touch_mic',
            'garden_volume_save', 'garden_volume_close', 'garden_volume_open',
            'finish_avatar_input', 'garden_frame_due',
            'garden_volume_outside', 'garden_volume_event', 'on_speaker_event',
            'on_volume_swipe', 'increase_attribute', 'update_meal', 'on_feed_clicked',
            'on_canvas_clicked')) + r'''
static void event(void (*handler)(lv_event_t *),int code,lv_obj_t *target){lv_event_t e={code,target};handler(&e);}
int main(void){
    assert(garden_frame_due(1000000,0,false));
    assert(!garden_frame_due(1040000,1000000,false));
    assert(garden_frame_due(1080000,1000000,false));
    assert(garden_frame_due(1040000,1000000,true));
    event(on_speaker_event,LV_EVENT_SHORT_CLICKED,s_volume_hint);
    assert(s_volume_panel_open&&!hidden&&blocked);
    slider=80;event(garden_volume_event,LV_EVENT_VALUE_CHANGED,s_volume_bar);
    assert(preview==80&&saved==50&&saves==0);
    event(garden_volume_event,LV_EVENT_RELEASED,s_volume_bar);
    assert(saved==80&&saves==1);
    event(garden_volume_outside,LV_EVENT_SHORT_CLICKED,s_volume_hint);
    assert(s_volume_panel_open);
    event(garden_volume_outside,LV_EVENT_SHORT_CLICKED,s_volume_dismiss);
    assert(!s_volume_panel_open&&hidden&&!blocked&&saves==1);
    garden_volume_open();point=(lv_point_t){100,100};
    event(garden_volume_event,LV_EVENT_PRESSED,s_volume_bar);
    slider=20;event(garden_volume_event,LV_EVENT_VALUE_CHANGED,s_volume_bar);
    event(garden_volume_event,LV_EVENT_LONG_PRESSED,s_volume_bar);
    assert(!speaker&&slider==80&&!strcmp(label,"MUTE"));
    event(garden_volume_event,LV_EVENT_RELEASED,s_volume_bar);
    garden_volume_close();assert(saved==80&&saves==1);
    garden_volume_open();event(garden_volume_event,LV_EVENT_PRESSED,s_volume_bar);
    slider=60;event(garden_volume_event,LV_EVENT_VALUE_CHANGED,s_volume_bar);
    point.y=130;event(garden_volume_event,LV_EVENT_PRESSING,s_volume_bar);
    event(garden_volume_event,LV_EVENT_LONG_PRESSED,s_volume_bar);
    assert(speaker);event(garden_volume_event,LV_EVENT_RELEASED,s_volume_bar);
    garden_volume_close();assert(saved==60);
    int before=saves,old_preview=preview;
    point=(lv_point_t){200,200};event(on_volume_swipe,LV_EVENT_PRESSED,s_volume_hint);
    point.y=140;event(on_volume_swipe,LV_EVENT_PRESSING,s_volume_hint);
    event(on_volume_swipe,LV_EVENT_RELEASED,s_volume_hint);assert(action==2&&!blocked);
    event(on_canvas_clicked,LV_EVENT_SHORT_CLICKED,s_volume_hint);assert(action==2&&!happy&&mood==90);
    point.y=200;event(on_volume_swipe,LV_EVENT_PRESSED,s_volume_hint);
    point.y=260;event(on_volume_swipe,LV_EVENT_PRESSING,s_volume_hint);
    event(on_volume_swipe,LV_EVENT_RELEASED,s_volume_hint);assert(action==3);
    point=(lv_point_t){200,200};event(on_volume_swipe,LV_EVENT_PRESSED,s_volume_hint);
    point.x=300;event(on_volume_swipe,LV_EVENT_PRESSING,s_volume_hint);
    event(on_volume_swipe,LV_EVENT_RELEASED,s_volume_hint);assert(action==3);
    point=(lv_point_t){200,200};event(on_volume_swipe,LV_EVENT_PRESSED,s_volume_hint);
    event(on_volume_swipe,LV_EVENT_RELEASED,s_volume_hint);
    event(on_canvas_clicked,LV_EVENT_SHORT_CLICKED,s_volume_hint);assert(action==1&&happy==1&&mood==95);
    assert(s_motion_fast_until_us>esp_timer_get_time());
    event(on_feed_clicked,LV_EVENT_SHORT_CLICKED,s_volume_hint);
    assert(food==25&&mood==95&&s_meal==MUSE_FOOD_BURGER);
    event(on_feed_clicked,LV_EVENT_SHORT_CLICKED,s_volume_hint);
    assert(random_value==1);
    for (int i=0;i<MUSE_MEAL_BITES;i++) {
        update_meal(MUSE_MODE_IDLE,s_meal_start+.36f+i*.25f);
        assert(crunches==(unsigned)i);
        update_meal(MUSE_MODE_IDLE,s_meal_start+.40f+i*.25f);
        assert(crunches==(unsigned)i+1);
        update_meal(MUSE_MODE_IDLE,s_meal_start+.44f+i*.25f);
        assert(food==25&&crunches==(unsigned)i+1);
    }
    update_meal(MUSE_MODE_IDLE,s_meal_start+2);
    assert(food==50&&s_meal==MUSE_FOOD_NONE&&crunches==4);
    update_meal(MUSE_MODE_IDLE,s_meal_start+3);
    assert(food==50);
    s_face_active=false;
    event(on_feed_clicked,LV_EVENT_SHORT_CLICKED,s_volume_hint);assert(s_meal==MUSE_FOOD_NONE);
    s_classic_active=true;
    point=(lv_point_t){200,200};event(on_volume_swipe,LV_EVENT_PRESSED,s_volume_hint);
    point.y=140;event(on_volume_swipe,LV_EVENT_PRESSING,s_volume_hint);
    event(on_volume_swipe,LV_EVENT_RELEASED,s_volume_hint);assert(action==2);
    point.y=200;event(on_volume_swipe,LV_EVENT_PRESSED,s_volume_hint);
    point.y=260;event(on_volume_swipe,LV_EVENT_PRESSING,s_volume_hint);
    event(on_volume_swipe,LV_EVENT_RELEASED,s_volume_hint);assert(action==3);
    event(on_volume_swipe,LV_EVENT_PRESSED,s_volume_hint);
    event(on_volume_swipe,LV_EVENT_RELEASED,s_volume_hint);
    event(on_canvas_clicked,LV_EVENT_SHORT_CLICKED,s_volume_hint);
    assert(action==1&&mood==100);
    event(on_feed_clicked,LV_EVENT_SHORT_CLICKED,s_volume_hint);
    assert(s_meal==MUSE_FOOD_DRUMSTICK);
    update_meal(MUSE_MODE_LISTENING,s_meal_start+.5f);
    assert(food==50&&s_meal==MUSE_FOOD_NONE&&crunches==4);
    for (int i=0;i<3;i++) {
        event(on_feed_clicked,LV_EVENT_SHORT_CLICKED,s_volume_hint);
        update_meal(MUSE_MODE_IDLE,s_meal_start+2);
        event(on_canvas_clicked,LV_EVENT_SHORT_CLICKED,s_volume_hint);
    }
    assert(food==100&&mood==100);
    assert(saved==60&&saves==before&&preview==old_preview);
    event(on_touch_mic,LV_EVENT_PRESSED,s_volume_hint);
    assert(s_touch_talk_down&&s_mic_indev==&touch&&mic_presses==1);
    event(on_touch_mic,LV_EVENT_INDEV_RESET,s_volume_hint);
    event(on_touch_mic,LV_EVENT_RELEASED,s_volume_hint);
    assert(!s_touch_talk_down&&!s_mic_indev&&mic_releases==1);
    event(on_touch_mic,LV_EVENT_PRESSED,s_volume_hint);
    event(on_touch_mic,LV_EVENT_PRESS_LOST,s_volume_hint);
    assert(!s_touch_talk_down&&mic_presses==2&&mic_releases==2);
    garden_volume_open();
    event(on_touch_mic,LV_EVENT_PRESSED,s_volume_hint);
    s_volume_swipe.claimed=s_volume_swiping=true;
    s_last_avatar_frame_us=1000000;
    finish_avatar_input();
    assert(s_last_avatar_frame_us==0);
    assert(!blocked&&!s_touch_talk_down&&!s_mic_indev&&!s_volume_panel_open);
    assert(!s_volume_swipe.claimed&&mic_releases==3);
    finish_avatar_input();
    assert(mic_releases==3);
}
'''
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            (p / 'test.c').write_text(code)
            result = subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=gnu11',
                '-Wno-unused-function', '-fsanitize=address,undefined', '-I', str(ROOT / 'components/muse'),
                str(p / 'test.c'), '-o', str(p / 'test')], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run([str(p / 'test')], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
