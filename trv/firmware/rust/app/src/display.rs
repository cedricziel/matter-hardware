extern "C" {
    fn display_hw_init() -> i32;
    fn display_hw_get_config(rotation: *mut i32, intensity: *mut i32);
    fn display_hw_pm_acquire();
    fn display_hw_pm_release();
    fn display_hw_enable_rail();
    fn display_hw_disable_rail();
    fn display_hw_delay_ms(ms: u32);
    fn display_hw_send(reg: u8, value: u8);
}

const FONT: &[(u8, [u8; 5])] = &[
    (b'0', [7, 5, 5, 5, 7]),
    (b'1', [2, 6, 2, 2, 7]),
    (b'2', [7, 1, 7, 4, 7]),
    (b'3', [7, 1, 7, 1, 7]),
    (b'4', [5, 5, 7, 1, 1]),
    (b'5', [7, 4, 7, 1, 7]),
    (b'6', [7, 4, 7, 5, 7]),
    (b'7', [7, 1, 2, 2, 2]),
    (b'8', [7, 5, 7, 5, 7]),
    (b'9', [7, 5, 7, 1, 7]),
    (b'-', [0, 0, 7, 0, 0]),
    (b' ', [0, 0, 0, 0, 0]),
    (b'P', [7, 5, 7, 4, 4]),
    (b'A', [7, 5, 7, 5, 5]),
    (b'E', [7, 4, 7, 4, 7]),
    (b'L', [4, 4, 4, 4, 7]),
    (b'o', [0, 0, 7, 5, 7]),
    (b'F', [7, 4, 7, 4, 4]),
    (b'r', [0, 0, 7, 4, 4]),
    (b'S', [7, 4, 7, 1, 7]),
    (b'I', [7, 2, 2, 2, 7]),
    (b'b', [4, 4, 7, 5, 7]),
    (b'n', [0, 0, 7, 5, 5]),
    (b'C', [7, 4, 4, 4, 7]),
    (b'd', [1, 1, 7, 5, 7]),
];

#[derive(Clone, Copy, Default)]
struct Framebuffer {
    rows: [u8; 8],
}

impl Framebuffer {
    fn clear(&mut self) {
        self.rows = [0; 8];
    }

    fn put_glyph(&mut self, character: u8, column: i32) {
        if let Some((_, rows)) = FONT.iter().find(|(glyph, _)| *glyph == character) {
            for (row, glyph_row) in rows.iter().enumerate() {
                self.rows[1 + row] |= glyph_row.wrapping_shl((5 - column) as u32);
            }
        }
    }

    fn put_bar(&mut self, bar: i32) {
        for column in 0..bar.clamp(0, 8) {
            self.rows[7] |= 0x80 >> column;
        }
    }

    fn render_text(&mut self, chars: [u8; 2], bar: i32) {
        self.clear();
        self.put_glyph(chars[0], 0);
        self.put_glyph(chars[1], 4);
        self.put_bar(bar);
    }

    fn render_number(&mut self, mut value: i32, half: bool, bar: i32) {
        self.clear();
        if value > 99 {
            value = 99;
        }
        if value >= 10 {
            self.put_glyph(b'0' + (value / 10) as u8, 0);
        }
        self.put_glyph((b'0' as i32 + value % 10) as u8, 4);
        if half {
            self.rows[5] |= 0x01;
        }
        self.put_bar(bar);
    }

    fn rotated_row(&self, row: i32, rotation: i32) -> u8 {
        let mut output = 0;
        for column in 0..8 {
            let (mut source_row, mut source_column) = (row, column);
            for _ in 0..rotation.max(0) {
                (source_row, source_column) = (7 - source_column, source_row);
            }
            if self.rows[source_row as usize] & (0x80 >> source_column) != 0 {
                output |= 0x80 >> column;
            }
        }
        output
    }
}

struct DisplayState {
    framebuffer: Framebuffer,
    on: bool,
    rotation: i32,
    intensity: i32,
}

