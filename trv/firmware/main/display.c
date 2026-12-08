// MAX7219 8x8 matrix on a switched battery rail. Bit-banged on purpose: when the
// rail is off all three lines are driven low so the module is not back-powered
// through its input protection diodes.
#include "drivers.h"
#include "board.h"
#include "esp_pm.h"
#include "esp_rom_sys.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static uint8_t s_fb[8];                  // s_fb[row], bit 7 = left column
static bool s_on;
static esp_pm_lock_handle_t s_pm;

// 3x5 font, 5 rows per glyph, bit 2 = left
typedef struct { char c; uint8_t rows[5]; } glyph_t;
static const glyph_t FONT[] = {
    {'0', {7, 5, 5, 5, 7}}, {'1', {2, 6, 2, 2, 7}}, {'2', {7, 1, 7, 4, 7}}, {'3', {7, 1, 7, 1, 7}},
    {'4', {5, 5, 7, 1, 1}}, {'5', {7, 4, 7, 1, 7}}, {'6', {7, 4, 7, 5, 7}}, {'7', {7, 1, 2, 2, 2}},
    {'8', {7, 5, 7, 5, 7}}, {'9', {7, 5, 7, 1, 7}}, {'-', {0, 0, 7, 0, 0}}, {' ', {0, 0, 0, 0, 0}},
    {'P', {7, 5, 7, 4, 4}}, {'A', {7, 5, 7, 5, 5}}, {'E', {7, 4, 7, 4, 7}}, {'L', {4, 4, 4, 4, 7}},
    {'o', {0, 0, 7, 5, 7}}, {'F', {7, 4, 7, 4, 4}}, {'r', {0, 0, 7, 4, 4}}, {'S', {7, 4, 7, 1, 7}},
    {'I', {7, 2, 2, 2, 7}}, {'b', {4, 4, 7, 5, 7}}, {'n', {0, 0, 7, 5, 5}}, {'C', {7, 4, 4, 4, 7}}, {'d', {1, 1, 7, 5, 7}},
};

static void send(uint8_t reg, uint8_t val)
{
    uint16_t w = ((uint16_t)reg << 8) | val;
    gpio_set_level(PIN_DISP_CS, 0);
    for (int i = 15; i >= 0; i--) {
        gpio_set_level(PIN_DISP_DIN, (w >> i) & 1);
        esp_rom_delay_us(2);
        gpio_set_level(PIN_DISP_CLK, 1);
        esp_rom_delay_us(2);
        gpio_set_level(PIN_DISP_CLK, 0);
    }
    gpio_set_level(PIN_DISP_CS, 1);
    esp_rom_delay_us(2);
}

void display_init(void)
{
    gpio_config_t io = {
        .pin_bit_mask = BIT64(PIN_DISP_CLK) | BIT64(PIN_DISP_DIN) | BIT64(PIN_DISP_CS) | BIT64(PIN_DISP_EN),
        .mode = GPIO_MODE_OUTPUT,
    };
    gpio_config(&io);
    gpio_set_level(PIN_DISP_EN, 0);
    gpio_set_level(PIN_DISP_CLK, 0);
    gpio_set_level(PIN_DISP_DIN, 0);
    gpio_set_level(PIN_DISP_CS, 0);
    esp_pm_lock_create(ESP_PM_NO_LIGHT_SLEEP, 0, "disp", &s_pm);
}

void display_on(void)
{
    if (s_on) {
        return;
    }
    esp_pm_lock_acquire(s_pm);           // GPIO levels are not kept in light sleep
    gpio_set_level(PIN_DISP_CS, 1);
    gpio_set_level(PIN_DISP_EN, 1);
    vTaskDelay(pdMS_TO_TICKS(30));
    send(0x0F, 0x00);                    // display test off
    send(0x09, 0x00);                    // no BCD decode
    send(0x0B, 0x07);                    // scan all 8 rows
    send(0x0A, TRV_DISP_INTENSITY);
    for (int r = 1; r <= 8; r++) {
        send(r, 0);
    }
    send(0x0C, 0x01);                    // leave shutdown
    s_on = true;
}

void display_off(void)
{
    if (!s_on) {
        return;
    }
    send(0x0C, 0x00);
    gpio_set_level(PIN_DISP_EN, 0);
    gpio_set_level(PIN_DISP_CS, 0);
    gpio_set_level(PIN_DISP_DIN, 0);
    gpio_set_level(PIN_DISP_CLK, 0);
    s_on = false;
    esp_pm_lock_release(s_pm);
}

bool display_is_on(void)
{
    return s_on;
}

void display_clear(void)
{
    for (int r = 0; r < 8; r++) {
        s_fb[r] = 0;
    }
}

static void put_glyph(char c, int col)
{
    for (unsigned i = 0; i < sizeof(FONT) / sizeof(FONT[0]); i++) {
        if (FONT[i].c == c) {
            for (int r = 0; r < 5; r++) {
                s_fb[1 + r] |= (uint8_t)(FONT[i].rows[r] << (5 - col));
            }
            return;
        }
    }
}

static void put_bar(int bar)
{
    for (int i = 0; i < bar && i < 8; i++) {
        s_fb[7] |= 0x80 >> i;
    }
}

void display_text(const char *two_chars, int bar)
{
    display_clear();
    put_glyph(two_chars[0], 0);
    put_glyph(two_chars[1], 4);
    put_bar(bar);
    display_flush();
}

void display_number(int value, bool half, int bar)
{
    display_clear();
    if (value > 99) {
        value = 99;
    }
    if (value >= 10) {
        put_glyph('0' + value / 10, 0);
    }
    put_glyph('0' + value % 10, 4);
    if (half) {
        s_fb[5] |= 0x01;                 // ".5" marker, bottom right of the digits
    }
    put_bar(bar);
    display_flush();
}

void display_flush(void)
{
    if (!s_on) {
        return;
    }
    for (int r = 0; r < 8; r++) {
        uint8_t out = 0;
        for (int c = 0; c < 8; c++) {
            int sr = r, sc = c;          // source pixel for output (r, c) after rotation
            for (int k = 0; k < TRV_DISP_ROTATION; k++) {
                int t = sr;
                sr = 7 - sc;
                sc = t;
            }
            if (s_fb[sr] & (0x80 >> sc)) {
                out |= 0x80 >> c;
            }
        }
        send(1 + r, out);
    }
}
