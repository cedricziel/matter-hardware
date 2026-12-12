use core::ffi::c_char;

unsafe extern "C" {
    fn display_hw_init() -> i32;
    fn display_hw_on();
    fn display_hw_off();
    fn display_hw_is_on() -> bool;
    fn display_hw_command(data: *const u8, len: usize) -> i32;
    fn display_hw_data(data: *const u8, len: usize) -> i32;
}

const FONT: &[(u8, [u8; 5])] = &[
    (b'0', [0x3e, 0x51, 0x49, 0x45, 0x3e]),
    (b'1', [0, 0x42, 0x7f, 0x40, 0]),
    (b'2', [0x42, 0x61, 0x51, 0x49, 0x46]),
    (b'3', [0x21, 0x41, 0x45, 0x4b, 0x31]),
    (b'4', [0x18, 0x14, 0x12, 0x7f, 0x10]),
    (b'5', [0x27, 0x45, 0x45, 0x45, 0x39]),
    (b'6', [0x3c, 0x4a, 0x49, 0x49, 0x30]),
    (b'7', [1, 0x71, 9, 5, 3]),
    (b'8', [0x36, 0x49, 0x49, 0x49, 0x36]),
    (b'9', [6, 0x49, 0x49, 0x29, 0x1e]),
    (b'A', [0x7e, 0x11, 0x11, 0x11, 0x7e]),
    (b'B', [0x7f, 0x49, 0x49, 0x49, 0x36]),
    (b'C', [0x3e, 0x41, 0x41, 0x41, 0x22]),
    (b'D', [0x7f, 0x41, 0x41, 0x22, 0x1c]),
    (b'E', [0x7f, 0x49, 0x49, 0x49, 0x41]),
    (b'F', [0x7f, 9, 9, 9, 1]),
    (b'H', [0x7f, 8, 8, 8, 0x7f]),
    (b'I', [0, 0x41, 0x7f, 0x41, 0]),
    (b'K', [0x7f, 8, 0x14, 0x22, 0x41]),
    (b'L', [0x7f, 0x40, 0x40, 0x40, 0x40]),
    (b'N', [0x7f, 0x02, 0x04, 0x08, 0x7f]),
    (b'O', [0x3e, 0x41, 0x41, 0x41, 0x3e]),
    (b'P', [0x7f, 9, 9, 9, 6]),
    (b'R', [0x7f, 9, 0x19, 0x29, 0x46]),
    (b'S', [0x46, 0x49, 0x49, 0x49, 0x31]),
    (b'T', [1, 1, 0x7f, 1, 1]),
    (b'V', [0x1f, 0x20, 0x40, 0x20, 0x1f]),
    (b' ', [0; 5]),
    (b'-', [8, 8, 8, 8, 8]),
    (b'.', [0, 0x60, 0x60, 0, 0]),
    (b'%', [0x63, 0x13, 8, 0x64, 0x63]),
];

#[derive(Clone, Copy)]
struct Frame {
    bytes: [u8; 512],
}

impl Default for Frame {
    fn default() -> Self {
        Self { bytes: [0; 512] }
    }
}

