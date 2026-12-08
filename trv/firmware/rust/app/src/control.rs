use core::ffi::c_void;
use firmware_base::Regulator;

use crate::{
    CONFIG, DEFAULT_SETPOINT, DISPLAY_TIMEOUT_MS, EXERCISE_PERIOD_S, MIN_MOVE_PCT, SAMPLE_PERIOD_S,
};

const MODE_OFF: u8 = 0;
const MODE_HEAT: u8 = 4;
const EV_MINUS: i32 = 0;
const EV_PLUS: i32 = 1;
const EV_MODE: i32 = 2;
const EV_FACTORY_RESET: i32 = 3;
const EV_SET_SETPOINT: i32 = 4;
const EV_SET_MODE: i32 = 5;
const EV_IDENTIFY: i32 = 6;

extern "C" {
    fn trv_platform_restore_state(setpoint: *mut i16, mode: *mut u8) -> bool;
    fn trv_platform_wait_event(timeout_ms: u32, value: *mut i32) -> i32;
    fn trv_platform_now_us() -> i64;
    fn trv_platform_publish_battery();
    fn trv_platform_battery_critical() -> bool;
    fn trv_platform_sample_temperature() -> f32;
    fn trv_platform_publish_demand(opening: i32);
    fn trv_platform_set_setpoint(setpoint: i16);
    fn trv_platform_set_mode(mode: u8);
    fn trv_platform_fabric_count() -> i32;
    fn trv_platform_factory_reset();
    fn trv_platform_delay_ms(ms: u32);
    fn trv_platform_log(temp: f32, setpoint: i16, mode: u8, opening: i32);
    fn valve_retract() -> i32;
    fn valve_adapt() -> i32;
    fn valve_set_open(opening: i32) -> i32;
    fn valve_is_homed() -> bool;
    fn valve_get_open() -> i32;
}

unsafe fn show_setpoint(setpoint: i16, mode: u8, error: bool) {
    crate::display::display_on();
    let opening = crate::valve::valve_get_open();
    let bar = if opening < 0 {
        0
    } else {
        (opening * 8 + 50) / 100
    };
    if !crate::valve::valve_is_homed() {
        crate::display::display_text(if error { c"E2" } else { c"In" }.as_ptr(), 0);
    } else if mode == MODE_OFF {
        crate::display::display_text(c"--".as_ptr(), bar);
    } else {
        crate::display::display_number(setpoint as i32 / 100, setpoint % 100 >= 50, bar);
    }
}

unsafe fn show_text(text: *const core::ffi::c_char) {
    crate::display::display_on();
    crate::display::display_text(text, 0);
}

unsafe fn regulate(
    regulator: &mut Regulator,
    temp: f32,
    setpoint: i16,
    mode: u8,
    battery_critical: bool,
    force: bool,
) {
    let current = valve_get_open();
    let target = regulator.target(
        if temp.is_finite() { Some(temp) } else { None },
        setpoint,
        mode == MODE_HEAT,
        battery_critical,
        current as i16,
        CONFIG,
    ) as i32;
    let worth_it = current < 0
        || (target - current).abs() >= MIN_MOVE_PCT
        || (target != current && (target == 0 || target == 100));
    if valve_is_homed() && (force || worth_it) && target != current {
        valve_set_open(target);
    }
    let opening = valve_get_open().max(0);
    trv_platform_publish_demand(opening);
    trv_platform_log(temp, setpoint, mode, opening);
}