static mut STATE: DisplayState = DisplayState {
    framebuffer: Framebuffer { rows: [0; 8] },
    on: false,
    rotation: 0,
    intensity: 0,
};

unsafe fn send(register: u8, value: u8) {
    display_hw_send(register, value);
}

#[no_mangle]
/// Configures the display GPIO and loads rotation and intensity from board.h.
pub unsafe extern "C" fn display_init() {
    let _ = display_hw_init();
    let state = &mut *core::ptr::addr_of_mut!(STATE);
    display_hw_get_config(&mut state.rotation, &mut state.intensity);
    state.framebuffer.clear();
    state.on = false;
}

#[no_mangle]
/// Powers the display rail, initializes the MAX7219, and flushes the current framebuffer.
pub unsafe extern "C" fn display_on() {
    let state = &mut *core::ptr::addr_of_mut!(STATE);
    if state.on {
        return;
    }
    display_hw_pm_acquire();
    display_hw_enable_rail();
    display_hw_delay_ms(30);
    send(0x0F, 0x00);
    send(0x09, 0x00);
    send(0x0B, 0x07);
    send(0x0A, state.intensity as u8);
    for row in 1..=8 {
        send(row, 0);
    }
    send(0x0C, 0x01);
    state.on = true;
}

#[no_mangle]
/// Shuts down the MAX7219 and powers off its rail.
pub unsafe extern "C" fn display_off() {
    let state = &mut *core::ptr::addr_of_mut!(STATE);
    if !state.on {
        return;
    }
    send(0x0C, 0x00);
    display_hw_disable_rail();
    state.on = false;
    display_hw_pm_release();
}

#[no_mangle]
pub unsafe extern "C" fn display_is_on() -> bool {
    (*core::ptr::addr_of!(STATE)).on
}

#[no_mangle]
pub unsafe extern "C" fn display_clear() {
    (*core::ptr::addr_of_mut!(STATE)).framebuffer.clear();
}

#[no_mangle]
pub unsafe extern "C" fn display_text(two_chars: *const core::ffi::c_char, bar: i32) {
    let chars = [*two_chars as u8, *two_chars.add(1) as u8];
    (*core::ptr::addr_of_mut!(STATE))
        .framebuffer
        .render_text(chars, bar);
    display_flush();
}

#[no_mangle]
pub unsafe extern "C" fn display_number(value: i32, half: bool, bar: i32) {
    (*core::ptr::addr_of_mut!(STATE))
        .framebuffer
        .render_number(value, half, bar);
    display_flush();
}

#[no_mangle]
pub unsafe extern "C" fn display_flush() {
    let state = &mut *core::ptr::addr_of_mut!(STATE);
    if !state.on {
        return;
    }
    for row in 0..8 {
        send(
            1 + row as u8,
            state.framebuffer.rotated_row(row, state.rotation),
        );
    }
}

#[cfg(test)]
mod tests {
    use super::Framebuffer;

    #[test]
    fn glyph_and_bar_render_at_expected_columns() {
        let mut framebuffer = Framebuffer::default();
        framebuffer.render_text(*b"1E", 3);
        assert_eq!(framebuffer.rows[1], 0x40 | 0x0e);
        assert_eq!(framebuffer.rows[2], 0xc0 | 0x08);
        assert_eq!(framebuffer.rows[7], 0xe0);
    }

    #[test]
    fn numeric_half_marker_and_rotation_are_preserved() {
        let mut framebuffer = Framebuffer::default();
        framebuffer.render_number(5, true, 0);
        assert_eq!(framebuffer.rows[5] & 0x01, 0x01);
        framebuffer.clear();
        framebuffer.rows[0] = 0x80;
        assert_eq!(framebuffer.rotated_row(0, 1), 0x01);
        assert_eq!(framebuffer.rotated_row(0, 0), 0x80);
    }
}
