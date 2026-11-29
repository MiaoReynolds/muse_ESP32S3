// Local, asynchronous LAN TTS adapter; no Muse credentials leave the board.
#include "muse_local_tts.h"
#include "sdkconfig.h"
#include "esp_heap_caps.h"
#include "esp_http_client.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "cJSON.h"
#include <cstdlib>
#include <cstring>

static constexpr size_t MAX_AUDIO = 384 * 1024;
struct request_t { uint32_t id; int64_t deadline_us; char text[4096]; };
static QueueHandle_t requests, results;
static TaskHandle_t worker_task;

static int remaining_ms(int64_t deadline_us)
{
    int64_t left = deadline_us - esp_timer_get_time();
    return left > 0 ? (int)((left + 999) / 1000) : 0;
}

static bool set_remaining_timeout(esp_http_client_handle_t client, int64_t deadline_us)
{
    int timeout = remaining_ms(deadline_us);
    return timeout > 0 && esp_http_client_set_timeout_ms(client, timeout) == ESP_OK;
}

static muse_local_tts_result_t fetch(const request_t *request)
{
    muse_local_tts_result_t result = {request->id, nullptr, 0};
    if (!remaining_ms(request->deadline_us)) return result;
    cJSON *body = cJSON_CreateObject();
    if (!body) return result;
    cJSON_AddStringToObject(body, "text", request->text);
    char *json = cJSON_PrintUnformatted(body);
    cJSON_Delete(body);
    if (!json) return result;
    esp_http_client_config_t config = {};
    config.url = CONFIG_MUSE_LOCAL_TTS_URL;
    config.method = HTTP_METHOD_POST;
    config.timeout_ms = remaining_ms(request->deadline_us);
    config.buffer_size = 1024;
    config.disable_auto_redirect = true;
    esp_http_client_handle_t client = esp_http_client_init(&config);
    bool ok = client != nullptr;
    if (ok) {
        esp_http_client_set_header(client, "Content-Type", "application/json");
        esp_http_client_set_header(client, "Accept", "audio/mpeg");
        ok = set_remaining_timeout(client, request->deadline_us) &&
             esp_http_client_open(client, strlen(json)) == ESP_OK;
    }
    size_t sent = 0, length = strlen(json);
    while (ok && sent < length) {
        if (!set_remaining_timeout(client, request->deadline_us)) { ok = false; break; }
        int n = esp_http_client_write(client, json + sent, length - sent);
        if (n <= 0) ok = false;
        else sent += n;
    }
    cJSON_free(json);
    int64_t bytes = ok && set_remaining_timeout(client, request->deadline_us)
        ? esp_http_client_fetch_headers(client) : -1;
    int status = client ? esp_http_client_get_status_code(client) : 0;
    ok = ok && status == 200 && bytes > 0 && bytes <= (int64_t)MAX_AUDIO;
    if (ok) {
        result.audio = static_cast<uint8_t *>(heap_caps_malloc(bytes, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
        ok = result.audio != nullptr;
    }
    while (ok && result.size < (size_t)bytes) {
        if (!set_remaining_timeout(client, request->deadline_us)) { ok = false; break; }
        int n = esp_http_client_read(client, reinterpret_cast<char *>(result.audio + result.size), bytes - result.size);
        if (n <= 0) { ok = false; break; }
        result.size += n;
    }
    ok = ok && result.size == (size_t)bytes && remaining_ms(request->deadline_us);
    if (client) { esp_http_client_close(client); esp_http_client_cleanup(client); }
    if (!ok) { free(result.audio); result.audio = nullptr; result.size = 0; }
    ESP_LOGI("muse_local_tts", "HTTP %d, audio %u bytes", status, (unsigned)result.size);
    return result;
}

static void worker(void *)
{
    for (;;) {
        request_t *request = nullptr;
        if (xQueueReceive(requests, &request, portMAX_DELAY) != pdTRUE) continue;
        auto result = fetch(request);
        free(request);
        if (xQueueSend(results, &result, 0) != pdTRUE) {
            muse_local_tts_result_t old;
            if (xQueueReceive(results, &old, 0) == pdTRUE) free(old.audio);
            if (xQueueSend(results, &result, 0) != pdTRUE) free(result.audio);
        }
    }
}

bool muse_local_tts_submit(uint32_t id, const char *text, int64_t deadline_us)
{
    if (!text || !text[0] || strlen(text) >= sizeof(request_t::text)) return false;
    if (!requests) requests = xQueueCreate(1, sizeof(request_t *));
    if (!results) results = xQueueCreate(1, sizeof(muse_local_tts_result_t));
    if (!requests || !results) return false;
    if (!worker_task && xTaskCreate(worker, "local_tts", 6144, nullptr, 3, &worker_task) != pdPASS) return false;
    auto *request = static_cast<request_t *>(heap_caps_malloc(sizeof(request_t), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    if (!request) return false;
    request->id = id;
    request->deadline_us = deadline_us;
    strcpy(request->text, text);
    if (xQueueSend(requests, &request, 0) == pdTRUE) return true;
    free(request);
    return false;
}

bool muse_local_tts_poll(muse_local_tts_result_t *result)
{
    return results && xQueueReceive(results, result, 0) == pdTRUE;
}
