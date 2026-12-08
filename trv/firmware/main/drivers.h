// Hardware drivers: SHT31, MAX7219 8x8, battery ADC, valve motor
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

// ---- shared ADC ----
esp_err_t adc_init(void);
int adc_read_mv(int channel, int samples);
int battery_read_mv(void);
int battery_percent(int mv);

// ---- SHT31 ----
esp_err_t sht31_init(void);
esp_err_t sht31_read(float *temp_c, float *rh);

// ---- MAX7219 8x8 ----
void display_init(void);
void display_on(void);                   // powers the rail, initialises the chip
void display_off(void);
bool display_is_on(void);
void display_clear(void);
void display_number(int value, bool half, int bar);   // two digits, ".5" pixel, bottom bar 0..8
void display_text(const char *two_chars, int bar);    // two glyphs from the small font
void display_flush(void);

// ---- valve ----
typedef enum { VALVE_OK = 0, VALVE_STALL, VALVE_TIMEOUT, VALVE_NOT_HOMED } valve_result_t;
esp_err_t valve_init(void);
valve_result_t valve_adapt(void);        // find both end stops, leaves the valve open
valve_result_t valve_set_open(int pct);  // 0 = closed, 100 = open
valve_result_t valve_retract(void);      // mounting position
bool valve_is_homed(void);
int valve_get_open(void);

#ifdef __cplusplus
}
#endif
