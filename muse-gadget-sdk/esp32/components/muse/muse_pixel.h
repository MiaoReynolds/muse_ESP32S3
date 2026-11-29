/*
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "muse_state.h"

/*
 * Procedural pixel-art renderer for the Muse character.
 *
 * Muse is drawn on a coarse MUSE_PX_W x MUSE_PX_H grid with a small palette,
 * ordered dithering and hard outlines, then blown up to the screen with
 * nearest-neighbour blocks so the pixels stay chunky.
 */

#define MUSE_PX_W 64
#define MUSE_PX_H 64
#define MUSE_MEAL_DURATION 1.55f
#define MUSE_MEAL_BITES 4

static inline float muse_meal_bite_phase(float elapsed)
{
    return elapsed > .24f ? (elapsed - .24f) / .25f : 0;
}

static inline unsigned muse_meal_bites(float elapsed)
{
    unsigned bites = (unsigned)(muse_meal_bite_phase(elapsed) + .45f);
    return bites < MUSE_MEAL_BITES ? bites : MUSE_MEAL_BITES;
}

typedef enum {
    MUSE_FOOD_NONE,
    MUSE_FOOD_BURGER,
    MUSE_FOOD_DRUMSTICK,
    MUSE_FOOD_PIZZA,
    MUSE_FOOD_COUNT,
} muse_food_t;

typedef struct {
    muse_mode_t mode;
    float t;         /* seconds since boot */
    float mode_t;    /* seconds in current mode */
    float level;     /* 0..1 live audio level */
    float happy;     /* 0..1 pet reaction */
    float working;   /* 0 or 1 in THINKING: a call's Muse is busy on work it was asked
                      * for, nothing playing. A renderer that ignores it shows THINKING. */
    muse_food_t food; /* garden-only eating animation */
    float eat_t;      /* seconds since the meal began */
} muse_pose_t;

/* Accent colour of a mode (for the surrounding UI), as 0xRRGGBB. */
uint32_t muse_pixel_accent(muse_mode_t mode);

/* Optional: the accent of the working pose (pose->working), as 0xRRGGBB, so
 * the UI around the avatar matches it. 0, or a renderer without it (the UI
 * links a weak default), keeps THINKING's accent. */
uint32_t muse_pixel_working_accent(void);

/* Render one frame into Muse's own MUSE_PX_W x MUSE_PX_H grid. */
void muse_pixel_render(const muse_pose_t *pose);
/* Optional meadow interactions: 1 pet, 2 hop, 3 sway. UI supplies a weak fallback. */
void muse_pixel_interact(unsigned action, float now);

/* Size (square, in screen pixels) muse_pixel_scale() blows the grid up to. */
void muse_pixel_set_size(int px);

/*
 * Write screen pixels [x0, x1] x [y0, y1] of the blown-up frame as RGB565,
 * stride_px apart. Cheap enough to call per display strip, so the full-size
 * image never has to exist in RAM.
 */
void muse_pixel_scale(uint16_t *dst, int stride_px, int x0, int x1, int y0, int y1);

bool muse_pixel_render_classic(const muse_pose_t *pose, uint16_t *pixels, int scale,
                               int32_t *left, int32_t *top, int32_t *right, int32_t *bottom);
void muse_pixel_garden_row(uint16_t *dst, int y);

/* Optional theme hook. The bundled renderer recolors only its backdrop. */
void muse_pixel_set_background(uint32_t rgb);
