// TRV firmware: Matter thermostat (heating only) over Thread, sleepy end device.
// Written against esp-matter release/v1.5 and ESP-IDF v5.5.x.
//
// Threads:
//   Matter task   - owns the data model; attribute writes from controllers land in
//                   app_attribute_update_cb(), which only posts to the queue below.
//   control task  - sensor sampling, PI regulator, valve moves, display, local UI.
//                   Writes attributes back while holding the CHIP stack lock.
//   button task   - espressif/button; touch callbacks only post to the queue.

#include <cmath>
#include <cstdlib>
#include <cstring>

#include <esp_err.h>
#include <esp_log.h>
#include <esp_pm.h>
#include <esp_timer.h>
#include <nvs_flash.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <freertos/task.h>

#include <esp_matter.h>
#include <esp_matter_ota.h>
#include <common_macros.h>
#include <app/server/Server.h>
#include <platform/ESP32/OpenthreadLauncher.h>
#include <esp_openthread_types.h>

#include <iot_button.h>
#include <button_gpio.h>

#include "board.h"
#include "drivers.h"

static const char *TAG = "trv";

using namespace esp_matter;
using namespace esp_matter::attribute;
using namespace esp_matter::endpoint;
using namespace chip::app::Clusters;

#define ESP_OPENTHREAD_DEFAULT_RADIO_CONFIG() { .radio_mode = RADIO_MODE_NATIVE, }
#define ESP_OPENTHREAD_DEFAULT_HOST_CONFIG()  { .host_connection_mode = HOST_CONNECTION_MODE_NONE, }
#define ESP_OPENTHREAD_DEFAULT_PORT_CONFIG()  { .storage_partition_name = "nvs", .netif_queue_size = 10, .task_queue_size = 10, }

// Thermostat cluster enums (Matter spec)
constexpr uint8_t kSystemModeOff = 0;
constexpr uint8_t kSystemModeHeat = 4;
constexpr uint8_t kControlSequenceHeatingOnly = 2;

enum event_type_t : uint8_t {
    EV_TOUCH_MINUS, EV_TOUCH_PLUS, EV_TOUCH_MODE, EV_FACTORY_RESET,
    EV_SET_SETPOINT, EV_SET_MODE, EV_IDENTIFY,
};
struct event_t {
    event_type_t type;
    int32_t value;
};

static QueueHandle_t s_queue;
static uint16_t s_thermostat_ep, s_power_ep;

// state owned by the control task
static int16_t s_setpoint = TRV_SETPOINT_DEFAULT;   // 0.01 degC
static uint8_t s_mode = kSystemModeHeat;
static float s_temp_c = NAN;
static float s_integral;
static int s_bat_mv;
static bool s_bat_critical;
static bool s_valve_error;

static void post(event_type_t type, int32_t value = 0)
{
    event_t ev = { type, value };
    xQueueSend(s_queue, &ev, 0);
}

// ----------------------------------------------------------------------------
// Matter side
// ----------------------------------------------------------------------------
static void set_attr(uint16_t ep, uint32_t cluster, uint32_t attr, esp_matter_attr_val_t val)
{
    if (lock::chip_stack_lock(portMAX_DELAY) == lock::SUCCESS) {
        attribute::update(ep, cluster, attr, &val);
        lock::chip_stack_unlock();
    }
}

static bool get_attr(uint16_t ep, uint32_t cluster, uint32_t attr, esp_matter_attr_val_t *val)
{
    bool ok = false;
    if (lock::chip_stack_lock(portMAX_DELAY) == lock::SUCCESS) {
        ok = attribute::get_val(ep, cluster, attr, val) == ESP_OK;
        lock::chip_stack_unlock();
    }
    return ok;
}

static esp_err_t app_attribute_update_cb(attribute::callback_type_t type, uint16_t endpoint_id, uint32_t cluster_id,
                                         uint32_t attribute_id, esp_matter_attr_val_t *val, void *priv_data)
{
    if (type != PRE_UPDATE || endpoint_id != s_thermostat_ep || cluster_id != Thermostat::Id) {
        return ESP_OK;
    }
    if (attribute_id == Thermostat::Attributes::OccupiedHeatingSetpoint::Id) {
        post(EV_SET_SETPOINT, val->val.i16);
    } else if (attribute_id == Thermostat::Attributes::SystemMode::Id) {
        // heating-only device: accept Off and Heat
        if (val->val.u8 != kSystemModeOff && val->val.u8 != kSystemModeHeat) {
            return ESP_ERR_INVALID_ARG;
        }
        post(EV_SET_MODE, val->val.u8);
    }
    return ESP_OK;
}

