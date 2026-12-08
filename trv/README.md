# DIY Matter TRV (ESP32-C6, Thread)

Battery powered radiator valve actuator for M30 x 1.5 valves: 3D printed body, round
56 mm PCB, Matter-over-Thread thermostat firmware (heating only, sleepy end device).
Size: 62 mm diameter, 98 mm from the valve seat.

**Status: no hardware has been built, printed, flashed, or tested.** The PCB passes
KiCad DRC with no electrical errors or unconnected nets, and the STLs render as closed
solids. The Rust workspace tests pass. CI builds the ESP32-C6 firmware image and checks
that it fits the OTA partitions. Check the list at the end before ordering parts.

![PCB](docs/pcb.png)
![Printed parts](docs/printed-parts.png)

## Contents

| Path | What |
|---|---|
| `mechanical/trv.scad` | parametric model of all six printed parts, plus an assembly view |
| `mechanical/stl/` | rendered parts in print orientation |
| `pcb/trv.kicad_pcb` | routed board (KiCad 7) |
| `pcb/gerber/` | Gerbers and drill files |
| `pcb/gen_pcb.py`, `route.py`, `autoroute.sh` | the board as code: parts, nets, placement, autorouting, GND stitching |
| `pcb/bom.csv`, `pcb/trv-pos.csv` | BOM and placement file |
| `docs/netlist.md` | every net with its pins (there is no .kicad_sch) |
| `firmware/` | ESP-IDF project |
| `BOM.md` | full parts list including mechanics |

## How it works

- **Drive:** N20 gear motor with an M4 threaded output shaft. A printed plunger with a
  captive M4 nut runs on the screw and pushes the valve pin. A nyloc nut and washer on the
  shaft bear against a bulkhead in the chassis, so the valve force goes into the chassis
  and not into the gearbox bearing.
- **End stops:** found by motor current (0.33 Ω shunt) and, if fitted, by the encoder
  standing still. The adaptation run finds the retracted stop and the closed valve, then
  works in the last 3 mm before closed.
- **Valve mount:** printed union nut on a separate flanged adapter that is held in the
  chassis by three radial M3 screws. Other valve types only need a new adapter and nut.
- **Power:** 3 x AA in series around the motor, P-FET reverse protection, HT7833 LDO. The
  display and the encoder are only powered while in use.
- **UI:** 8x8 LED matrix behind the thin shell front, three touch keys (copper tape behind
  the front, one TTP223 each). The ESP32-C6 has no touch peripheral, hence the TTP223s.
- **Matter:** Thermostat device type (heating feature) plus a Power Source endpoint.
  Exposed: local temperature, heating setpoint, system mode Off/Heat, PI heating demand
  (valve opening), running state, local temperature calibration, battery voltage, percent,
  charge level.

## Pin map

| GPIO | Function | GPIO | Function |
|---|---|---|---|
| 0, 1 | encoder A, B | 10, 11 | L9110S IA, IB |
| 2 | VBAT / 2 (ADC) | 16, 17 | UART TX, RX (J2) |
| 3 | motor current (ADC) | 18, 19, 20 | MAX7219 CLK, DIN, CS |
| 4, 5, 6 | touch minus, plus, mode | 21 | display rail enable |
| 7 | encoder supply | 22, 23 | SDA, SCL (SHT31) |
| 8, 9 | strap pull-ups, 9 = BOOT on J2 | | |

## Connectors (wire pads, 2.54 mm; names are printed on the back)

