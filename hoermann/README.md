# Hörmann HCP2 garage door adapter

**Concept only.** No hardware or firmware has been built or tested. The opener
is probably a ProMatic 4. Confirm the model on the nameplate before choosing parts.

The proposed adapter replaces both the HAP 1-HCP and HmIP-MOD-HO. It connects
directly to the HCP2 bus and exposes the opener to Home Assistant over Matter
over Thread. Operation should require neither Wi-Fi nor a cloud service.

The target controls are open, close, stop, ventilation and light. Home Assistant
should report door position, motion and faults. Secure OTA updates are a goal.

## Bench tests before installation

- Verify that ESP-Matter and Home Assistant both support the required Matter
  1.5 Closure features. Check which controls and states Home Assistant exposes.
  The proposed stack uses ESP-IDF, ESP-Matter and OpenThread with BLE commissioning
  and a QR code.
- Check Thread coverage at the opener. Test startup, restart and OTA recovery
  on the bench, including the opener's bus scan at startup.
- Plan an independent way into the garage before testing with the opener.
  A bus interruption or MCU restart may disable even the handheld remotes
  until the opener is power-cycled. Verify recovery with access secured.
  **Do not hot-plug the bus.**

## HCP2 assumptions to verify

The starting point is UAP1 emulation as a Modbus RTU server at 57,600 baud
with 8E1 framing. See the [ESPHome Hörmann HCP reference](https://esphome.io/components/cover/hoermann_hcp/).

The proposed RJ12 assignment is unverified on this opener. Confirm connector
orientation, pin numbering, voltages, available current and protection
requirements before connecting the prototype.

| RJ12 pins | Assumed signal |
|---|---|
| 1, 2 | GND |
| 3 | B− |
| 4 | A+ |
| 5, 6 | Approximately +25 V |

## Prototype parts

The preliminary estimate is about €23.

| Part | Purpose |
|---|---|
| Seeed XIAO ESP32-C6 | Thread and BLE |
| MAX3485, 3.3 V | RS-485 interface with direction control |
| LM2596S buck converter | Approximately 25 V to 5 V |
| RJ12 6P6C cable and breakout | HCP2 connection |
| 120 Ω resistor | Only if the bus needs termination at the adapter |
| 50 × 70 mm perfboard | First prototype before considering a KiCad PCB |

The proposed printed PETG enclosure measures roughly 80 × 55 × 25 mm.
Check board fit, RJ12 and USB-C access, M3 fasteners, mounting tabs and
antenna clearance before printing.
