// Valve actuator: N20 gear motor on an L9110S, M4 lead screw, optional hall encoder.
// Positions are in micrometres of plunger travel, 0 = fully retracted stop.
#include "drivers.h"
#include "board.h"
#include <limits.h>
#include <stdlib.h>
#include "driver/ledc.h"
#include "driver/pulse_cnt.h"
#include "esp_check.h"
#include "esp_log.h"
#include "esp_pm.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "valve";

#define MAX_TRAVEL_UM   6300             // the plunger nut leaves the screw beyond this
#define STALL_SAMPLES   5
#define BLANKING_MS     200              // ignore inrush current

static esp_pm_lock_handle_t s_pm;
#if TRV_HAS_ENCODER
static pcnt_unit_handle_t s_pcnt;
static int s_last_count;
#endif
static int32_t s_pos_um;
static int32_t s_closed_um, s_open_um;
static bool s_homed;
static int s_pct = -1;

static void drive(int dir, int duty)
{
#if TRV_MOTOR_INVERT
    dir = -dir;
#endif
    ledc_set_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0, dir > 0 ? duty : 0);
    ledc_set_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_1, dir < 0 ? duty : 0);
    ledc_update_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0);
    ledc_update_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_1);
}

esp_err_t valve_init(void)
{
    ledc_timer_config_t timer = {
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .duty_resolution = LEDC_TIMER_8_BIT,
        .timer_num = LEDC_TIMER_0,
        .freq_hz = 20000,                // above the audible range
        .clk_cfg = LEDC_AUTO_CLK,
    };
    ESP_RETURN_ON_ERROR(ledc_timer_config(&timer), TAG, "ledc timer");
    const gpio_num_t pins[2] = { PIN_MOT_IA, PIN_MOT_IB };
    for (int i = 0; i < 2; i++) {
        ledc_channel_config_t ch = {
            .gpio_num = pins[i],
            .speed_mode = LEDC_LOW_SPEED_MODE,
            .channel = (ledc_channel_t)i,
            .timer_sel = LEDC_TIMER_0,
            .duty = 0,
        };
        ESP_RETURN_ON_ERROR(ledc_channel_config(&ch), TAG, "ledc channel");
    }

    gpio_config_t pwr = { .pin_bit_mask = BIT64(PIN_ENC_PWR), .mode = GPIO_MODE_OUTPUT };
    gpio_config(&pwr);
    gpio_set_level(PIN_ENC_PWR, 0);

#if TRV_HAS_ENCODER
    pcnt_unit_config_t unit = { .high_limit = 30000, .low_limit = -30000, .flags.accum_count = true };
    ESP_RETURN_ON_ERROR(pcnt_new_unit(&unit, &s_pcnt), TAG, "pcnt unit");
    pcnt_glitch_filter_config_t filter = { .max_glitch_ns = 5000 };
    pcnt_unit_set_glitch_filter(s_pcnt, &filter);
    pcnt_chan_config_t a = { .edge_gpio_num = PIN_ENC_A, .level_gpio_num = PIN_ENC_B };
    pcnt_chan_config_t b = { .edge_gpio_num = PIN_ENC_B, .level_gpio_num = PIN_ENC_A };
    pcnt_channel_handle_t cha, chb;
    ESP_RETURN_ON_ERROR(pcnt_new_channel(s_pcnt, &a, &cha), TAG, "pcnt a");
    ESP_RETURN_ON_ERROR(pcnt_new_channel(s_pcnt, &b, &chb), TAG, "pcnt b");
    pcnt_channel_set_edge_action(cha, PCNT_CHANNEL_EDGE_ACTION_DECREASE, PCNT_CHANNEL_EDGE_ACTION_INCREASE);
    pcnt_channel_set_level_action(cha, PCNT_CHANNEL_LEVEL_ACTION_KEEP, PCNT_CHANNEL_LEVEL_ACTION_INVERSE);
    pcnt_channel_set_edge_action(chb, PCNT_CHANNEL_EDGE_ACTION_INCREASE, PCNT_CHANNEL_EDGE_ACTION_DECREASE);
    pcnt_channel_set_level_action(chb, PCNT_CHANNEL_LEVEL_ACTION_KEEP, PCNT_CHANNEL_LEVEL_ACTION_INVERSE);
    pcnt_unit_add_watch_point(s_pcnt, 30000);
    pcnt_unit_add_watch_point(s_pcnt, -30000);
    ESP_RETURN_ON_ERROR(pcnt_unit_enable(s_pcnt), TAG, "pcnt enable");
    pcnt_unit_clear_count(s_pcnt);
    pcnt_unit_start(s_pcnt);
#endif
    return esp_pm_lock_create(ESP_PM_NO_LIGHT_SLEEP, 0, "valve", &s_pm);
}

