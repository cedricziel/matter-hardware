const MAX_TRAVEL_UM: i32 = 6_300;
const STALL_SAMPLES: i32 = 5;
const BLANKING_MS: i32 = 200;

#[repr(C)]
#[derive(Clone, Copy)]
struct HwConfig {
    has_encoder: i32,
    encoder_invert: i32,
    counts_per_mm: f32,
    mm_per_s_noenc: f32,
    stroke_mm: f32,
    relax_mm: f32,
    duty_run: i32,
    duty_home: i32,
    shunt_milliohm: i32,
    stall_ma: i32,
    move_timeout_ms: i32,
}

extern "C" {
    fn valve_hw_init() -> i32;
    fn valve_hw_get_config(config: *mut HwConfig);
    fn valve_hw_drive(dir: i32, duty: i32);
    fn valve_hw_encoder_power(enabled: i32);
    fn valve_hw_encoder_count() -> i32;
    fn valve_hw_current_ma() -> i32;
    fn valve_hw_now_us() -> u64;
    fn valve_hw_delay_ms(ms: u32);
    fn valve_hw_pm_acquire();
    fn valve_hw_pm_release();
}

#[derive(Clone, Copy)]
#[repr(i32)]
enum ResultCode {
    Ok = 0,
    Stall = 1,
    Timeout = 2,
    NotHomed = 3,
}

struct ValveState {
    config: HwConfig,
    pos_um: i32,
    noenc_remainder_um: f32,
    closed_um: i32,
    open_um: i32,
    homed: bool,
    pct: i32,
    initialized: bool,
}

static mut STATE: ValveState = ValveState {
    config: HwConfig {
        has_encoder: 0,
        encoder_invert: 0,
        counts_per_mm: 1.0,
        mm_per_s_noenc: 0.0,
        stroke_mm: 0.0,
        relax_mm: 0.0,
        duty_run: 200,
        duty_home: 150,
        shunt_milliohm: 330,
        stall_ma: 260,
        move_timeout_ms: 45_000,
    },
    pos_um: 0,
    noenc_remainder_um: 0.0,
    closed_um: 0,
    open_um: 0,
    homed: false,
    pct: -1,
    initialized: false,
};

#[inline]
fn abs_diff(a: i32, b: i32) -> i64 {
    (a as i64 - b as i64).abs()
}

unsafe fn run(state: &mut ValveState, dir: i32, duty: i32, target_um: i32) -> ResultCode {
    let mut result = ResultCode::Timeout;
    let mut over = 0;
    let mut still_ms = 0;
    let mut ref_um = state.pos_um;
    let start_us = valve_hw_now_us();
    let mut prev_us = start_us;

    valve_hw_pm_acquire();
    valve_hw_encoder_power(1);
    valve_hw_delay_ms(5);
    let mut last_count = if state.config.has_encoder != 0 {
        valve_hw_encoder_count()
    } else {
        0
    };

    loop {
        let now_us = valve_hw_now_us();
        let ms = ((now_us - start_us) / 1_000) as i32;
        let dt_ms = ((now_us - prev_us) / 1_000) as i32;
        prev_us = now_us;

        // Ease the gearbox into motion over the first 150 ms.
        let drive_duty = if ms < 150 {
            90 + (duty - 90) * ms / 150
        } else {
            duty
        };
        valve_hw_drive(dir, drive_duty);

        if state.config.has_encoder != 0 {
            let count = valve_hw_encoder_count();
            let mut delta = count - last_count;
            last_count = count;
            if state.config.encoder_invert != 0 {
                delta = -delta;
            }
            state.pos_um += (delta as f32 * 1_000.0 / state.config.counts_per_mm) as i32;
        } else {
            let delta_um = state.noenc_remainder_um
                + dir as f32 * dt_ms as f32 * state.config.mm_per_s_noenc * drive_duty as f32
                    / state.config.duty_run as f32;
            let whole_um = delta_um as i32;
            state.pos_um += whole_um;
            state.noenc_remainder_um = delta_um - whole_um as f32;
        }

        if (dir > 0 && state.pos_um >= target_um) || (dir < 0 && state.pos_um <= target_um) {
            result = ResultCode::Ok;
            break;
        }

        if ms > BLANKING_MS {
            over = if valve_hw_current_ma() > state.config.stall_ma {
                over + 1
            } else {
                0
            };
            if state.config.has_encoder != 0 {
                still_ms += dt_ms;
                if abs_diff(state.pos_um, ref_um) > 15 {
                    ref_um = state.pos_um;
                    still_ms = 0;
                }
            }
            if over >= STALL_SAMPLES || still_ms > 150 {
                result = ResultCode::Stall;
                break;
            }
        }
        if ms > state.config.move_timeout_ms {
            break;
        }
        valve_hw_delay_ms(10);
    }

    // Always stop the motor before coast-down and final encoder sampling.
    valve_hw_drive(0, 0);
    valve_hw_delay_ms(60);
    if state.config.has_encoder != 0 {
        let count = valve_hw_encoder_count();
        let mut delta = count - last_count;
        if state.config.encoder_invert != 0 {
            delta = -delta;
        }
        state.pos_um += (delta as f32 * 1_000.0 / state.config.counts_per_mm) as i32;
    }
    valve_hw_encoder_power(0);
    valve_hw_pm_release();
    result
}

