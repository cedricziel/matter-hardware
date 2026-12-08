// SHT31 (I2C) and battery / motor-current ADC
#include "drivers.h"
#include "board.h"
#include "driver/i2c_master.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_check.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "sensors";

// ---------------------------------------------------------------- ADC
static adc_oneshot_unit_handle_t s_adc;
static adc_cali_handle_t s_cali_vbat, s_cali_isense;

esp_err_t adc_init(void)
{
    adc_oneshot_unit_init_cfg_t unit = { .unit_id = ADC_UNIT_1 };
    ESP_RETURN_ON_ERROR(adc_oneshot_new_unit(&unit, &s_adc), TAG, "adc unit");

    // VBAT/2 is up to 2.4 V -> 12 dB; shunt voltage is < 0.3 V -> 0 dB for resolution
    adc_oneshot_chan_cfg_t vbat = { .atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT };
    adc_oneshot_chan_cfg_t isense = { .atten = ADC_ATTEN_DB_0, .bitwidth = ADC_BITWIDTH_DEFAULT };
    ESP_RETURN_ON_ERROR(adc_oneshot_config_channel(s_adc, ADC_CH_VBAT, &vbat), TAG, "vbat ch");
    ESP_RETURN_ON_ERROR(adc_oneshot_config_channel(s_adc, ADC_CH_ISENSE, &isense), TAG, "isense ch");

    adc_cali_curve_fitting_config_t c1 = { .unit_id = ADC_UNIT_1, .chan = ADC_CH_VBAT,
                                           .atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT };
    adc_cali_curve_fitting_config_t c2 = { .unit_id = ADC_UNIT_1, .chan = ADC_CH_ISENSE,
                                           .atten = ADC_ATTEN_DB_0, .bitwidth = ADC_BITWIDTH_DEFAULT };
    ESP_RETURN_ON_ERROR(adc_cali_create_scheme_curve_fitting(&c1, &s_cali_vbat), TAG, "cali vbat");
    ESP_RETURN_ON_ERROR(adc_cali_create_scheme_curve_fitting(&c2, &s_cali_isense), TAG, "cali isense");
    return ESP_OK;
}

int adc_read_mv(int channel, int samples)
{
    adc_cali_handle_t cali = (channel == ADC_CH_VBAT) ? s_cali_vbat : s_cali_isense;
    int sum = 0, n = 0;
    for (int i = 0; i < samples; i++) {
        int raw, mv;
        if (adc_oneshot_read(s_adc, channel, &raw) == ESP_OK &&
            adc_cali_raw_to_voltage(cali, raw, &mv) == ESP_OK) {
            sum += mv;
            n++;
        }
    }
    return n ? sum / n : 0;
}

int battery_read_mv(void)
{
    return adc_read_mv(ADC_CH_VBAT, 16) * 2;     // 1M / 1M divider
}

int battery_percent(int mv)
{
    int pct = (mv - TRV_BAT_EMPTY_MV) * 100 / (TRV_BAT_FULL_MV - TRV_BAT_EMPTY_MV);
    return pct < 0 ? 0 : pct > 100 ? 100 : pct;
}

// ---------------------------------------------------------------- SHT31
#define SHT31_ADDR 0x44          // 0x45 if the ADDR pin of your breakout is high

static i2c_master_dev_handle_t s_sht;

static uint8_t crc8(const uint8_t *d, int len)
{
    uint8_t crc = 0xFF;
    for (int i = 0; i < len; i++) {
        crc ^= d[i];
        for (int b = 0; b < 8; b++) {
            crc = (crc & 0x80) ? (crc << 1) ^ 0x31 : (crc << 1);
        }
    }
    return crc;
}

esp_err_t sht31_init(void)
{
    i2c_master_bus_config_t bus_cfg = {
        .i2c_port = I2C_NUM_0,
        .sda_io_num = PIN_SDA,
        .scl_io_num = PIN_SCL,
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = true,
    };
    i2c_master_bus_handle_t bus;
    ESP_RETURN_ON_ERROR(i2c_new_master_bus(&bus_cfg, &bus), TAG, "i2c bus");
    i2c_device_config_t dev_cfg = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7,
        .device_address = SHT31_ADDR,
        .scl_speed_hz = 100000,
    };
    ESP_RETURN_ON_ERROR(i2c_master_bus_add_device(bus, &dev_cfg, &s_sht), TAG, "i2c dev");
    return i2c_master_probe(bus, SHT31_ADDR, 100);
}

esp_err_t sht31_read(float *temp_c, float *rh)
{
    const uint8_t cmd[2] = { 0x24, 0x00 };       // single shot, high repeatability, no clock stretching
    uint8_t d[6];
    ESP_RETURN_ON_ERROR(i2c_master_transmit(s_sht, cmd, sizeof(cmd), 100), TAG, "sht cmd");
    vTaskDelay(pdMS_TO_TICKS(20));
    ESP_RETURN_ON_ERROR(i2c_master_receive(s_sht, d, sizeof(d), 100), TAG, "sht read");
    if (crc8(d, 2) != d[2] || crc8(d + 3, 2) != d[5]) {
        return ESP_ERR_INVALID_CRC;
    }
    uint16_t rt = (d[0] << 8) | d[1], rhr = (d[3] << 8) | d[4];
    *temp_c = -45.0f + 175.0f * rt / 65535.0f;
    if (rh) {
        *rh = 100.0f * rhr / 65535.0f;
    }
    return ESP_OK;
}
