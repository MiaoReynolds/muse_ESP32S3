import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

class GardenRenderer(unittest.TestCase):
    def test_meadow_animation_and_all_voice_modes(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            (p / 'test.c').write_text(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "muse_pixel.h"
static uint16_t frame[466*466], previous[466*466];
static unsigned region(int x0,int y0,int x1,int y1) {
    unsigned hash=2166136261u;
    for(int y=y0;y<y1;y++) for(int x=x0;x<x1;x++) hash=(hash^frame[y*466+x])*16777619u;
    return hash;
}
int main(int argc, char **argv) {
    muse_pixel_set_size(466);
    muse_pose_t pose={.mode=MUSE_MODE_IDLE,.t=1,.mode_t=1};
    muse_pixel_render(&pose);
    muse_pixel_scale(frame,466,0,465,0,465);
    assert(frame[0]!=0 && frame[465]!=0);
    int green=0;
    for(int i=0;i<466*466;i++) if (((frame[i]>>5)&63)>((frame[i]>>11)&31)*2) green++;
    assert(green>5000);
    memcpy(previous,frame,sizeof(frame));
    memcpy(previous,frame,sizeof(frame));
    pose.t=5; muse_pixel_render(&pose); muse_pixel_scale(frame,466,0,465,0,465);
    assert(memcmp(previous,frame,sizeof(frame)));
    pose.t=0; muse_pixel_render(&pose); muse_pixel_scale(frame,466,0,465,0,465);
    unsigned water=region(370,0,450,70),wind=region(118,74,161,118);
    pose.t=.2f; muse_pixel_render(&pose); muse_pixel_scale(frame,466,0,465,0,465);
    assert(region(370,0,450,70)!=water);
    pose.t=.8f; muse_pixel_render(&pose); muse_pixel_scale(frame,466,0,465,0,465);
    assert(region(370,0,450,70)==water);
    pose.t=.5f; muse_pixel_render(&pose); muse_pixel_scale(frame,466,0,465,0,465);
    assert(region(118,74,161,118)!=wind);
    if(argc>1) {
        FILE *f=fopen(argv[1],"wb"); assert(f);
        fprintf(f,"P6\n466 466\n255\n");
        for(int i=0;i<466*466;i++) {
            unsigned char c[3]={(frame[i]>>11)*255/31,((frame[i]>>5)&63)*255/63,(frame[i]&31)*255/31};
            fwrite(c,1,3,f);
        }
        fclose(f);
    }
    for(int m=0;m<MUSE_MODE_COUNT;m++) for(int i=0;i<30;i++) {
        pose.mode=m; pose.t=10+m*2+i*.04f; pose.mode_t=i*.04f;
        pose.level=(i%10)/10.f; pose.happy=i<10?.8f:0;
        if(i%10==0) muse_pixel_interact(1+i/10,pose.t);
        muse_pixel_render(&pose); muse_pixel_scale(frame,466,0,465,0,465);
    }
    pose=(muse_pose_t){.mode=MUSE_MODE_IDLE,.t=40};
    unsigned full_food[MUSE_FOOD_COUNT] = {0};
    for (int food=MUSE_FOOD_BURGER;food<MUSE_FOOD_COUNT;food++) {
        pose.food=food;
        for (int i=0;i<40;i++) {
            pose.eat_t=i*.04f;
            muse_pixel_render(&pose);
            muse_pixel_scale(frame,466,0,465,0,465);
            unsigned pixels=region(145,145,325,315);
            if (i==0) full_food[food]=pixels;
            if (i==18 || i==38) assert(pixels!=full_food[food]);
        }
        for (int earlier=MUSE_FOOD_BURGER;earlier<food;earlier++)
            assert(full_food[food]!=full_food[earlier]);
    }
    pose.mode=MUSE_MODE_LISTENING;
    pose.eat_t=.2f;
    muse_pixel_render(&pose); muse_pixel_scale(frame,466,0,465,0,465);
    unsigned listening=region(145,145,325,315);
    pose.food=MUSE_FOOD_NONE;
    muse_pixel_render(&pose); muse_pixel_scale(frame,466,0,465,0,465);
    assert(region(145,145,325,315)==listening);

    pose=(muse_pose_t){.mode=MUSE_MODE_IDLE,.t=50};
    uint16_t classic[64*64]={0}, idle[64*64];
    int32_t left,top,right,bottom;
    assert(muse_pixel_render_classic(&pose,classic,1,&left,&top,&right,&bottom));
    memcpy(idle,classic,sizeof(idle));
    for(int action=2;action<=3;action++) {
        muse_pixel_interact(action,49.86f);
        assert(muse_pixel_render_classic(&pose,classic,1,&left,&top,&right,&bottom));
        assert(memcmp(idle,classic,sizeof(idle)));
    }
    muse_pixel_interact(0,50);
    pose.food=MUSE_FOOD_BURGER;
    assert(muse_pixel_render_classic(&pose,classic,1,&left,&top,&right,&bottom));
    assert(memcmp(idle,classic,sizeof(idle)));
}
''')
            command = [*shlex.split(os.environ.get('CC', 'cc')), '-std=gnu11', '-O1', '-g',
                       '-fsanitize=address,undefined', '-DMUSE_GARDEN_ENABLED=1',
                       '-I', str(ROOT / 'components/muse'), str(p / 'test.c'),
                       str(ROOT / 'avatar/muse_pixel.c'), '-lm', '-o', str(p / 'test')]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run([str(p / 'test'), '/tmp/muse-garden.ppm'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
