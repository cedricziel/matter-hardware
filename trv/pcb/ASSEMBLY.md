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

It omits DNP items, J1–J6 wiring pads/connectors, test points, and hole
footprints. J7, the USB-C receptacle, remains included. BOM values and
footprint names are copied verbatim from the source CSVs. The source does not
provide verified JLCPCB/LCSC catalog numbers, so `LCSC Part #` is blank for
manual selection in JLCPCB after upload; no catalog IDs are inferred.

Coordinates and rotations are passed through from `trv-pos.csv`: its
coordinates are millimetres, and its positive rotations are counter-clockwise.
The generated Y value already reflects the board coordinate conversion in
`gen_pcb.py`; no additional origin, axis, or rotation transform is applied.
`top`/`bottom` values become `Top`/`Bottom`.

The output headers follow JLCPCB's published BOM and CPL formats. See JLCPCB's
[BOM/CPL export guide](https://jlcpcb.com/help/article/how-to-generate-the-bom-and-centroid-file-from-kicad),
[pick-and-place file requirements](https://jlcpcb.com/help/article/pick-place-file-for-pcb-assembly),
and [BOM/CPL preparation recommendations](https://jlcpcb.com/help/article/advice-for-bom-and-cpl-files-preparation).
