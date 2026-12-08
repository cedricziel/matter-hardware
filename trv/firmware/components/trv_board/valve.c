#include "drivers.h"
#include "board.h"
#include <stdbool.h>
#include <stdint.h>
#include "driver/ledc.h"
#include "driver/pulse_cnt.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_pm.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

typedef struct {
    int has_encoder;
    int encoder_invert;
    float counts_per_mm;
    float mm_per_s_noenc;
    float stroke_mm;
    float relax_mm;
    int duty_run;
    int duty_home;
    int shunt_milliohm;
    int stall_ma;
    int move_timeout_ms;
} valve_hw_config_t;

static esp_pm_lock_handle_t s_pm;
#if TRV_HAS_ENCODER
static pcnt_unit_handle_t s_pcnt;
#endif

int32_t valve_hw_init(void)
{
    ledc_timer_config_t timer = {
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .duty_resolution = LEDC_TIMER_8_BIT,
        .timer_num = LEDC_TIMER_0,
        .freq_hz = 20000,
        .clk_cfg = LEDC_AUTO_CLK,
    };
    esp_err_t err = ledc_timer_config(&timer);
    if (err != ESP_OK) return err;

    const gpio_num_t pins[2] = { PIN_MOT_IA, PIN_MOT_IB };
    for (int i = 0; i < 2; i++) {
        ledc_channel_config_t ch = {
            .gpio_num = pins[i],
            .speed_mode = LEDC_LOW_SPEED_MODE,
            .channel = (ledc_channel_t)i,
            .timer_sel = LEDC_TIMER_0,
            .duty = 0,
        };
        err = ledc_channel_config(&ch);
        if (err != ESP_OK) return err;
    }

    gpio_config_t pwr = { .pin_bit_mask = BIT64(PIN_ENC_PWR), .mode = GPIO_MODE_OUTPUT };
    gpio_config(&pwr);
    gpio_set_level(PIN_ENC_PWR, 0);

#if TRV_HAS_ENCODER
    pcnt_unit_config_t unit = { .high_limit = 30000, .low_limit = -30000, .flags.accum_count = true };
    err = pcnt_new_unit(&unit, &s_pcnt);
    if (err != ESP_OK) return err;
    pcnt_glitch_filter_config_t filter = { .max_glitch_ns = 5000 };
    pcnt_unit_set_glitch_filter(s_pcnt, &filter);
    pcnt_chan_config_t a = { .edge_gpio_num = PIN_ENC_A, .level_gpio_num = PIN_ENC_B };
    pcnt_chan_config_t b = { .edge_gpio_num = PIN_ENC_B, .level_gpio_num = PIN_ENC_A };
    pcnt_channel_handle_t cha, chb;
    err = pcnt_new_channel(s_pcnt, &a, &cha);
    if (err != ESP_OK) return err;
    err = pcnt_new_channel(s_pcnt, &b, &chb);
    if (err != ESP_OK) return err;
    pcnt_channel_set_edge_action(cha, PCNT_CHANNEL_EDGE_ACTION_DECREASE, PCNT_CHANNEL_EDGE_ACTION_INCREASE);
    pcnt_channel_set_level_action(cha, PCNT_CHANNEL_LEVEL_ACTION_KEEP, PCNT_CHANNEL_LEVEL_ACTION_INVERSE);
    pcnt_channel_set_edge_action(chb, PCNT_CHANNEL_EDGE_ACTION_INCREASE, PCNT_CHANNEL_EDGE_ACTION_DECREASE);
    pcnt_channel_set_level_action(chb, PCNT_CHANNEL_LEVEL_ACTION_KEEP, PCNT_CHANNEL_LEVEL_ACTION_INVERSE);
    pcnt_unit_add_watch_point(s_pcnt, 30000);
    pcnt_unit_add_watch_point(s_pcnt, -30000);
    err = pcnt_unit_enable(s_pcnt);
    if (err != ESP_OK) return err;
    pcnt_unit_clear_count(s_pcnt);
    pcnt_unit_start(s_pcnt);
#endif
    return esp_pm_lock_create(ESP_PM_NO_LIGHT_SLEEP, 0, "valve", &s_pm);
}

void valve_hw_get_config(valve_hw_config_t *config)
{
    config->has_encoder = TRV_HAS_ENCODER;
    config->encoder_invert = TRV_ENC_INVERT;
    config->counts_per_mm = TRV_COUNTS_PER_MM;
    config->mm_per_s_noenc = TRV_MM_PER_S_NOENC;
    config->stroke_mm = TRV_STROKE_MM;
    config->relax_mm = TRV_RELAX_MM;
    config->duty_run = TRV_DUTY_RUN;
    config->duty_home = TRV_DUTY_HOME;
    config->shunt_milliohm = TRV_SHUNT_MILLIOHM;
    config->stall_ma = TRV_STALL_MA;
    config->move_timeout_ms = TRV_MOVE_TIMEOUT_MS;
}

void valve_hw_drive(int dir, int duty)
{
#if TRV_MOTOR_INVERT
    dir = -dir;
#endif
    ledc_set_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0, dir > 0 ? duty : 0);
    ledc_set_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_1, dir < 0 ? duty : 0);
    ledc_update_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0);
    ledc_update_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_1);
}

void valve_hw_encoder_power(int enabled)
{
    gpio_set_level(PIN_ENC_PWR, enabled ? 1 : 0);
}

int32_t valve_hw_encoder_count(void)
{
#if TRV_HAS_ENCODER
    int count = 0;
    pcnt_unit_get_count(s_pcnt, &count);
    return count;
#else
    return 0;
#endif
}

int32_t valve_hw_current_ma(void)
{
    return adc_read_mv(ADC_CH_ISENSE, 4) * 1000 / TRV_SHUNT_MILLIOHM;
}

uint64_t valve_hw_now_us(void)
{
    return (uint64_t)esp_timer_get_time();
}

void valve_hw_delay_ms(uint32_t ms)
{
    vTaskDelay(pdMS_TO_TICKS(ms));
}

void valve_hw_pm_acquire(void)
{
    esp_pm_lock_acquire(s_pm);
}

void valve_hw_pm_release(void)
{
    esp_pm_lock_release(s_pm);
}