| Ref | Pins, 1 first |
|---|---|
| J1, J6 | BAT+, BAT- |
| J2 PROG | GND, 3V3, TX, RX, EN, IO9 |
| J3 SHT31 | GND, 3V3, SDA, SCL |
| J4 DISPLAY | VCC, DIN, CS, CLK, GND (not the module's own pin order) |
| J5 MOTOR | GND, EV (encoder supply), A, B, M+, M- |
| TP1, TP2, TP3 | touch minus, plus, mode electrodes |

## Build

1. **Print** the six parts as listed in `BOM.md`. Check the nut on a real valve first; if
   it is tight, raise `thread_clear` in `trv.scad` and re-render (`mechanical/render.sh`).
   Measure your display module and contact plates and set `disp_w`, `disp_t`, `contact_w`.
2. **Solder the PCB.** All parts are on one side; that side faces the batteries. The pad
   under the ESP32 module is optional, pins 1 and 28 carry ground.
3. **Motor:** cut the M4 shaft to 21 mm from the gearbox face. Push the motor into the
   chassis from the front, shaft through the bulkhead. From the rear put on the washer and
   the nyloc nut (7 mm socket) until there is about 0.1 mm of axial play, add threadlocker.
4. **Plunger:** slide the plain M4 nut into the plunger, hold the plunger in the guide with
   its ribs in the grooves and run the motor from a 3 V source until it is drawn in fully.
5. **Adapter:** slip the union nut over the adapter from its plain end, push the adapter
   into the chassis socket and fix it with the three radial M3 screws.
6. **Batteries:** slide the contacts into the slots from outside (number the bays going
   round, the start is arbitrary). Series order: bay 1 plus
   at the front, bay 2 plus at the rear, bay 3 plus at the front. Link bay 1 minus to bay 2
   plus at the rear, bay 2 minus to bay 3 plus at the front, and bring bay 3 minus forward
   through a wire channel. BAT+ is bay 1 plus.
7. **Front:** stick three copper tape pads into the shallow seats on the bezel (left
   minus, right plus, top mode), fold each tail through its slot and solder a wire to it.
   Put the SHT31 into its pocket, the display into the frame with foam behind it, wire
   everything to the PCB, then screw bezel and PCB to the chassis with the two M3 x 25.
8. **Shell:** align the three slots with the chassis lugs and choose the entry
   position that places the USB-C opening over the PCB connector after locking.
   Push the shell on, then turn it 25 degrees counter-clockwise (seen from the
   front) past the detent. The lugs are symmetric, so only one of the three entry
   positions aligns the opening with the connector. Leave about 20 mm of straight
   clearance outside the shell for the plug and cable strain relief. The connector
   clears the original chassis, so no chassis pocket is needed. The USB-C port is
   the native USB data port. Its VBUS pin only feeds the ESD protector. It does not
   power the device or charge the batteries. Keep the batteries installed or power
   the board through J2 while flashing.

## Firmware

Needs ESP-IDF v5.5.5, nightly Rust `nightly-2026-09-10` with `rust-src`, and
`ldproxy`. The Rust application uses rs-matter for Matter and ESP-IDF through
`esp-idf-sys`, with `rs-matter-espidf` pinned in the app manifest. The board and
sensor drivers use the ESP-IDF C APIs. Run these commands from `trv/` after you
install ESP-IDF and set `IDF_PATH`.

```sh
source "$IDF_PATH/export.sh"
rustup toolchain install nightly-2026-09-10 --component rust-src --component rustfmt
cargo +nightly-2026-09-10 install ldproxy --locked
cargo +nightly-2026-09-10 install espflash --locked
cd ..
cargo +nightly-2026-09-10 build -Zbuild-std=std,panic_abort --locked --release \
  --target riscv32imac-esp-espidf -p trv-firmware --bin trv-firmware \
  --features espidf-app
cargo +nightly-2026-09-10 run -Zbuild-std=std,panic_abort --locked --release \
  --target riscv32imac-esp-espidf -p trv-firmware --bin trv-firmware \
  --features espidf-app
```

The app uses rs-matter's test passcode `20202021`, discriminator `3840`, and test
device attestation credentials. Use these credentials for development only. Replace
them with production credentials before distributing a device.

**First start:** the display shows `PA` (not paired), the plunger retracts, then `In`.
Screw the unit onto the valve and tap MODE: it runs the adaptation (`Ad`). `E2` means the
valve pin was not found. Pair it over BLE with your Matter controller; it then joins the
Thread network.

**Keys:** the first touch only wakes the display. Plus and minus change the setpoint in
0.5 K steps, MODE toggles Heat and Off (`--`), holding MODE for 8 s retracts the plunger
and does a factory reset (`rS`). The bottom row of the display is the valve opening.

**Tunables:** edit `firmware/components/trv_board/board.h` for motor and board settings, including the encoder, gear ratio, stall current, stroke, and display rotation. Edit the constants at the top of `firmware/rust/app/src/lib.rs` for PI gains, setpoint limits, battery thresholds, frost protection, and sample periods.

Run the host tests with `cargo test --workspace --locked`. They cover the shared control policy, motor protections, display rendering, and SHT31 decoding.

## Check these before spending money

1. **MAX7219 on the battery rail.** The chip is specified for 4.0 V and above and for
   3.5 V logic-high. Here it gets 3.3 to 4.8 V and 3.3 V logic. This usually works but is
   outside the datasheet. Try it on your test jig at 3.5 V first. If it misbehaves, the
   clean fix is a different driver (for example IS31FL3731, good down to 2.7 V).
2. **Pinouts from memory:** HT7833 (1 GND, 2 VIN, 3 VOUT), L9110S (1 OA, 2 and 3 VCC,
   4 OB, 5 and 8 GND, 6 IA, 7 IB), TTP223-BA6 (1 Q, 2 VSS, 3 I, 5 VDD) and AO3401A/2N7002
   (1 G, 2 S, 3 D). Compare with the datasheets of the exact parts you buy. The ESP32
   module footprint and pinout come from Espressif's own KiCad library.
3. **Antenna:** the module antenna sits at the top edge of the PCB, with printed plastic
   behind it and AA cells a few millimetres away on either side. Range will be reduced compared to a
   dev kit. If it is not enough, the ESP32-C6-WROOM-1U with a small external antenna fits
   the same footprint.
4. **Temperature reading:** the sensor sits 9 cm from a hot valve inside a closed shell.
   Expect it to read high. Use the Matter LocalTemperatureCalibration attribute or keep
   driving the setpoint from a room sensor in Home Assistant.
5. **Motor:** N20 with M4 shaft and encoder in one is a rarer variant. Without encoder set
   `TRV_HAS_ENCODER 0`; positioning is then by run time and less repeatable.
   `TRV_STALL_MA` must be tuned on the real motor.
6. **Noise and battery life** are unmeasured.
7. **Autorouted board:** electrically complete, not pretty. All traces are 0.3 mm
   including power; fine for the currents here, but worth a manual pass if you care.