static esp_err_t app_identification_cb(identification::callback_type_t type, uint16_t endpoint_id, uint8_t effect_id,
                                       uint8_t effect_variant, void *priv_data)
{
    if (type == identification::START) {
        post(EV_IDENTIFY);
    }
    return ESP_OK;
}

static void app_event_cb(const ChipDeviceEvent *event, intptr_t arg)
{
    switch (event->Type) {
    case chip::DeviceLayer::DeviceEventType::kCommissioningComplete:
        ESP_LOGI(TAG, "Commissioning complete");
        break;
    case chip::DeviceLayer::DeviceEventType::kFailSafeTimerExpired:
        ESP_LOGW(TAG, "Commissioning failed, fail safe timer expired");
        break;
    default:
        break;
    }
}

static void create_data_model()
{
    node::config_t node_config;
    node_t *node = node::create(&node_config, app_attribute_update_cb, app_identification_cb);
    ABORT_APP_ON_FAILURE(node != nullptr, ESP_LOGE(TAG, "Failed to create Matter node"));

    // ---- thermostat, heating only ----
    endpoint::thermostat::config_t th;
    th.thermostat.feature_flags = cluster::thermostat::feature::heating::get_id();
    th.thermostat.features.heating.occupied_heating_setpoint = TRV_SETPOINT_DEFAULT;
    th.thermostat.control_sequence_of_operation = kControlSequenceHeatingOnly;
    th.thermostat.system_mode = kSystemModeHeat;
    endpoint_t *th_ep = endpoint::thermostat::create(node, &th, ENDPOINT_FLAG_NONE, NULL);
    ABORT_APP_ON_FAILURE(th_ep != nullptr, ESP_LOGE(TAG, "Failed to create thermostat endpoint"));
    s_thermostat_ep = endpoint::get_id(th_ep);

    cluster_t *thc = cluster::get(th_ep, Thermostat::Id);
    cluster::thermostat::attribute::create_abs_min_heat_setpoint_limit(thc, TRV_SETPOINT_MIN);
    cluster::thermostat::attribute::create_abs_max_heat_setpoint_limit(thc, TRV_SETPOINT_MAX);
    cluster::thermostat::attribute::create_min_heat_setpoint_limit(thc, TRV_SETPOINT_MIN);
    cluster::thermostat::attribute::create_max_heat_setpoint_limit(thc, TRV_SETPOINT_MAX);
    cluster::thermostat::attribute::create_pi_heating_demand(thc, 0);
    cluster::thermostat::attribute::create_local_temperature_calibration(thc, 0);
    cluster::thermostat::attribute::create_thermostat_running_state(thc, 0);

    // ---- power source: 3 replaceable AA cells ----
    endpoint::power_source::config_t ps;
    ps.power_source.status = 1;                                   // Active
    ps.power_source.order = 0;
    strlcpy(ps.power_source.description, "Battery", sizeof(ps.power_source.description));
    ps.power_source.feature_flags = cluster::power_source::feature::battery::get_id() |
                                    cluster::power_source::feature::replaceable::get_id();
    ps.power_source.features.battery.bat_charge_level = 0;        // OK
    ps.power_source.features.battery.bat_replaceability = 2;      // UserReplaceable
    strlcpy(ps.power_source.features.replaceable.bat_replacement_description, "3x AA alkaline",
            sizeof(ps.power_source.features.replaceable.bat_replacement_description));
    ps.power_source.features.replaceable.bat_quantity = 3;
    endpoint_t *ps_ep = endpoint::power_source::create(node, &ps, ENDPOINT_FLAG_NONE, NULL);
    ABORT_APP_ON_FAILURE(ps_ep != nullptr, ESP_LOGE(TAG, "Failed to create power source endpoint"));
    s_power_ep = endpoint::get_id(ps_ep);

    cluster_t *psc = cluster::get(ps_ep, PowerSource::Id);
    cluster::power_source::attribute::create_bat_voltage(psc, nullable<uint32_t>(), nullable<uint32_t>(0),
                                                         nullable<uint32_t>(10000));
    cluster::power_source::attribute::create_bat_percent_remaining(psc, nullable<uint8_t>(), nullable<uint8_t>(0),
                                                                   nullable<uint8_t>(200));
}