impl Frame {
    fn pixel(&mut self, x: usize, y: usize) {
        if x < 128 && y < 32 {
            self.bytes[(y / 8) * 128 + x] |= 1 << (y % 8);
        }
    }
    fn glyph(&mut self, x: usize, y: usize, ch: u8) {
        let bits = FONT
            .iter()
            .find(|(c, _)| *c == ch)
            .map(|(_, b)| *b)
            .unwrap_or([0; 5]);
        for (dx, column) in bits.iter().enumerate() {
            for dy in 0..7 {
                if column & (1 << dy) != 0 {
                    self.pixel(x + dx, y + dy);
                }
            }
        }
    }
    fn text(&mut self, x: usize, y: usize, value: &str) {
        for (i, ch) in value.bytes().enumerate() {
            self.glyph(x + i * 6, y, ch);
        }
    }
    fn status(
        actual: Option<i32>,
        target: i32,
        valve: i32,
        battery: i32,
        mode: i32,
        error: bool,
    ) -> Self {
        let mut f = Self::default();
        if let Some(t) = actual {
            f.text(
                0,
                0,
                &format!(
                    "T {}{}.{}",
                    if t < 0 { "-" } else { "" },
                    t.abs() / 100,
                    (t.abs() / 10) % 10
                ),
            );
        } else {
            f.text(0, 0, "T --.-");
        }
        f.text(
            66,
            0,
            &format!("S {}.{}", target / 100, (target % 100) / 10),
        );
        if valve >= 0 {
            f.text(0, 9, &format!("V {}%", valve));
        } else {
            f.text(0, 9, "V --%");
        }
        if battery > 0 {
            f.text(
                66,
                9,
                &format!("B {}.{}", battery / 1000, (battery % 1000) / 100),
            );
        } else {
            f.text(66, 9, "B --.-");
        }
        f.text(0, 18, if mode == 0 { "OFF" } else { "HEAT" });
        if error {
            f.text(66, 18, "ERR");
        }
        f
    }
}

static mut READY: bool = false;
static mut FRAME: Frame = Frame { bytes: [0; 512] };

unsafe fn flush(frame: *const Frame) {
    if !display_hw_is_on() {
        return;
    }
    let set = [0x21, 0, 127, 0x22, 0, 3];
    let _ = display_hw_command(set.as_ptr(), set.len());
    let bytes = core::ptr::addr_of!((*frame).bytes).cast::<u8>();
    for page in 0..4 {
        let _ = display_hw_data(bytes.add(page * 128), 128);
    }
}

#[no_mangle]
pub unsafe extern "C" fn display_init() {
    READY = display_hw_init() == 0;
}
#[no_mangle]
pub unsafe extern "C" fn display_on() {
    if READY {
        display_hw_on();
    }
}
#[no_mangle]
pub unsafe extern "C" fn display_off() {
    if READY {
        display_hw_off();
    }
}
#[no_mangle]
pub unsafe extern "C" fn display_is_on() -> bool {
    READY && display_hw_is_on()
}
#[no_mangle]
pub unsafe extern "C" fn display_text(text: *const c_char, _bar: i32) {
    if !READY || text.is_null() {
        return;
    }
    let mut frame = Frame::default();
    let mut bytes = Vec::new();
    let mut p = text.cast::<u8>();
    while *p != 0 && bytes.len() < 20 {
        bytes.push((*p).to_ascii_uppercase());
        p = p.add(1);
    }
    frame.text(4, 12, core::str::from_utf8(&bytes).unwrap_or(" "));
    FRAME = frame;
    flush(core::ptr::addr_of!(FRAME));
}
#[no_mangle]
pub unsafe extern "C" fn display_show_status(
    actual: i32,
    setpoint: i32,
    position: i32,
    battery: i32,
    mode: i32,
    error: bool,
) {
    if !READY {
        return;
    }
    FRAME = Frame::status(
        (actual > -9000).then_some(actual),
        setpoint,
        position,
        battery,
        mode,
        error,
    );
    flush(core::ptr::addr_of!(FRAME));
}

#[cfg(test)]
mod tests {
    use super::Frame;
    #[test]
    fn status_layout_contains_data_for_temperature_target_valve_and_battery() {
        let f = Frame::status(Some(2050), 2100, 45, 4100, 4, false);
        assert!(f.bytes.iter().any(|b| *b != 0));
        assert_ne!(&f.bytes[0..128], &f.bytes[128..256]);
        assert_ne!(&f.bytes[128..256], &f.bytes[256..384]);
    }
    #[test]
    fn missing_temperature_and_valve_render_without_panicking() {
        let _ = Frame::status(None, 2100, -1, 0, 0, true);
    }
}
