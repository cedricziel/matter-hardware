# matter-hardware

DIY Matter devices: printed parts, PCBs, and firmware.

| Device | What | Status |
|---|---|---|
| [trv](trv/) | Battery powered radiator valve actuator (ESP32-C6, Matter over Thread, M30 x 1.5) | hardware not built or tested yet |
| [hoermann](hoermann/) | Hörmann HCP2 garage door adapter (ESP32-C6, Matter over Thread) | concept only, unbuilt and untested |

## Firmware architecture

The Rust application in `trv/firmware/rust/app` uses rs-matter for Matter and
owns the control task, local UI, regulator, and valve implementation. C code
provides ESP-IDF hardware adapters. The device-independent `firmware-base` crate
in `crates/firmware-base` contains battery conversions and the PI controller.

Run the workspace tests with:

```sh
cargo test --workspace --locked
```

See the [TRV firmware instructions](trv/README.md#firmware) to build the device.

## License

Apache License 2.0, see [LICENSE](LICENSE). The ESP32-C6 footprint in `trv/pcb/lib` comes from Espressif's KiCad library.
