# DIY Matter TRV (ESP32-C6, Thread)

Battery powered radiator valve actuator for M30 x 1.5 valves: 3D printed body, round
56 mm PCB, Matter-over-Thread thermostat firmware (heating only, sleepy end device).
Size: 62 mm diameter, 98 mm from the valve seat.

**Prototype v0.2.** Use the two-button firmware, OLED board, bezel and shell together.
The original nut, chassis, adapter and plunger still fit the CAD model. The assembled
device has not been tested on hardware. Check the items at the end before ordering.

The [parts list](BOM.md) includes the off-board parts that a PCB assembly service
will leave for you to wire. Use the [assembly exporter](pcb/ASSEMBLY.md) with this
revision's Gerbers. The earlier touch-board quote and placement files are incompatible.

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
- **Power:** three alkaline AA cells in series, reverse polarity protection and an
  HT7833 regulator. The encoder receives power during motion. The OLED stays on
  the 3.3 V rail and receives a display-off command when idle.
- **Controls:** two normally open switches in the bezel. The 128 × 32 SSD1306 OLED
  (0x3C) and SHT31 (0x44) share a 3.3 V I²C bus.
- **Matter:** heating thermostat with Off and Heat modes, local temperature and
  calibration, heating setpoint, PI demand and running state. The device also
  reports valve position and battery status. Heating demand and measured valve
  position can differ during a move.

## Pin map

| GPIO | Function | GPIO | Function |
|---|---|---|---|
| 0, 1 | encoder A, B | 10, 11 | L9110S IA, IB |
| 2 | VBAT / 2 (ADC) | 16, 17 | UART TX, RX (J2) |
| 3 | motor current (ADC) | | |
| 4, 5 | minus, plus (active low) | 22, 23 | SDA, SCL (OLED and SHT31) |
| 7 | encoder supply | 12, 13 | USB D−, D+ |
| 8, 9 | strap pull-ups, 9 = BOOT on J2 | | |

## Connectors (wire pads, 2.54 mm; names are printed on the back)

| Ref | Pins, 1 first |
|---|---|
| J1, J6 | BAT+, BAT- |
| J2 PROG | GND, 3V3, TX, RX, EN, IO9 |
| J3 SHT31 | GND, 3V3, SDA, SCL |
| J4 OLED | GND, 3V3, SCL, SDA |
| J5 MOTOR | GND, EV (encoder supply), A, B, M+, M- |
| J7 USB-C | data only, no battery charging or board power |
| J8 BUTTONS | minus input, common GND, plus input |

**J3 and J4 reverse the last two pins.** Match signal names on each breakout.
Check that the I²C pull-ups go to 3.3 V. Leave R6 and R7 empty when the modules
provide adequate pull-ups. Otherwise fit one 4.7 kΩ resistor per line. Keep the
display harness short and away from the motor wires.

## Build

1. **Print** the six parts as listed in `BOM.md`. Check the nut on a real valve first; if
   it is tight, raise `thread_clear` in `trv.scad` and re-render (`mechanical/render.sh`).
   Measure your display module and contact plates. Adjust `oled_w`, `oled_h`,
   `oled_t` and `contact_w` in the OpenSCAD model before rendering. If your
   chassis and nut are already printed, keep them. Replace just the shell and
   bezel when upgrading from the previous front panel.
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
7. **Front.** Remove tall headers and solder flexible wires directly to the OLED
   and SHT31. Seat the OLED from the rear of the bezel with the glass facing
   the window. Secure the board edges with electronics-safe tape, leaving the
   active area and sensor vents clear. Insert each switch from the front,
   feeding its four legs through the bezel before soldering. Test with a meter
   and use two legs that connect only when pressed. Join one leg of each
   switch to J8 pin 2. Connect the other legs to
   pin 1 (left, minus) and pin 3 (right, plus) as seen from the front. Fit the
   SHT31 in its vented pocket. Route the wires clear of the screw posts and
   shell slots. Secure the bezel and board with the two M3 × 25 screws.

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

This revision uses the **ESP32-C6-WROOM-1-N8** (8 MB, JLCPCB C5366877).
Check U1 on the assembly order. The earlier N4 has the same footprint but only
4 MB of flash. For an N4 board use the [matching N4 revision](https://github.com/cedricziel/matter-hardware/tree/d50a220/trv)
including its partition table and bootloader.

The N8 stores the partition table at `0xC000`. The two 3.875 MiB application
slots start at `0x20000` and `0x400000`. Factory data starts at `0x7E0000`.
Use USB-C for initial flashing and updates. The slots reserve space for future
wireless updates. The firmware does not yet implement a Matter OTA requestor.

Needs ESP-IDF v5.5.5, nightly Rust `nightly-2026-09-10` with `rust-src`, and
`ldproxy`. The Rust application uses rs-matter for Matter and ESP-IDF through
`esp-idf-sys`, with `rs-matter-espidf` pinned in the app manifest. The board and
sensor drivers use the ESP-IDF C APIs. Run these commands from `trv/` after you
install ESP-IDF and set `IDF_PATH`. The flash runner needs Python 3 and uses
the bootloader and partition table generated alongside the firmware ELF.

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

**First start.** Wait for retraction, then mount the unit on the valve. Press
and release both buttons together to start adaptation. Pair over BLE using a
Matter controller with access to a Thread border router.

**Display.** T is the calibrated room temperature and S is the target, both in
°C. V is the valve position in percent and B is the battery voltage. A dash
indicates an unavailable reading. The screen sleeps after six seconds of
inactivity following a button action.

**Buttons.** Pressing either button wakes the display. In Heat mode, releasing
minus or plus adjusts the setpoint by 0.5 °C. With the valve adapted,
press and release both together to toggle Heat and Off. For a factory reset, hold
both for eight seconds until retraction starts. Keep holding through retraction
and the one-second pause that follows. The reset clears pairing.
Use this only when you intend to recommission the device.

**Tunables.** Set encoder, gear ratio, stall current and stroke in
`firmware/components/trv_board/board.h`. PI gains, limits, battery thresholds,
frost protection and sample periods live in `firmware/rust/app/src/lib.rs`.

Run the host tests with `cargo test --workspace --locked`. They cover the shared control policy, motor protections, button gestures, display rendering, and SHT31 decoding.

## Check these before spending money

1. **Supply under load.** C3 is a 22 µF ceramic capacitor on 3V3. It replaces
   220 µF of nominal bulk capacitance. Check the voltage at U1 during radio
   traffic, display wake and motor startup with fresh and partly used batteries.
   Check for brownouts and excessive regulator temperature. Ceramic capacitance
   falls with DC bias. The 500 mA regulator rating alone does not establish
   that the rail is stable under simultaneous loads.
2. **Front panel.** Check polarity and continuity before powering up. Verify that
   both devices acknowledge their I²C addresses and the temperature reading
   remains valid with the OLED asleep. With the shell locked, confirm both
   switches release freely. Measure standby current with the actual modules.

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