#[no_mangle]
pub unsafe extern "C" fn trv_control_task(_: *mut c_void) {
    let mut setpoint = DEFAULT_SETPOINT;
    let mut mode = MODE_HEAT;
    trv_platform_restore_state(&mut setpoint, &mut mode);
    let mut regulator = Regulator::new();
    trv_platform_publish_battery();
    let mut battery_critical = trv_platform_battery_critical();
    let mut temp = trv_platform_sample_temperature();
    if trv_platform_fabric_count() == 0 {
        show_text(c"PA".as_ptr());
        trv_platform_delay_ms(4000);
    }
    valve_retract();
    show_text(c"In".as_ptr());

    let mut now = trv_platform_now_us();
    let mut next_sample = now + (SAMPLE_PERIOD_S as i64 * 1_000_000);
    let mut next_exercise = now + (EXERCISE_PERIOD_S as i64 * 1_000_000);
    let mut display_until = trv_platform_now_us() + 30_000_000;
    let mut last_step = 0i64;
    let mut samples = 0u32;
    let mut valve_error = false;
    loop {
        now = trv_platform_now_us();
        let mut wake = next_sample;
        if crate::display::display_is_on() && display_until < wake {
            wake = display_until;
        }
        let timeout = if wake > now {
            ((wake - now) / 1000 + 1) as u32
        } else {
            0
        };
        let mut value = 0;
        let event = trv_platform_wait_event(timeout, &mut value);
        if event >= 0 {
            let was_on = crate::display::display_is_on();
            now = trv_platform_now_us();
            match event {
                EV_MINUS | EV_PLUS => {
                    if was_on && mode == MODE_HEAT && now - last_step > 250_000 {
                        setpoint = Regulator::clamp_setpoint(
                            setpoint as i32 + if event == EV_PLUS { 50 } else { -50 },
                            CONFIG,
                        );
                        trv_platform_set_setpoint(setpoint);
                        last_step = now;
                    }
                    show_setpoint(setpoint, mode, valve_error);
                    display_until = trv_platform_now_us() + DISPLAY_TIMEOUT_MS as i64 * 1000;
                }
                EV_MODE => {
                    if !valve_is_homed() {
                        show_text(c"Ad".as_ptr());
                        valve_error = valve_adapt() != 0;
                        show_setpoint(setpoint, mode, valve_error);
                        regulate(&mut regulator, temp, setpoint, mode, battery_critical, true);
                    } else if was_on {
                        mode = if mode == MODE_HEAT {
                            MODE_OFF
                        } else {
                            MODE_HEAT
                        };
                        trv_platform_set_mode(mode);
                        show_setpoint(setpoint, mode, valve_error);
                        regulate(&mut regulator, temp, setpoint, mode, battery_critical, true);
                    } else {
                        show_setpoint(setpoint, mode, valve_error);
                    }
                    display_until = trv_platform_now_us() + DISPLAY_TIMEOUT_MS as i64 * 1000;
                }
                EV_FACTORY_RESET => {
                    show_text(c"rS".as_ptr());
                    valve_retract();
                    trv_platform_delay_ms(1000);
                    trv_platform_factory_reset();
                }
                EV_SET_SETPOINT => {
                    let clamped = Regulator::clamp_setpoint(value, CONFIG);
                    if clamped != setpoint {
                        setpoint = clamped;
                        regulate(
                            &mut regulator,
                            temp,
                            setpoint,
                            mode,
                            battery_critical,
                            false,
                        );
                    }
                }
                EV_SET_MODE => {
                    if value as u8 != mode {
                        mode = value as u8;
                        regulate(&mut regulator, temp, setpoint, mode, battery_critical, true);
                    }
                }
                EV_IDENTIFY => {
                    show_text(c"Id".as_ptr());
                    display_until = trv_platform_now_us() + 5_000_000;
                }
                _ => {}
            }
        }
        now = trv_platform_now_us();
        if crate::display::display_is_on() && now >= display_until {
            crate::display::display_off();
        }
        if now >= next_sample {
            next_sample = now + SAMPLE_PERIOD_S as i64 * 1_000_000;
            temp = trv_platform_sample_temperature();
            samples += 1;
            if samples.is_multiple_of(30) {
                trv_platform_publish_battery();
                battery_critical = trv_platform_battery_critical();
            }
            if now >= next_exercise && valve_is_homed() && !battery_critical {
                next_exercise = now + EXERCISE_PERIOD_S as i64 * 1_000_000;
                let keep = valve_get_open();
                valve_set_open(0);
                valve_set_open(100);
                valve_set_open(keep);
            }
            regulate(
                &mut regulator,
                temp,
                setpoint,
                mode,
                battery_critical,
                false,
            );
        }
    }
}
