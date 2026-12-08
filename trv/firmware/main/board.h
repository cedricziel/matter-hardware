// Pin map and tunables for the TRV main board v0.1 (ESP32-C6-WROOM-1)
#pragma once
#include "driver/gpio.h"

// ---- pins ------------------------------------------------------------------
#define PIN_ENC_A        GPIO_NUM_0
#define PIN_ENC_B        GPIO_NUM_1
#define PIN_VBAT_SENSE   GPIO_NUM_2      // ADC1_CH2, VBAT / 2
#define PIN_ISENSE       GPIO_NUM_3      // ADC1_CH3, motor current over 0.33 ohm
#define PIN_TOUCH_MINUS  GPIO_NUM_4      // TTP223 outputs, active high, LP pads (wake)
#define PIN_TOUCH_PLUS   GPIO_NUM_5
#define PIN_TOUCH_MODE   GPIO_NUM_6
#define PIN_ENC_PWR      GPIO_NUM_7      // powers the hall encoder only while moving
#define PIN_MOT_IA       GPIO_NUM_10     // L9110S
#define PIN_MOT_IB       GPIO_NUM_11
#define PIN_DISP_CLK     GPIO_NUM_18     // MAX7219, bit-banged
#define PIN_DISP_DIN     GPIO_NUM_19
#define PIN_DISP_CS      GPIO_NUM_20
#define PIN_DISP_EN      GPIO_NUM_21     // high = display rail on
#define PIN_SDA          GPIO_NUM_22     // SHT31
#define PIN_SCL          GPIO_NUM_23

#define ADC_CH_VBAT      ADC_CHANNEL_2
#define ADC_CH_ISENSE    ADC_CHANNEL_3

// ---- drive train -------------------------------------------------------------
#define TRV_HAS_ENCODER        1         // 0: plain N20, position by run time
#define TRV_MOTOR_INVERT       0         // 1 if "extend" retracts the plunger
#define TRV_ENC_INVERT         0         // 1 if counts fall while extending
// counts per mm of plunger travel: PPR(7) x 4 (quadrature) x gear ratio / 0.7 mm pitch
#define TRV_GEAR_RATIO         150
#define TRV_COUNTS_PER_MM      ((7 * 4 * TRV_GEAR_RATIO) / 0.7f)
#define TRV_MM_PER_S_NOENC     0.55f     // only used without encoder: measure and adjust
#define TRV_STROKE_MM          3.0f      // working stroke measured back from the closed stop
#define TRV_RELAX_MM           0.10f     // back off after hitting a stop
#define TRV_DUTY_RUN           200       // 0..255
#define TRV_DUTY_HOME          150
#define TRV_SHUNT_MILLIOHM     330
#define TRV_STALL_MA           260       // tune: just above the running current under load
#define TRV_MOVE_TIMEOUT_MS    45000

// ---- control ------------------------------------------------------------------
#define TRV_SAMPLE_PERIOD_S    60
#define TRV_SETPOINT_MIN       500       // 0.01 degC
#define TRV_SETPOINT_MAX       3000
#define TRV_SETPOINT_DEFAULT   2000
#define TRV_KP                 40.0f     // % valve per K
#define TRV_KI                 0.010f    // % valve per K per second
#define TRV_MIN_MOVE_PCT       8         // ignore smaller corrections to save battery
#define TRV_FROST_C            6.0f
#define TRV_EXERCISE_PERIOD_S  (7 * 24 * 3600)
#define TRV_LOWBAT_VALVE_PCT   30        // park here when the battery is critical

// ---- battery (3 x AA alkaline) -------------------------------------------------------
#define TRV_BAT_FULL_MV        4650
#define TRV_BAT_EMPTY_MV       3300
#define TRV_BAT_WARN_MV        3600
#define TRV_BAT_CRIT_MV        3400

// ---- display ---------------------------------------------------------------------
#define TRV_DISP_ROTATION      0         // 0..3 quarter turns, depends on how the module is mounted
#define TRV_DISP_INTENSITY     2         // 0..15
#define TRV_DISP_TIMEOUT_MS    6000