// ----------------------------------------------------------------------------
// Local UI
// ----------------------------------------------------------------------------
static int64_t s_display_until_us;

static void show_setpoint()
{
    display_on();
    int bar = valve_get_open() < 0 ? 0 : (valve_get_open() * 8 + 50) / 100;
    if (!valve_is_homed()) {
        display_text(s_valve_error ? "E2" : "In", 0);   // adaptation failed / waiting to be installed
    } else if (s_mode == kSystemModeOff) {
        display_text("--", bar);
    } else {
        display_number(s_setpoint / 100, (s_setpoint % 100) >= 50, bar);
    }
    s_display_until_us = esp_timer_get_time() + TRV_DISP_TIMEOUT_MS * 1000LL;
}

static void show_text(const char *txt, int ms)
{
    display_on();
    display_text(txt, 0);
    s_display_until_us = esp_timer_get_time() + ms * 1000LL;
}

static void touch_cb(void *handle, void *usr)
{
    post((event_type_t)(intptr_t)usr);
}

static void touch_init()
{
    struct { gpio_num_t pin; event_type_t ev; bool mode; } keys[] = {
        { PIN_TOUCH_MINUS, EV_TOUCH_MINUS, false },
        { PIN_TOUCH_PLUS, EV_TOUCH_PLUS, false },
        { PIN_TOUCH_MODE, EV_TOUCH_MODE, true },
    };
    for (auto &k : keys) {
        button_config_t cfg = {};
        cfg.long_press_time = k.mode ? 8000 : 700;
        cfg.short_press_time = 120;
        button_gpio_config_t gpio = {};
        gpio.gpio_num = k.pin;
        gpio.active_level = 1;                  // TTP223 output is active high, push-pull
        gpio.enable_power_save = true;          // wakes the chip from light sleep
        gpio.disable_pull = true;
        button_handle_t btn = NULL;
        ESP_ERROR_CHECK(iot_button_new_gpio_device(&cfg, &gpio, &btn));
        if (k.mode) {
            iot_button_register_cb(btn, BUTTON_SINGLE_CLICK, NULL, touch_cb, (void *)(intptr_t)EV_TOUCH_MODE);
            iot_button_register_cb(btn, BUTTON_LONG_PRESS_START, NULL, touch_cb, (void *)(intptr_t)EV_FACTORY_RESET);
        } else {
            iot_button_register_cb(btn, BUTTON_PRESS_DOWN, NULL, touch_cb, (void *)(intptr_t)k.ev);
            iot_button_register_cb(btn, BUTTON_LONG_PRESS_HOLD, NULL, touch_cb, (void *)(intptr_t)k.ev);
        }
    }
}

// ----------------------------------------------------------------------------
// Regulation
// ----------------------------------------------------------------------------
static void publish_battery()
{
    s_bat_mv = battery_read_mv();
    int pct = battery_percent(s_bat_mv);
    uint8_t level = s_bat_mv < TRV_BAT_CRIT_MV ? 2 : s_bat_mv < TRV_BAT_WARN_MV ? 1 : 0;
    s_bat_critical = level == 2;
    set_attr(s_power_ep, PowerSource::Id, PowerSource::Attributes::BatVoltage::Id,
             esp_matter_nullable_uint32(nullable<uint32_t>((uint32_t)s_bat_mv)));
    set_attr(s_power_ep, PowerSource::Id, PowerSource::Attributes::BatPercentRemaining::Id,
             esp_matter_nullable_uint8(nullable<uint8_t>((uint8_t)(pct * 2))));       // half-percent units
    set_attr(s_power_ep, PowerSource::Id, PowerSource::Attributes::BatChargeLevel::Id, esp_matter_enum8(level));
    set_attr(s_power_ep, PowerSource::Id, PowerSource::Attributes::BatReplacementNeeded::Id,
             esp_matter_bool(level == 2));
}

