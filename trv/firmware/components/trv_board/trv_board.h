#pragma once

#include <stdint.h>

typedef enum {
    TRV_TOUCH_MINUS = 0,
    TRV_TOUCH_PLUS = 1,
    TRV_TOUCH_MODE = 2,
    TRV_TOUCH_FACTORY_RESET = 3,
    TRV_BUTTON_WAKE = 4,
    TRV_BUTTON_MINUS_DOWN = 5,
    TRV_BUTTON_MINUS_UP = 6,
    TRV_BUTTON_PLUS_DOWN = 7,
    TRV_BUTTON_PLUS_UP = 8,
} trv_touch_event_t;

int32_t trv_board_init(void);

void trv_board_on_touch(int32_t event);
