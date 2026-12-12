# Netlist (generated from pcb/gen_pcb.py)

There is no .kicad_sch; this table and gen_pcb.py are the schematic.

| Net | Pins |
|---|---|
| +3V3 | C2.1, C3.1, C4.1, C12.1, C13.1, C14.1, J2.2, J3.2, R3.1, R4.1, R5.1, R6.1, R7.1, U1.2, U2.3, U4.5, U5.5, U6.5 |
| DISP_CLK | J4.4, U1.16 |
| DISP_CS | J4.3, U1.18 |
| DISP_DIN | J4.2, U1.17 |
| DISP_EN | Q2.1, R9.1, U1.19 |
| DISP_GATE | Q1.1, Q2.3, R8.2 |
| EN | C8.1, J2.5, R3.2, U1.3 |
| ENC_A | J5.3, U1.8 |
| ENC_B | J5.4, U1.9 |
| ENC_PWR | J5.2, U1.7 |
| GND | C1.2, C2.2, C3.2, C4.2, C5.2, C7.2, C8.2, C9.2, C10.2, C11.2, C12.2, C13.2, C14.2, C15.2, C16.2, C17.2, J2.1, J3.1, J4.5, J5.1, J6.1, J7.A1, J7.A12, J7.B1, J7.B12, J7.S1, J7.S1, J7.S1, J7.S1, Q2.2, Q3.1, R2.2, R9.2, R10.2, R11.2, R12.2, R14.2, R15.2, U1.1, U1.28, U1.29, U1.29, U1.29, U1.29, U1.29, U1.29, U1.29, U1.29, U1.29, U2.1, U4.2, U5.2, U6.2, U7.2 |
| IO8 | R4.2, U1.10 |
| IO9 | J2.6, R5.2, U1.15 |
| ISENSE | C11.1, R13.2, U1.26 |
| MGND | R12.1, R13.1, U3.5, U3.8 |
| MOT_A | J5.5, U3.1 |
| MOT_B | J5.6, U3.4 |
| MOT_IA | R10.1, U1.11, U3.6 |
| MOT_IB | R11.1, U1.12, U3.7 |
| RXD | J2.4, U1.24 |
| SCL | J3.4, R7.2, U1.21 |
| SDA | J3.3, R6.2, U1.20 |
| TS_MINUS | C15.1, TP1.1, U4.3 |
| TS_MODE | C17.1, TP3.1, U6.3 |
| TS_PLUS | C16.1, TP2.1, U5.3 |
| TXD | J2.3, U1.25 |
| T_MINUS | U1.4, U4.1 |
| T_MODE | U1.6, U6.1 |
| T_PLUS | U1.5, U5.1 |
| USB_CC1 | J7.A5, R14.1 |
| USB_CC2 | J7.B5, R15.1 |
| USB_DM_CONN | J7.A7, J7.B7, U7.3 |
| USB_DM_MCU | U1.13, U7.4 |
| USB_DP_CONN | J7.A6, J7.B6, U7.1 |
| USB_DP_MCU | U1.14, U7.6 |
| USB_VBUS | J7.A4, J7.A9, J7.B4, J7.B9, U7.5 |
| VBAT | C1.1, C5.1, C10.1, Q1.2, Q3.2, R1.1, R8.1, U2.2, U3.2, U3.3 |
| VBAT_RAW | J1.1, Q3.3 |
| VBAT_SENSE | C7.1, R1.2, R2.1, U1.27 |
| VDISP | C9.1, J4.1, Q1.3 |

## Clearance and fabrication limits

| Check | Configured design limit | Measured routed minimum / sweep result |
|---|---:|---:|
| Copper-to-copper clearance | 0.20 mm default, 0.10 mm for USB nets | 0.1019 mm |
| Copper-to-drilled-hole clearance | 0.20 mm | 0.2005 mm |
| Minimum via copper diameter | 0.45 mm | DRC rule |
| Minimum plated through-hole drill | 0.30 mm | DRC rule |
| USB track width | 0.10 mm minimum | 0.10 mm |
| USB via | 0.50 mm diameter, 0.30 mm drill | 0.50 mm diameter, 0.30 mm drill |

The clearance results come from a routed-board sweep at the stated thresholds. A numeric
minimum is shown only when the sweep reported an actual clearance violation. Track and
via dimensions are measured from routed USB nets. The normal project DRC error gate and
connectivity check passed before these notes were updated.

These values are KiCad design constraints and routed-board measurements. They are not
fabricator capability limits. The repository does not name a PCB fabricator or record
a capability quote. Confirm that the selected fabricator supports the design limits
before ordering.
