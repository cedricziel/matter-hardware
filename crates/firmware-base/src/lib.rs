#![no_std]

/// PI regulator state and policy shared by the host tools and firmware.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Regulator {
    integral: f32,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Config {
    pub kp: f32,
    pub ki: f32,
    pub sample_period_s: f32,
    pub min_setpoint_centi_c: i16,
    pub max_setpoint_centi_c: i16,
    pub frost_c: f32,
    pub low_battery_opening: u8,
}

/// Convert pack voltage into a bounded whole-number charge estimate.
pub fn battery_percent(millivolts: i32, empty_mv: i32, full_mv: i32) -> u8 {
    if full_mv <= empty_mv {
        return 0;
    }
    (((millivolts as i64 - empty_mv as i64) * 100 / (full_mv as i64 - empty_mv as i64))
        .clamp(0, 100)) as u8
}

/// Matter BatteryChargeLevel values: OK=0, Warning=1, Critical=2.
pub fn battery_level(millivolts: i32, warning_mv: i32, critical_mv: i32) -> u8 {
    if millivolts < critical_mv {
        2
    } else if millivolts < warning_mv {
        1
    } else {
        0
    }
}

impl Regulator {
    pub const fn new() -> Self {
        Self { integral: 0.0 }
    }

    pub const fn with_integral(integral: f32) -> Self {
        Self { integral }
    }

    pub fn reset(&mut self) {
        self.integral = 0.0;
    }

    pub fn integral(&self) -> f32 {
        self.integral
    }

    pub fn clamp_setpoint(sp: i32, cfg: Config) -> i16 {
        sp.clamp(
            cfg.min_setpoint_centi_c as i32,
            cfg.max_setpoint_centi_c as i32,
        ) as i16
    }

    /// Returns the requested valve opening, preserving the original anti-windup,
    /// frost-protection, sensor-failure, and critical-battery behavior.
    pub fn target(
        &mut self,
        temp_c: Option<f32>,
        setpoint_centi_c: i16,
        heat_mode: bool,
        battery_critical: bool,
        current_opening: i16,
        cfg: Config,
    ) -> u8 {
        if battery_critical {
            return cfg.low_battery_opening;
        }
        let Some(temp) = temp_c else {
            return if current_opening < 0 {
                50
            } else {
                current_opening.clamp(0, 100) as u8
            };
        };
        if !heat_mode {
            self.reset();
            return if temp < cfg.frost_c { 50 } else { 0 };
        }
        let error = setpoint_centi_c as f32 / 100.0 - temp;
        let p = cfg.kp * error;
        if (p + self.integral < 100.0 || error < 0.0) && (p + self.integral > 0.0 || error > 0.0) {
            self.integral += cfg.ki * error * cfg.sample_period_s;
        }
        self.integral = self.integral.clamp(0.0, 60.0);
        ((p + self.integral).clamp(0.0, 100.0) + 0.5) as u8
    }
}

#[cfg(test)]
extern crate std;

#[cfg(test)]
mod tests {
    use super::*;

    const CFG: Config = Config {
        kp: 40.0,
        ki: 0.010,
        sample_period_s: 60.0,
        min_setpoint_centi_c: 500,
        max_setpoint_centi_c: 3000,
        frost_c: 6.0,
        low_battery_opening: 30,
    };

    #[test]
    fn clamps_setpoint_and_output() {
        assert_eq!(Regulator::clamp_setpoint(100, CFG), 500);
        assert_eq!(Regulator::clamp_setpoint(3100, CFG), 3000);
        let mut r = Regulator::new();
        assert_eq!(r.target(Some(15.0), 2000, true, false, 0, CFG), 100);
    }

    #[test]
    fn handles_frost_sensor_loss_and_critical_battery() {
        let mut r = Regulator::new();
        assert_eq!(r.target(Some(5.9), 2000, false, false, 0, CFG), 50);
        assert_eq!(r.target(Some(6.0), 2000, false, false, 0, CFG), 0);
        assert_eq!(r.target(None, 2000, true, false, -1, CFG), 50);
        assert_eq!(r.target(None, 2000, true, false, 23, CFG), 23);
        assert_eq!(r.target(Some(20.0), 2000, true, true, 0, CFG), 30);
    }

    #[test]
    fn anti_windup_integral_stays_bounded() {
        let mut r = Regulator::new();
        for _ in 0..1000 {
            r.target(Some(19.0), 2000, true, false, 0, CFG);
        }
        assert_eq!(r.integral(), 60.0);
    }

    #[test]
    fn battery_readings_are_clamped_and_tiered() {
        assert_eq!(battery_percent(3000, 3300, 4650), 0);
        assert_eq!(battery_percent(3975, 3300, 4650), 50);
        assert_eq!(battery_percent(5000, 3300, 4650), 100);
        assert_eq!(battery_level(3400, 3600, 3400), 1);
        assert_eq!(battery_level(3399, 3600, 3400), 2);
        assert_eq!(battery_level(3600, 3600, 3400), 0);
    }
}