unsafe fn retract(state: &mut ValveState) -> ResultCode {
    state.homed = false;
    state.pct = -1;
    let result = run(state, -1, state.config.duty_home, i32::MIN / 2);
    if !matches!(result, ResultCode::Stall) {
        return result;
    }
    state.pos_um = 0;
    state.noenc_remainder_um = 0.0;
    let relax_um = (state.config.relax_mm * 1_000.0) as i32;
    let result = run(state, 1, state.config.duty_home, relax_um);
    if matches!(result, ResultCode::Ok) {
        ResultCode::Ok
    } else {
        result
    }
}

unsafe fn recalculate_endpoints(state: &mut ValveState) {
    state.closed_um = state.pos_um - (state.config.relax_mm * 1_000.0) as i32;
    state.open_um = state.closed_um - (state.config.stroke_mm * 1_000.0) as i32;
    if state.open_um < 200 {
        state.open_um = 200;
    }
}

#[no_mangle]
/// Initializes the valve hardware and loads board tunables; returns an ESP-IDF error code.
pub unsafe extern "C" fn valve_init() -> i32 {
    let result = valve_hw_init();
    if result != 0 {
        return result;
    }
    let state = &mut *core::ptr::addr_of_mut!(STATE);
    valve_hw_get_config(&mut state.config);
    state.initialized = true;
    0
}

#[no_mangle]
/// Retracts to the mounting position; returns a `valve_result_t` value.
pub unsafe extern "C" fn valve_retract() -> i32 {
    let state = &mut *core::ptr::addr_of_mut!(STATE);
    if !state.initialized {
        return ResultCode::Timeout as i32;
    }
    retract(state) as i32
}

#[no_mangle]
/// Finds both end stops and leaves the valve open; returns a `valve_result_t` value.
pub unsafe extern "C" fn valve_adapt() -> i32 {
    let state = &mut *core::ptr::addr_of_mut!(STATE);
    if !state.initialized {
        return ResultCode::Timeout as i32;
    }
    let retract_result = retract(state);
    if !matches!(retract_result, ResultCode::Ok) {
        return retract_result as i32;
    }
    if !matches!(
        run(state, 1, state.config.duty_home, MAX_TRAVEL_UM),
        ResultCode::Stall
    ) {
        let _ = retract(state);
        return ResultCode::NotHomed as i32;
    }
    recalculate_endpoints(state);
    state.homed = true;
    valve_set_open(100)
}

#[no_mangle]
/// Moves to the requested 0–100 percent opening, clamped to that range.
pub unsafe extern "C" fn valve_set_open(requested_pct: i32) -> i32 {
    let state = &mut *core::ptr::addr_of_mut!(STATE);
    if !state.homed {
        return ResultCode::NotHomed as i32;
    }
    let pct = requested_pct.clamp(0, 100);
    let target = state.closed_um - (state.closed_um - state.open_um) * pct / 100;
    if abs_diff(target, state.pos_um) < 30 {
        state.pct = pct;
        return ResultCode::Ok as i32;
    }

    let dir = if target > state.pos_um { 1 } else { -1 };
    let mut result = run(state, dir, state.config.duty_run, target);
    if matches!(result, ResultCode::Stall) && dir > 0 {
        recalculate_endpoints(state);
        result = run(state, -1, state.config.duty_run, state.closed_um);
    }
    if matches!(result, ResultCode::Ok) {
        state.pct = pct;
    } else if matches!(result, ResultCode::Timeout | ResultCode::Stall) {
        state.homed = false;
    }
    result as i32
}

#[no_mangle]
/// Reports whether adaptation found both end stops.
pub unsafe extern "C" fn valve_is_homed() -> bool {
    (*core::ptr::addr_of!(STATE)).homed
}

#[no_mangle]
/// Returns the last successfully commanded opening, or -1 if unavailable.
pub unsafe extern "C" fn valve_get_open() -> i32 {
    (*core::ptr::addr_of!(STATE)).pct
}

fn calibrated_position_pct(state: &ValveState) -> i32 {
    let travel = state.open_um - state.closed_um;
    if !state.homed || travel.abs() < 30 {
        return -1;
    }
    ((state.pos_um - state.closed_um) * 100 / travel).clamp(0, 100)
}

fn position_is_estimated(state: &ValveState) -> bool {
    state.config.has_encoder == 0
}

/// Returns calibrated measured travel percent, or -1 until homed or after a motion fault.
/// This is distinct from `valve_get_open`, which is the last commanded setpoint.
#[no_mangle]
pub unsafe extern "C" fn valve_get_position() -> i32 {
    calibrated_position_pct(&*core::ptr::addr_of!(STATE))
}

