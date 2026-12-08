#pragma once

#include <stdint.h>

typedef enum {
    TRV_TOUCH_MINUS = 0,
    TRV_TOUCH_PLUS = 1,
    TRV_TOUCH_MODE = 2,
    TRV_TOUCH_FACTORY_RESET = 3,
} trv_touch_event_t;

int32_t trv_board_init(void);

void trv_board_on_touch(int32_t event);
