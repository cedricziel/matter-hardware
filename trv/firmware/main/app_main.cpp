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
#include "trv_rust.h"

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
struct trv_event_t {
    event_type_t type;
    int32_t value;
};

static QueueHandle_t s_queue;
static uint16_t s_thermostat_ep, s_power_ep;

static int s_bat_mv;
static bool s_bat_critical;

static void post(event_type_t type, int32_t value = 0)
{
    trv_event_t ev = { type, value };
    xQueueSend(s_queue, &ev, 0);
}

// ----------------------------------------------------------------------------
// Matter side
// ----------------------------------------------------------------------------
static void set_attr(uint16_t ep, uint32_t cluster, uint32_t attr, esp_matter_attr_val_t val)
{
    lock::ScopedChipStackLock stack_lock(portMAX_DELAY);
    attribute::update(ep, cluster, attr, &val);
}

static bool get_attr(uint16_t ep, uint32_t cluster, uint32_t attr, esp_matter_attr_val_t *val)
{
    lock::ScopedChipStackLock stack_lock(portMAX_DELAY);
    return attribute::get_val(ep, cluster, attr, val) == ESP_OK;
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
    th.thermostat.features.heating.occupied_heating_setpoint = trv_setpoint_default();
    th.thermostat.control_sequence_of_operation = kControlSequenceHeatingOnly;
    th.thermostat.system_mode = kSystemModeHeat;
    endpoint_t *th_ep = endpoint::thermostat::create(node, &th, ENDPOINT_FLAG_NONE, NULL);
    ABORT_APP_ON_FAILURE(th_ep != nullptr, ESP_LOGE(TAG, "Failed to create thermostat endpoint"));
    s_thermostat_ep = endpoint::get_id(th_ep);

    cluster_t *thc = cluster::get(th_ep, Thermostat::Id);
    cluster::thermostat::attribute::create_abs_min_heat_setpoint_limit(thc, trv_setpoint_min());
    cluster::thermostat::attribute::create_abs_max_heat_setpoint_limit(thc, trv_setpoint_max());
    cluster::thermostat::attribute::create_min_heat_setpoint_limit(thc, trv_setpoint_min());
    cluster::thermostat::attribute::create_max_heat_setpoint_limit(thc, trv_setpoint_max());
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

// Matter and platform calls used by the Rust control task.
extern "C" bool trv_platform_restore_state(int16_t *setpoint, uint8_t *mode)
{
    esp_matter_attr_val_t v = esp_matter_int16(trv_setpoint_default());
    bool ok = get_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::OccupiedHeatingSetpoint::Id, &v);
    *setpoint = ok ? v.val.i16 : trv_setpoint_default();
    v = esp_matter_enum8(kSystemModeHeat);
    ok = get_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::SystemMode::Id, &v);
    *mode = ok ? v.val.u8 : kSystemModeHeat;
    return true;
}

extern "C" int trv_platform_wait_event(uint32_t timeout_ms, int32_t *value)
{
    trv_event_t ev;
    if (xQueueReceive(s_queue, &ev, pdMS_TO_TICKS(timeout_ms)) != pdTRUE) return -1;
    *value = ev.value;
    return ev.type;
}

extern "C" int64_t trv_platform_now_us(void) { return esp_timer_get_time(); }
extern "C" void trv_platform_publish_battery(void)
{
    s_bat_mv = battery_read_mv();
    int pct = trv_battery_percent(s_bat_mv);
    uint8_t level = trv_battery_level(s_bat_mv);
    s_bat_critical = level == 2;
    set_attr(s_power_ep, PowerSource::Id, PowerSource::Attributes::BatVoltage::Id,
             esp_matter_nullable_uint32(nullable<uint32_t>((uint32_t)s_bat_mv)));
    set_attr(s_power_ep, PowerSource::Id, PowerSource::Attributes::BatPercentRemaining::Id,
             esp_matter_nullable_uint8(nullable<uint8_t>((uint8_t)(pct * 2))));
    set_attr(s_power_ep, PowerSource::Id, PowerSource::Attributes::BatChargeLevel::Id, esp_matter_enum8(level));
    set_attr(s_power_ep, PowerSource::Id, PowerSource::Attributes::BatReplacementNeeded::Id,
             esp_matter_bool(level == 2));
}
extern "C" bool trv_platform_battery_critical(void) { return s_bat_critical; }
extern "C" float trv_platform_sample_temperature(void)
{
    float t;
    if (sht31_read(&t, NULL) != ESP_OK) {
        ESP_LOGW(TAG, "SHT31 read failed");
        set_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::LocalTemperature::Id,
                 esp_matter_nullable_int16(nullable<int16_t>()));
        return NAN;
    }
    esp_matter_attr_val_t cal = esp_matter_int8(0);
    if (get_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::LocalTemperatureCalibration::Id, &cal))
        t += cal.val.i8 / 10.0f;
    set_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::LocalTemperature::Id,
             esp_matter_nullable_int16(nullable<int16_t>((int16_t)lroundf(t * 100))));
    return t;
}
extern "C" void trv_platform_publish_demand(int open)
{
    set_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::PIHeatingDemand::Id,
             esp_matter_uint8((uint8_t)open));
    set_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::ThermostatRunningState::Id,
             esp_matter_bitmap16(open > 0 ? 1 : 0));
}
extern "C" void trv_platform_set_setpoint(int16_t setpoint)
{
    set_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::OccupiedHeatingSetpoint::Id,
             esp_matter_int16(setpoint));
}
extern "C" void trv_platform_set_mode(uint8_t mode)
{
    set_attr(s_thermostat_ep, Thermostat::Id, Thermostat::Attributes::SystemMode::Id, esp_matter_enum8(mode));
}
extern "C" int trv_platform_fabric_count(void)
{
    return chip::Server::GetInstance().GetFabricTable().FabricCount();
}
extern "C" void trv_platform_factory_reset(void) { esp_matter::factory_reset(); }
extern "C" void trv_platform_delay_ms(uint32_t ms) { vTaskDelay(pdMS_TO_TICKS(ms)); }
extern "C" void trv_platform_log(float temp, int16_t setpoint, uint8_t mode, int opening)
{
    ESP_LOGI(TAG, "T=%.2f C set=%.2f C mode=%u valve=%d%% bat=%d mV", temp,
             setpoint / 100.0f, mode, opening, s_bat_mv);
}

extern "C" void trv_platform_init()
{
    nvs_flash_init();

    esp_pm_config_t pm_config = {
        .max_freq_mhz = CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ,
        .min_freq_mhz = CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ,
        .light_sleep_enable = true,
    };
    esp_pm_configure(&pm_config);

    s_queue = xQueueCreate(16, sizeof(trv_event_t));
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

}

extern "C" void trv_platform_start_control_task()
{
    BaseType_t result = xTaskCreate(trv_control_task, "control", 6144, NULL, 5, NULL);
    ESP_ERROR_CHECK(result == pdPASS ? ESP_OK : ESP_ERR_NO_MEM);
}
