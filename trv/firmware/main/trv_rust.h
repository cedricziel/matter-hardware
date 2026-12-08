#pragma once

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

uint8_t trv_battery_percent(int32_t millivolts);
uint8_t trv_battery_level(int32_t millivolts);
int16_t trv_setpoint_min(void);
int16_t trv_setpoint_max(void);
int16_t trv_setpoint_default(void);
void trv_platform_init(void);
void trv_platform_start_control_task(void);
void trv_control_task(void *arg);

#ifdef __cplusplus
}
#endif