static void sample_temperature()
{
    float t;
    if (sht31_read(&t, NULL) != ESP_OK) {
        ESP_LOGW(TAG, "SHT31 read failed");
        s_temp_c = NAN;
        set_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::LocalTemperature::Id,
                 esp_matter_nullable_int16(nullable<int16_t>()));
        return;
    }
    // LocalTemperatureCalibration is in 0.1 K steps: use it to offset the heat of the radiator
    esp_matter_attr_val_t cal = esp_matter_int8(0);
    if (get_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::LocalTemperatureCalibration::Id, &cal)) {
        t += cal.val.i8 / 10.0f;
    }
    s_temp_c = t;
    set_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::LocalTemperature::Id,
             esp_matter_nullable_int16(nullable<int16_t>((int16_t)lroundf(t * 100))));
}

// PI regulator -> valve opening in percent. Called once per sample period.
static void regulate(bool force)
{
    int target;
    if (s_bat_critical) {
        target = TRV_LOWBAT_VALVE_PCT;           // park and stop spending energy on the motor
    } else if (std::isnan(s_temp_c)) {
        target = valve_get_open() < 0 ? 50 : valve_get_open();    // no sensor: hold
    } else if (s_mode == kSystemModeOff) {
        s_integral = 0;
        target = s_temp_c < TRV_FROST_C ? 50 : 0;                 // frost protection
    } else {
        float err = s_setpoint / 100.0f - s_temp_c;
        float p = TRV_KP * err;
        // integrate only while the output is not saturated (anti-windup)
        if ((p + s_integral < 100 || err < 0) && (p + s_integral > 0 || err > 0)) {
            s_integral += TRV_KI * err * TRV_SAMPLE_PERIOD_S;
        }
        s_integral = s_integral < 0 ? 0 : s_integral > 60 ? 60 : s_integral;
        float out = p + s_integral;
        target = out < 0 ? 0 : out > 100 ? 100 : (int)lroundf(out);
    }

    int cur = valve_get_open();
    bool worth_it = cur < 0 || abs(target - cur) >= TRV_MIN_MOVE_PCT ||
                    (target != cur && (target == 0 || target == 100));
    if (valve_is_homed() && (force || worth_it) && target != cur) {
        valve_result_t r = valve_set_open(target);
        if (r != VALVE_OK) {
            ESP_LOGW(TAG, "valve move failed (%d)", r);
        }
    }
    int open = valve_get_open() < 0 ? 0 : valve_get_open();
    set_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::PIHeatingDemand::Id,
             esp_matter_uint8((uint8_t)open));
    set_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::ThermostatRunningState::Id,
             esp_matter_bitmap16(open > 0 ? 0x0001 : 0x0000));                        // bit 0 = Heat
    ESP_LOGI(TAG, "T=%.2f C set=%.2f C mode=%u valve=%d%% bat=%d mV", s_temp_c, s_setpoint / 100.0f, s_mode, open,
             s_bat_mv);
}

static void adapt_valve()
{
    show_text("Ad", 60000);
    valve_result_t r = valve_adapt();
    s_valve_error = r != VALVE_OK;
    if (s_valve_error) {
        ESP_LOGE(TAG, "valve adaptation failed (%d): is the TRV mounted on the valve?", r);
    }
    show_setpoint();
}

static void apply_setpoint(int32_t sp, bool report)
{
    sp = sp < TRV_SETPOINT_MIN ? TRV_SETPOINT_MIN : sp > TRV_SETPOINT_MAX ? TRV_SETPOINT_MAX : sp;
    if (sp == s_setpoint) {
        return;
    }
    s_setpoint = (int16_t)sp;
    if (report) {
        set_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::OccupiedHeatingSetpoint::Id,
                 esp_matter_int16(s_setpoint));
    }
}

