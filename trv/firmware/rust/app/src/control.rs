use firmware_base::Regulator;

use crate::{CONFIG, MIN_MOVE_PCT};

pub const MODE_OFF: u8 = 0;
pub const MODE_HEAT: u8 = 4;

pub fn show_text(text: &'static core::ffi::CStr) {
    unsafe {
        crate::display::display_on();
        crate::display::display_text(text.as_ptr(), 0);
    }
}

pub fn regulate(
    regulator: &mut Regulator,
    temp: Option<f32>,
    setpoint: i16,
    mode: u8,
    battery_critical: bool,
    force: bool,
) -> i32 {
    let current = unsafe { crate::valve::valve_get_position() };
    let target = regulator.target(
        temp,
        setpoint,
        mode == MODE_HEAT,
        battery_critical,
        current as i16,
        CONFIG,
    ) as i32;
    let worth_it = current < 0
        || (target - current).abs() >= MIN_MOVE_PCT
        || (target != current && (target == 0 || target == 100));
    unsafe {
        if crate::valve::valve_is_homed() && (force || worth_it) && target != current {
            let _ = crate::valve::valve_set_open(target);
        }
        target.clamp(0, 100)
    }
}
