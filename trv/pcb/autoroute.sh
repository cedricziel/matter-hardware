#!/bin/sh
# Regenerates the board from gen_pcb.py: place -> Freerouting -> import, pour, stitch, DRC.
# Needs KiCad 7 (pcbnew Python module), Java 17+ and freerouting-1.9.0.jar (set FREEROUTING).
set -e
cd "$(dirname "$0")"
: "${FREEROUTING:=freerouting-1.9.0.jar}"
python3 gen_pcb.py
rm -f trv.ses
java -jar "$FREEROUTING" -de trv.dsn -do trv.ses -mp 20 -oit 1 -mt 1
python3 route.py
kicad-cli pcb export gerbers -o gerber/ -l F.Cu,B.Cu,F.SilkS,B.SilkS,F.Mask,B.Mask,F.Paste,Edge.Cuts trv.kicad_pcb
kicad-cli pcb export drill -o gerber/ --format excellon --excellon-separate-th trv.kicad_pcb