static void control_task(void *arg)
{
    // restore what the data model persisted
    esp_matter_attr_val_t v = esp_matter_int16(TRV_SETPOINT_DEFAULT);
    if (get_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::OccupiedHeatingSetpoint::Id, &v)) {
        s_setpoint = v.val.i16;
    }
    v = esp_matter_enum8(kSystemModeHeat);
    if (get_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::SystemMode::Id, &v)) {
        s_mode = v.val.u8;
    }

    publish_battery();
    sample_temperature();
    if (chip::Server::GetInstance().GetFabricTable().FabricCount() == 0) {
        show_text("PA", 4000);                   // not commissioned yet: pairing mode
        vTaskDelay(pdMS_TO_TICKS(4000));
    }
    // The first MODE tap after power-up starts the adaptation run, so the unit can be
    // screwed onto the valve with the plunger still retracted.
    valve_retract();
    show_text("In", 30000);                      // "install": mount, then tap MODE

    int64_t next_sample = esp_timer_get_time() + TRV_SAMPLE_PERIOD_S * 1000000LL;
    int64_t next_exercise = esp_timer_get_time() + TRV_EXERCISE_PERIOD_S * 1000000LL;
    int64_t last_step = 0;
    int samples = 0;

    while (true) {
        int64_t now = esp_timer_get_time();
        int64_t wake = next_sample;
        if (display_is_on() && s_display_until_us < wake) {
            wake = s_display_until_us;
        }
        TickType_t wait = wake > now ? pdMS_TO_TICKS((wake - now) / 1000 + 1) : 0;

        event_t ev;
        if (xQueueReceive(s_queue, &ev, wait) == pdTRUE) {
            bool was_on = display_is_on();
            now = esp_timer_get_time();
            switch (ev.type) {
            case EV_TOUCH_MINUS:
            case EV_TOUCH_PLUS:
                // first touch only wakes the display; repeats while held are rate limited
                if (was_on && s_mode == kSystemModeHeat && now - last_step > 250000) {
                    apply_setpoint(s_setpoint + (ev.type == EV_TOUCH_PLUS ? 50 : -50), true);
                    last_step = now;
                }
                show_setpoint();
                break;
            case EV_TOUCH_MODE:
                if (!valve_is_homed()) {
                    adapt_valve();
                    regulate(true);
                } else if (was_on) {
                    s_mode = s_mode == kSystemModeHeat ? kSystemModeOff : kSystemModeHeat;
                    set_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::SystemMode::Id,
                             esp_matter_enum8(s_mode));
                    show_setpoint();
                    regulate(true);
                } else {
                    show_setpoint();
                }
                break;
            case EV_FACTORY_RESET:
                show_text("rS", 3000);
                valve_retract();                 // leave the valve open and the unit removable
                vTaskDelay(pdMS_TO_TICKS(1000));
                esp_matter::factory_reset();     // erases fabrics and reboots
                break;
            case EV_SET_SETPOINT:
                if (ev.value != s_setpoint) {
                    apply_setpoint(ev.value, false);
                    regulate(false);
                }
                break;
            case EV_SET_MODE:
                if (ev.value != s_mode) {
                    s_mode = (uint8_t)ev.value;
                    regulate(true);
                }
                break;
            case EV_IDENTIFY:
                show_text("Id", 5000);
                break;
            }
        }

        now = esp_timer_get_time();
        if (display_is_on() && now >= s_display_until_us) {
            display_off();
        }
        if (now >= next_sample) {
            next_sample = now + TRV_SAMPLE_PERIOD_S * 1000000LL;
            sample_temperature();
            if (++samples % 30 == 0) {
                publish_battery();
            }
            if (now >= next_exercise && valve_is_homed() && !s_bat_critical) {
                // weekly full stroke against a stuck valve pin; also re-finds the closed point
                next_exercise = now + TRV_EXERCISE_PERIOD_S * 1000000LL;
                int keep = valve_get_open();
                valve_set_open(0);
                valve_set_open(100);
                valve_set_open(keep);
            }
            regulate(false);
        }
    }
}

extern "C" void app_main()
{
    nvs_flash_init();

    esp_pm_config_t pm_config = {
        .max_freq_mhz = CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ,
        .min_freq_mhz = CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ,
        .light_sleep_enable = true,
    };
    esp_pm_configure(&pm_config);

    s_queue = xQueueCreate(16, sizeof(event_t));
    display_init();
    ESP_ERROR_CHECK(adc_init());
    ESP_ERROR_CHECK(valve_init());
    if (sht31_init() != ESP_OK) {
        ESP_LOGE(TAG, "SHT31 not found on I2C");
    }
    touch_init();

    create_data_model();

    esp_openthread_platform_config_t config = {
        .radio_config = ESP_OPENTHREAD_DEFAULT_RADIO_CONFIG(),
        .host_config = ESP_OPENTHREAD_DEFAULT_HOST_CONFIG(),
        .port_config = ESP_OPENTHREAD_DEFAULT_PORT_CONFIG(),
    };
    set_openthread_platform_config(&config);

    esp_err_t err = esp_matter::start(app_event_cb);
    ABORT_APP_ON_FAILURE(err == ESP_OK, ESP_LOGE(TAG, "Failed to start Matter, err:%d", err));

    xTaskCreate(control_task, "control", 6144, NULL, 5, NULL);
}
