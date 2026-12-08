extern "C" {
    fn sht31_hw_init() -> i32;
    fn sht31_hw_write(data: *const u8, len: usize) -> i32;
    fn sht31_hw_read(data: *mut u8, len: usize) -> i32;
    fn sht31_hw_crc_error() -> i32;
    fn sht31_hw_invalid_arg_error() -> i32;
    fn sht31_hw_delay_ms(ms: u32);
}

const MEASURE_HIGH_REPEATABILITY: [u8; 2] = [0x24, 0x00];

fn crc8(bytes: &[u8]) -> u8 {
    let mut crc = 0xff;
    for &byte in bytes {
        crc ^= byte;
        for _ in 0..8 {
            crc = if crc & 0x80 != 0 {
                (crc << 1) ^ 0x31
            } else {
                crc << 1
            };
        }
    }
    crc
}

fn decode(data: [u8; 6]) -> Option<(f32, f32)> {
    if crc8(&data[0..2]) != data[2] || crc8(&data[3..5]) != data[5] {
        return None;
    }
    let raw_temperature = u16::from_be_bytes([data[0], data[1]]);
    let raw_humidity = u16::from_be_bytes([data[3], data[4]]);
    let temperature_c = -45.0 + 175.0 * raw_temperature as f32 / 65_535.0;
    let relative_humidity = 100.0 * raw_humidity as f32 / 65_535.0;
    Some((temperature_c, relative_humidity))
}

#[no_mangle]
/// Initializes the SHT31 I2C bus and probes the sensor.
pub unsafe extern "C" fn sht31_init() -> i32 {
    sht31_hw_init()
}

#[no_mangle]
/// Reads temperature and optional relative humidity; returns an ESP-IDF error code.
pub unsafe extern "C" fn sht31_read(temp_c: *mut f32, humidity: *mut f32) -> i32 {
    if temp_c.is_null() {
        return sht31_hw_invalid_arg_error();
    }
    let write_result = sht31_hw_write(
        MEASURE_HIGH_REPEATABILITY.as_ptr(),
        MEASURE_HIGH_REPEATABILITY.len(),
    );
    if write_result != 0 {
        return write_result;
    }
    sht31_hw_delay_ms(20);
    let mut data = [0u8; 6];
    let read_result = sht31_hw_read(data.as_mut_ptr(), data.len());
    if read_result != 0 {
        return read_result;
    }
    let Some((temperature, relative_humidity)) = decode(data) else {
        return sht31_hw_crc_error();
    };
    *temp_c = temperature;
    if !humidity.is_null() {
        *humidity = relative_humidity;
    }
    0
}

#[cfg(test)]
mod tests {
    use super::{crc8, decode};

    #[test]
    fn sht31_crc_matches_known_word() {
        assert_eq!(crc8(&[0xbe, 0xef]), 0x92);
    }

    #[test]
    fn decoded_words_produce_temperature_and_humidity() {
        let result = decode([0x66, 0x66, 0x93, 0x80, 0x00, 0xa2]).unwrap();
        assert!((result.0 - 25.0).abs() < 0.01);
        assert!((result.1 - 50.000_76).abs() < 0.01);
        assert!(decode([0x66, 0x66, 0, 0x80, 0x00, 0xa2]).is_none());
    }
}