// Run until target_um, a stall, or a timeout. dir: +1 extend (close), -1 retract (open).
static valve_result_t run(int dir, int duty, int32_t target_um)
{
    valve_result_t res = VALVE_TIMEOUT;
    int over = 0, still_ms = 0;
    int32_t ref_um = s_pos_um;
    int64_t t0 = esp_timer_get_time(), t_prev = t0;

    esp_pm_lock_acquire(s_pm);
    gpio_set_level(PIN_ENC_PWR, 1);
    vTaskDelay(pdMS_TO_TICKS(5));
#if TRV_HAS_ENCODER
    pcnt_unit_get_count(s_pcnt, &s_last_count);
#endif

    while (true) {
        int64_t now = esp_timer_get_time();
        int ms = (int)((now - t0) / 1000);
        int dt_ms = (int)((now - t_prev) / 1000);
        t_prev = now;

        // soft start keeps the gearbox quiet
        int d = ms < 150 ? 90 + (duty - 90) * ms / 150 : duty;
        drive(dir, d);

#if TRV_HAS_ENCODER
        int count;
        pcnt_unit_get_count(s_pcnt, &count);
        int delta = count - s_last_count;
        s_last_count = count;
#if TRV_ENC_INVERT
        delta = -delta;
#endif
        s_pos_um += (int32_t)(delta * 1000.0f / TRV_COUNTS_PER_MM);
#else
        s_pos_um += (int32_t)(dir * dt_ms * TRV_MM_PER_S_NOENC * d / TRV_DUTY_RUN);
#endif

        if ((dir > 0 && s_pos_um >= target_um) || (dir < 0 && s_pos_um <= target_um)) {
            res = VALVE_OK;
            break;
        }
        if (ms > BLANKING_MS) {
            int ma = adc_read_mv(ADC_CH_ISENSE, 4) * 1000 / TRV_SHUNT_MILLIOHM;
            over = ma > TRV_STALL_MA ? over + 1 : 0;
#if TRV_HAS_ENCODER
            still_ms += dt_ms;
            if (abs(s_pos_um - ref_um) > 15) {
                ref_um = s_pos_um;
                still_ms = 0;
            }
#endif
            if (over >= STALL_SAMPLES || still_ms > 150) {
                res = VALVE_STALL;
                break;
            }
        }
        if (ms > TRV_MOVE_TIMEOUT_MS) {
            break;
        }
        vTaskDelay(pdMS_TO_TICKS(10));
    }

    drive(0, 0);
    vTaskDelay(pdMS_TO_TICKS(60));       // let it coast, then take the last counts
#if TRV_HAS_ENCODER
    int count;
    pcnt_unit_get_count(s_pcnt, &count);
    int delta = count - s_last_count;
#if TRV_ENC_INVERT
    delta = -delta;
#endif
    s_pos_um += (int32_t)(delta * 1000.0f / TRV_COUNTS_PER_MM);
#endif
    gpio_set_level(PIN_ENC_PWR, 0);
    esp_pm_lock_release(s_pm);
    return res;
}

valve_result_t valve_retract(void)
{
    s_homed = false;
    s_pct = -1;
    valve_result_t r = run(-1, TRV_DUTY_HOME, INT32_MIN / 2);
    if (r != VALVE_STALL) {
        ESP_LOGE(TAG, "retract: no end stop found (%d)", r);
        return r;
    }
    s_pos_um = 0;
    run(+1, TRV_DUTY_HOME, (int32_t)(TRV_RELAX_MM * 1000));   // take the load off the thrust nut
    return VALVE_OK;
}

valve_result_t valve_adapt(void)
{
    valve_result_t r = valve_retract();
    if (r != VALVE_OK) {
        return r;
    }
    r = run(+1, TRV_DUTY_HOME, MAX_TRAVEL_UM);
    if (r != VALVE_STALL) {
        // ran to the soft limit without meeting the valve pin: not mounted
        ESP_LOGE(TAG, "adapt: valve pin not found (%d), retracting", r);
        valve_retract();
        return VALVE_NOT_HOMED;
    }
    s_closed_um = s_pos_um - (int32_t)(TRV_RELAX_MM * 1000);
    s_open_um = s_closed_um - (int32_t)(TRV_STROKE_MM * 1000);
    if (s_open_um < 200) {
        s_open_um = 200;
    }
    s_homed = true;
    ESP_LOGI(TAG, "adapt: closed at %ld um, open at %ld um", (long)s_closed_um, (long)s_open_um);
    return valve_set_open(100);
}

valve_result_t valve_set_open(int pct)
{
    if (!s_homed) {
        return VALVE_NOT_HOMED;
    }
    pct = pct < 0 ? 0 : pct > 100 ? 100 : pct;
    int32_t target = s_closed_um - (s_closed_um - s_open_um) * pct / 100;
    if (abs(target - s_pos_um) < 30) {
        s_pct = pct;
        return VALVE_OK;
    }
    int dir = target > s_pos_um ? +1 : -1;
    valve_result_t r = run(dir, TRV_DUTY_RUN, target);
    if (r == VALVE_STALL && dir > 0) {
        // seat reached a little early (temperature, wear): take it as the new closed point
        s_closed_um = s_pos_um - (int32_t)(TRV_RELAX_MM * 1000);
        s_open_um = s_closed_um - (int32_t)(TRV_STROKE_MM * 1000);
        if (s_open_um < 200) {
            s_open_um = 200;
        }
        run(-1, TRV_DUTY_RUN, s_closed_um);
        r = VALVE_OK;
    }
    if (r == VALVE_OK) {
        s_pct = pct;
    } else {
        ESP_LOGW(TAG, "move to %d%% failed (%d) at %ld um", pct, r, (long)s_pos_um);
        s_homed = (r != VALVE_TIMEOUT) && s_homed;
    }
    return r;
}

bool valve_is_homed(void)
{
    return s_homed;
}

int valve_get_open(void)
{
    return s_pct;
}
