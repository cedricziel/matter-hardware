#include "board.h"
#include "driver/gpio.h"
#include "esp_err.h"
#include "esp_pm.h"
#include "esp_rom_sys.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static esp_pm_lock_handle_t s_pm;

int32_t display_hw_init(void)
{
    gpio_config_t io = {
        .pin_bit_mask = BIT64(PIN_DISP_CLK) | BIT64(PIN_DISP_DIN) | BIT64(PIN_DISP_CS) | BIT64(PIN_DISP_EN),
        .mode = GPIO_MODE_OUTPUT,
    };
    esp_err_t err = gpio_config(&io);
    if (err != ESP_OK) return err;
    gpio_set_level(PIN_DISP_EN, 0);
    gpio_set_level(PIN_DISP_CLK, 0);
    gpio_set_level(PIN_DISP_DIN, 0);
    gpio_set_level(PIN_DISP_CS, 0);
    return esp_pm_lock_create(ESP_PM_NO_LIGHT_SLEEP, 0, "disp", &s_pm);
}

void display_hw_get_config(int32_t *rotation, int32_t *intensity)
{
    *rotation = TRV_DISP_ROTATION;
    *intensity = TRV_DISP_INTENSITY;
}

void display_hw_pm_acquire(void)
{
    esp_pm_lock_acquire(s_pm);
}

void display_hw_pm_release(void)
{
    esp_pm_lock_release(s_pm);
}

void display_hw_enable_rail(void)
{
    gpio_set_level(PIN_DISP_CS, 1);
    gpio_set_level(PIN_DISP_EN, 1);
}

void display_hw_disable_rail(void)
{
    gpio_set_level(PIN_DISP_EN, 0);
    gpio_set_level(PIN_DISP_CS, 0);
    gpio_set_level(PIN_DISP_DIN, 0);
    gpio_set_level(PIN_DISP_CLK, 0);
}

void display_hw_delay_ms(uint32_t ms)
{
    vTaskDelay(pdMS_TO_TICKS(ms));
}

void display_hw_send(uint8_t reg, uint8_t val)
{
    uint16_t word = ((uint16_t)reg << 8) | val;
    gpio_set_level(PIN_DISP_CS, 0);
    for (int bit = 15; bit >= 0; bit--) {
        gpio_set_level(PIN_DISP_DIN, (word >> bit) & 1);
        esp_rom_delay_us(2);
        gpio_set_level(PIN_DISP_CLK, 1);
        esp_rom_delay_us(2);
        gpio_set_level(PIN_DISP_CLK, 0);
    }
    gpio_set_level(PIN_DISP_CS, 1);
    esp_rom_delay_us(2);
}
