# Parts list

## Electronics on the PCB (see pcb/bom.csv for references)

| Qty | Part | Package | Note |
|---|---|---|---|
| 1 | ESP32-C6-WROOM-1-N4 | module | PCB antenna version |
| 1 | HT7833 | SOT-89 | 3.3 V LDO, 500 mA, about 4 µA quiescent |
| 1 | L9110S | SOP-8 | motor H-bridge |
| 1 | HRO TYPE-C-31-M-12 | USB-C receptacle | data-only update port J7 |
| 1 | USBLC6-2SC6 | SOT-23-6 | USB data and VBUS ESD protection |
| 2 | 5.1 kΩ | 0805 | USB-C CC pull-downs R14 and R15 |
| 3 | TTP223-BA6 | SOT-23-6 | capacitive touch, one per key |
| 2 | AO3401A | SOT-23 | reverse polarity protection, display rail switch |
| 1 | 2N7002 | SOT-23 | level shift for the display switch |
| 1 | 220 µF 6.3 V tantalum | case D (7343) | 3.3 V bulk |
| 1 | 22 µF 10 V X5R | 1206 | motor supply |
| 2 | 10 µF 10 V X5R | 0805 | LDO in/out |
| 2 | 1 µF | 0805 | EN delay, display rail |
| 7 | 100 nF | 0805 | decoupling, filters |
| 3 | 0 to 47 pF (start empty) | 0805 | touch sensitivity, only if keys are too sensitive |
| 4 | 10 kΩ | 0805 | |
| 4 | 100 kΩ | 0805 | |
| 2 | 1 MΩ | 0805 | battery divider |
| 2 | 4.7 kΩ (optional) | 0805 | I2C pull-ups, only if the SHT31 breakout has none |
| 1 | 0.33 Ω 1 % | 1206 | motor current shunt |
| 1 | PCB, 56 mm round, 2 layers, 1.6 mm | | Gerbers in pcb/gerber |

## Off-board electronics

| Qty | Part | Note |
|---|---|---|
| 1 | MAX7219 8x8 LED matrix module, 32 x 32 mm (FC-16 single) | remove the pin headers |
| 1 | SHT31 breakout, max 14 x 11 mm board | e.g. GY-SHT31-D |
| 1 | N20 gear motor 6 V, about 1:150, M4 threaded shaft (M4 x 25 or longer, cut to 21 mm) | ideally with hall encoder |
| 3 | AA spring contact (negative) | stamped slide-in type, about 10 mm wide |
| 3 | AA plate contact (positive) | same type |
| 3 | AA alkaline cells | NiMH is too low in voltage for this design |
| 1 | Copper tape, about 10 mm wide | three touch electrodes |
| 1 | USB-UART adapter, 3.3 V | flashing and logs via J2 |
| | Stranded wire AWG 28-30, 2 mm foam tape | |

## Hardware

| Qty | Part | Use |
|---|---|---|
| 1 | M4 nyloc nut + M4 washer | thrust collar on the lead screw |
| 1 | M4 nut (plain, 7 mm AF, 3.2 mm thick) | inside the plunger |
| 3 | M3 x 16 self-tapping (or M3 x 16 machine screw cut into the plastic) | chassis to valve adapter, radial |
| 2 | M3 x 25 self-tapping | bezel + PCB to chassis |
| | Threadlocker, a little grease for the lead screw | |

## Printed parts (mechanical/stl)

| Part | Material | Notes |
|---|---|---|
| chassis | PETG | rear face down, no supports |
| adapter | PETG | flange down, 100 % infill |
| nut | PETG | lip down, 100 % infill, 0.12 to 0.16 mm layers for the M30x1.5 thread |
| plunger | PETG | tip down, 100 % infill |
| shell | white PETG or PLA | front face down; the front is 0.8 mm (0.6 mm over the LEDs) so the display shines through |
| bezel | any | front face down |
