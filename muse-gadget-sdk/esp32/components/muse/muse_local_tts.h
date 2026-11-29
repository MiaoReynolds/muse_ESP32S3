// Local, asynchronous LAN TTS adapter. Audio buffers belong to the receiver.
#pragma once
#include <stddef.h>
#include <stdint.h>
struct muse_local_tts_result_t {
    uint32_t id;
    uint8_t *audio;
    size_t size;
};
bool muse_local_tts_submit(uint32_t id, const char *text, int64_t deadline_us);
bool muse_local_tts_poll(muse_local_tts_result_t *result);
