#include "trv_board.h"
#include "board.h"
#include "drivers.h"
#include "button_gpio.h"
#include "driver/gpio.h"
#include "esp_check.h"
#include "esp_log.h"
#include "esp_pm.h"
#include "nvs_flash.h"
#include "iot_button.h"
#include "sdkconfig.h"

#include <stddef.h>
#include <stdint.h>

#include "freertos/FreeRTOS.h"

static const char *TAG = "trv_board";
static esp_err_t init_nvs(void)
{
    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_RETURN_ON_ERROR(nvs_flash_erase(), TAG, "erase NVS");
        err = nvs_flash_init();
    }
    return err;
}

static void button_cb(void *handle, void *user_data)
{
    (void)handle;
    trv_board_on_touch((int32_t)(intptr_t)user_data);
}

static esp_err_t init_buttons(void)
{
    const struct { gpio_num_t pin; int down; int up; } buttons[] = {
        { PIN_BUTTON_MINUS, TRV_BUTTON_MINUS_DOWN, TRV_BUTTON_MINUS_UP },
        { PIN_BUTTON_PLUS, TRV_BUTTON_PLUS_DOWN, TRV_BUTTON_PLUS_UP },
    };
    for (size_t i = 0; i < sizeof(buttons) / sizeof(buttons[0]); ++i) {
        button_config_t config = { .long_press_time = 8000, .short_press_time = 30 };
        button_gpio_config_t gpio = {
            .gpio_num = buttons[i].pin, .active_level = 0,
            .enable_power_save = true, .disable_pull = false,
        };
        button_handle_t handle = NULL;
        ESP_RETURN_ON_ERROR(iot_button_new_gpio_device(&config, &gpio, &handle), TAG, "create button");
        ESP_RETURN_ON_ERROR(iot_button_register_cb(handle, BUTTON_PRESS_DOWN, NULL, button_cb,
            (void *)(intptr_t)buttons[i].down), TAG, "button down callback");
        ESP_RETURN_ON_ERROR(iot_button_register_cb(handle, BUTTON_PRESS_UP, NULL, button_cb,
            (void *)(intptr_t)buttons[i].up), TAG, "button up callback");
    }
    return ESP_OK;
}

int32_t trv_board_init(void)
{
    esp_err_t err = init_nvs();
    if (err != ESP_OK) return err;

    esp_pm_config_t pm_config = {
        .max_freq_mhz = CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ,
        .min_freq_mhz = CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ,
        .light_sleep_enable = true,
    };
    err = esp_pm_configure(&pm_config);
    if (err != ESP_OK) return err;

    err = adc_init();
    if (err != ESP_OK) return err;
    err = valve_init();
    if (err != ESP_OK) return err;
    err = sht31_init();
    if (err != ESP_OK) {
        ESP_LOGW(TAG, "SHT31 unavailable (%s)", esp_err_to_name(err));
    }
    display_init();
    return init_buttons();
}

// Recheck the physical chord at the instant a destructive reset is requested.
bool trv_buttons_both_pressed(void)
{
    return gpio_get_level(PIN_BUTTON_MINUS) == 0 && gpio_get_level(PIN_BUTTON_PLUS) == 0;
}
