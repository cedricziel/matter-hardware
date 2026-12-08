#![no_std]

mod control;
mod display;
mod sht31;
mod valve;

use firmware_base::{battery_level, battery_percent, Config};

const CONFIG: Config = Config {
    kp: 40.0,
    ki: 0.010,
    sample_period_s: 60.0,
    min_setpoint_centi_c: 500,
    max_setpoint_centi_c: 3000,
    frost_c: 6.0,
    low_battery_opening: 30,
};
const BATTERY_FULL_MV: i32 = 4650;
const BATTERY_EMPTY_MV: i32 = 3300;
const BATTERY_WARN_MV: i32 = 3600;
const BATTERY_CRIT_MV: i32 = 3400;
const SAMPLE_PERIOD_S: u64 = 60;
const EXERCISE_PERIOD_S: u64 = 7 * 24 * 3600;
const MIN_MOVE_PCT: i32 = 8;
const DEFAULT_SETPOINT: i16 = 2000;
const DISPLAY_TIMEOUT_MS: u64 = 6000;

#[no_mangle]
pub extern "C" fn app_main() {
    extern "C" {
        fn trv_platform_init();
        fn trv_platform_start_control_task();
    }
    unsafe {
        trv_platform_init();
        trv_platform_start_control_task();
    }
}

#[no_mangle]
pub extern "C" fn trv_battery_percent(millivolts: i32) -> u8 {
    battery_percent(millivolts, BATTERY_EMPTY_MV, BATTERY_FULL_MV)
}

#[no_mangle]
pub extern "C" fn trv_battery_level(millivolts: i32) -> u8 {
    battery_level(millivolts, BATTERY_WARN_MV, BATTERY_CRIT_MV)
}

#[no_mangle]
pub extern "C" fn trv_setpoint_min() -> i16 {
    CONFIG.min_setpoint_centi_c
}
#[no_mangle]
pub extern "C" fn trv_setpoint_max() -> i16 {
    CONFIG.max_setpoint_centi_c
}
#[no_mangle]
pub extern "C" fn trv_setpoint_default() -> i16 {
    DEFAULT_SETPOINT
}

#[cfg(not(test))]
#[panic_handler]
fn panic(_: &core::panic::PanicInfo<'_>) -> ! {
    loop {
        core::hint::spin_loop();
    }
}
