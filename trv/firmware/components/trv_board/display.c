#include "drivers.h"
#include "esp_pm.h"
#include <string.h>
#include <stddef.h>

extern int32_t oled_hw_init(void);
extern int32_t oled_hw_write(const uint8_t *data, size_t len);

static esp_pm_lock_handle_t s_pm;
static bool s_ready, s_on;
int32_t display_hw_command(const uint8_t *data, size_t len);

int32_t display_hw_init(void)
{
    esp_err_t err = esp_pm_lock_create(ESP_PM_NO_LIGHT_SLEEP, 0, "oled", &s_pm);
    if (err != ESP_OK) return err;
    err = oled_hw_init();
    if (err != ESP_OK) return err;
    s_ready = true;
    static const uint8_t init[] = { 0xae, 0xd5, 0x80, 0xa8, 0x1f, 0xd3, 0x00,
        0x40, 0x8d, 0x14, 0x20, 0x00, 0xa1, 0xc8, 0xda, 0x02, 0x81, 0x55,
        0xd9, 0xf1, 0xdb, 0x40, 0xa4, 0xa6, 0xae };
    if (display_hw_command(init, sizeof(init)) != ESP_OK) { s_ready = false; return ESP_FAIL; }
    return ESP_OK;
}

void display_hw_on(void)
{
    if (!s_ready || s_on) return;
    esp_pm_lock_acquire(s_pm);
    uint8_t value = 0xaf; (void)display_hw_command(&value, 1);
    s_on = true;
}

void display_hw_off(void)
{
    if (!s_ready || !s_on) return;
    uint8_t value = 0xae; (void)display_hw_command(&value, 1);
    s_on = false;
    esp_pm_lock_release(s_pm);
}

bool display_hw_is_on(void) { return s_on; }

int32_t display_hw_command(const uint8_t *data, size_t len)
{
    if (!s_ready || len > 128) return -1;
    uint8_t packet[129]; packet[0] = 0x00; memcpy(packet + 1, data, len);
    return oled_hw_write(packet, len + 1);
}

int32_t display_hw_data(const uint8_t *data, size_t len)
{
    if (!s_ready || len > 128) return -1;
    uint8_t packet[129]; packet[0] = 0x40; memcpy(packet + 1, data, len);
    return oled_hw_write(packet, len + 1);
}
