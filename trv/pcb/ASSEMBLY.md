# JLCPCB assembly files

Generate a quote-ready BOM and component placement list (CPL) from the current
PCB exports:

```sh
python3 trv/pcb/jlcpcb_assembly.py --output-dir /tmp/trv-assembly
```

This writes `bom.csv` and `cpl.csv`. The script validates source columns, unique
references, exact BOM/POS value and footprint agreement, numeric placement
data, and identical included reference sets. BOM references are grouped by
their source value and footprint; CPL has one row per reference.

It omits DNP items, J1–J6 and J8 wiring pads/connectors, test points, and hole
footprints. J7, the USB-C receptacle, remains included. BOM values and
footprint names are copied verbatim from the source CSVs. Verified catalog
numbers are added only for exact reference, value, and footprint combinations
listed in `jlcpcb_assembly.py`; other part numbers remain blank for manual
matching.

## Board wiring

- J3 connects the SHT31 temperature sensor with `GND`, `3V3`, `SDA`, `SCL`.
- J4 connects the SSD1306 OLED with `GND`, `3V3`, `SCL`, `SDA`. It shares the
  SHT31 I²C bus.
- J8 connects two normally open momentary switches. Wire the minus switch
  between J8 pin 1 (`BUTTON_MINUS`) and pin 2 (`GND`). Wire the plus switch
  between pin 3 (`BUTTON_PLUS`) and pin 2. The board supplies 10 kΩ pull-ups.
  The switch contacts should be open at rest.

Coordinates and rotations are passed through from `trv-pos.csv`: its
coordinates are millimetres, and its positive rotations are counter-clockwise.
The generated Y value already reflects the board coordinate conversion in
`gen_pcb.py`; no additional origin, axis, or rotation transform is applied.
`top`/`bottom` values become `Top`/`Bottom`.

The output headers follow JLCPCB's published BOM and CPL formats. See JLCPCB's
[BOM/CPL export guide](https://jlcpcb.com/help/article/how-to-generate-the-bom-and-centroid-file-from-kicad),
[pick-and-place file requirements](https://jlcpcb.com/help/article/pick-place-file-for-pcb-assembly),
and [BOM/CPL preparation recommendations](https://jlcpcb.com/help/article/advice-for-bom-and-cpl-files-preparation).