/// Returns true when position is inferred from run time instead of encoder counts.
#[no_mangle]
pub unsafe extern "C" fn valve_position_is_estimated() -> bool {
    position_is_estimated(&*core::ptr::addr_of!(STATE))
}

#[cfg(test)]
mod tests {
    use super::*;

    static mut NOW_US: u64 = 0;
    static mut CURRENT_MA: i32 = 0;
    static mut LAST_DRIVE: (i32, i32) = (0, 0);
    static mut ENCODER_POWERED: bool = false;
    static mut PM_HELD: bool = false;

    #[no_mangle]
    extern "C" fn valve_hw_init() -> i32 {
        0
    }
    #[no_mangle]
    extern "C" fn valve_hw_get_config(_: *mut HwConfig) {}
    #[no_mangle]
    extern "C" fn valve_hw_drive(dir: i32, duty: i32) {
        unsafe {
            LAST_DRIVE = (dir, duty);
        }
    }
    #[no_mangle]
    extern "C" fn valve_hw_encoder_power(enabled: i32) {
        unsafe {
            ENCODER_POWERED = enabled != 0;
        }
    }
    #[no_mangle]
    extern "C" fn valve_hw_encoder_count() -> i32 {
        0
    }
    #[no_mangle]
    extern "C" fn valve_hw_current_ma() -> i32 {
        unsafe { CURRENT_MA }
    }
    #[no_mangle]
    extern "C" fn valve_hw_now_us() -> u64 {
        unsafe { NOW_US }
    }
    #[no_mangle]
    extern "C" fn valve_hw_delay_ms(ms: u32) {
        unsafe {
            NOW_US += ms as u64 * 1_000;
        }
    }
    #[no_mangle]
    extern "C" fn valve_hw_pm_acquire() {
        unsafe {
            PM_HELD = true;
        }
    }
    #[no_mangle]
    extern "C" fn valve_hw_pm_release() {
        unsafe {
            PM_HELD = false;
        }
    }

    fn test_state(timeout_ms: i32) -> ValveState {
        ValveState {
            config: HwConfig {
                has_encoder: 0,
                encoder_invert: 0,
                counts_per_mm: 1.0,
                mm_per_s_noenc: 0.55,
                stroke_mm: 3.0,
                relax_mm: 0.1,
                duty_run: 200,
                duty_home: 150,
                shunt_milliohm: 330,
                stall_ma: 260,
                move_timeout_ms: timeout_ms,
            },
            pos_um: 0,
            noenc_remainder_um: 0.0,
            closed_um: 0,
            open_um: 0,
            homed: false,
            pct: -1,
            initialized: true,
        }
    }

    #[test]
    fn calibrated_position_is_invalid_until_homed_and_tracks_travel() {
        let mut state = test_state(1_000);
        state.closed_um = 3_200;
        state.open_um = 200;
        state.pos_um = 1_700;
        assert_eq!(calibrated_position_pct(&state), -1);
        state.homed = true;
        assert_eq!(calibrated_position_pct(&state), 50);
        state.pos_um = 3_500;
        assert_eq!(calibrated_position_pct(&state), 0);
        state.pos_um = 0;
        assert_eq!(calibrated_position_pct(&state), 100);
        state.open_um = state.closed_um;
        assert_eq!(calibrated_position_pct(&state), -1);
    }

    #[test]
    fn position_source_reports_encoder_or_estimation() {
        let mut state = test_state(1_000);
        assert!(position_is_estimated(&state));
        state.config.has_encoder = 1;
        assert!(!position_is_estimated(&state));
    }

    unsafe fn reset_mock(current_ma: i32) {
        NOW_US = 0;
        CURRENT_MA = current_ma;
        LAST_DRIVE = (0, 0);
        ENCODER_POWERED = false;
        PM_HELD = false;
    }

    #[test]
    fn stall_and_timeout_stop_motor_and_release_resources() {
        unsafe {
            reset_mock(0);
            let mut state = test_state(1_000);
            let result = run(&mut state, 1, 150, 100);
            assert!(matches!(result, ResultCode::Ok));
            assert!(state.pos_um >= 100);

            reset_mock(500);
            let mut state = test_state(1_000);
            let result = run(&mut state, 1, 150, 6_300);
            assert!(matches!(result, ResultCode::Stall));
            let last_drive = LAST_DRIVE;
            assert_eq!(last_drive, (0, 0));
            assert!(!ENCODER_POWERED);
            assert!(!PM_HELD);
            reset_mock(0);
            let mut state = test_state(20);
            let result = run(&mut state, 1, 150, 6_300);
            assert!(matches!(result, ResultCode::Timeout));
            let last_drive = LAST_DRIVE;
            assert_eq!(last_drive, (0, 0));
            assert!(!ENCODER_POWERED);
            assert!(!PM_HELD);
            assert!(NOW_US >= 60_000);
        }
    }
}
