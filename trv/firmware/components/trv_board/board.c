#include "trv_board.h"
#include "board.h"
#include "drivers.h"
#include "button_gpio.h"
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

static void touch_cb(void *handle, void *user_data)
{
    (void)handle;
    trv_board_on_touch((int32_t)(intptr_t)user_data);
}

static esp_err_t init_touch(void)
{
    const struct {
        gpio_num_t pin;
        trv_touch_event_t event;
        bool mode;
    } keys[] = {
        { PIN_TOUCH_MINUS, TRV_TOUCH_MINUS, false },
        { PIN_TOUCH_PLUS, TRV_TOUCH_PLUS, false },
        { PIN_TOUCH_MODE, TRV_TOUCH_MODE, true },
    };

    for (size_t i = 0; i < sizeof(keys) / sizeof(keys[0]); ++i) {
        button_config_t button = {0};
        button.long_press_time = keys[i].mode ? 8000 : 700;
        button.short_press_time = 120;
        button_gpio_config_t gpio = {0};
        gpio.gpio_num = keys[i].pin;
        gpio.active_level = 1;
        gpio.enable_power_save = true;
        gpio.disable_pull = true;

        button_handle_t handle = NULL;
        ESP_RETURN_ON_ERROR(iot_button_new_gpio_device(&button, &gpio, &handle), TAG, "create touch button");
        if (keys[i].mode) {
            ESP_RETURN_ON_ERROR(iot_button_register_cb(handle, BUTTON_SINGLE_CLICK, NULL, touch_cb,
                                                        (void *)(intptr_t)TRV_TOUCH_MODE), TAG,
                                "register mode touch");
            ESP_RETURN_ON_ERROR(iot_button_register_cb(handle, BUTTON_LONG_PRESS_START, NULL, touch_cb,
                                                        (void *)(intptr_t)TRV_TOUCH_FACTORY_RESET), TAG,
                                "register reset touch");
        } else {
            ESP_RETURN_ON_ERROR(iot_button_register_cb(handle, BUTTON_PRESS_DOWN, NULL, touch_cb,
                                                        (void *)(intptr_t)keys[i].event), TAG,
                                "register touch press");
            ESP_RETURN_ON_ERROR(iot_button_register_cb(handle, BUTTON_LONG_PRESS_HOLD, NULL, touch_cb,
                                                        (void *)(intptr_t)keys[i].event), TAG,
                                "register touch hold");
        }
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

    display_init();
    err = adc_init();
    if (err != ESP_OK) return err;
    err = valve_init();
    if (err != ESP_OK) return err;
    err = sht31_init();
    if (err != ESP_OK) {
        ESP_LOGW(TAG, "SHT31 unavailable (%s)", esp_err_to_name(err));
    }
    return init_touch();
}
