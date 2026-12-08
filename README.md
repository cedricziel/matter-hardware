# matter-hardware

DIY Matter devices: printed parts, PCBs, and firmware.

| Device | What | Status |
|---|---|---|
| [trv](trv/) | Battery powered radiator valve actuator (ESP32-C6, Matter over Thread, M30 x 1.5) | hardware not built or tested yet |

## Firmware architecture

The Rust application in `trv/firmware/rust/app` owns the control task, local UI,
event loop, regulator, and valve implementation. The C++ application provides
the Matter and FreeRTOS boundary. The device-independent `firmware-base` crate in
`crates/firmware-base` contains battery conversions and the PI controller.

Run the workspace tests with:

```sh
cargo test --workspace --locked
```

See the [TRV firmware instructions](trv/README.md#firmware) to build the device.

## License

Apache License 2.0, see [LICENSE](LICENSE). The ESP32-C6 footprint in `trv/pcb/lib` comes from Espressif's KiCad library.
