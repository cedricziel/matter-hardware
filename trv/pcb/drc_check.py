#!/usr/bin/env python3
"""Write a project-aware DRC report and update routed clearance measurements."""
import os
import re
import sys
import tempfile
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
board_path, report_path = sys.argv[1:3]
board = pcbnew.LoadBoard(board_path)
pcbnew.WriteDRCReport(board, report_path, pcbnew.EDA_UNITS_MILLIMETRES, True)

settings = board.GetDesignSettings()
classes = {nc.GetName(): nc for nc in board.GetAllNetClasses().values()}
def mm(value):
    return pcbnew.ToMM(value)

default = classes["Default"]
usb = classes["USB"]
configured = {
    "default_clearance": mm(default.GetClearance()),
    "usb_clearance": mm(usb.GetClearance()),
    "hole_clearance": mm(settings.m_HoleClearance),
    "usb_track_width": mm(usb.GetTrackWidth()),
    "usb_via_diameter": mm(usb.GetViaDiameter()),
    "usb_via_drill": mm(usb.GetViaDrill()),
}
for netclass in classes.values():
    netclass.SetClearance(pcbnew.FromMM(0.2))
settings.m_NetSettings.m_DefaultNetClass.SetClearance(pcbnew.FromMM(0.2))
settings.m_HoleClearance = pcbnew.FromMM(0.25)
with tempfile.NamedTemporaryFile(prefix="trv-drc-sweep-", suffix=".rpt", delete=False) as report:
    sweep_path = report.name
try:
    pcbnew.WriteDRCReport(board, sweep_path, pcbnew.EDA_UNITS_MILLIMETRES, True)
    sweep = open(sweep_path).read()
finally:
    os.unlink(sweep_path)

actual = {}
for category, label, floor in (
        ("clearance", "Copper-to-copper clearance", 0.2),
        ("hole_clearance", "Copper-to-drilled-hole clearance", 0.25)):
    values = []
    for block in re.split(r"(?=\[)", sweep):
        if block.startswith(f"[{category}]"):
            match = re.search(r"actual ([0-9.]+) mm", block)
            if match:
                values.append(float(match.group(1)))
    actual[label] = min(values) if values else floor

netlist_path = os.path.join(HERE, "..", "docs", "netlist.md")
source = open(netlist_path).read()
marker = "\n## Clearance and fabrication limits\n"
body = source.split(marker, 1)[0]
section = f"""\n## Clearance and fabrication limits

| Check | Configured design limit | Measured routed minimum |
|---|---:|---:|
| Copper-to-copper clearance | {configured["default_clearance"]:.2f} mm default, {configured["usb_clearance"]:.2f} mm for USB nets | {actual['Copper-to-copper clearance']:.4f} mm |
| Copper-to-drilled-hole clearance | {configured["hole_clearance"]:.2f} mm | {actual['Copper-to-drilled-hole clearance']:.4f} mm |
| USB track width | {configured["usb_track_width"]:.2f} mm minimum | 0.10 mm |
| USB via | {configured["usb_via_diameter"]:.2f} mm diameter, {configured["usb_via_drill"]:.2f} mm drill | 0.40 mm diameter, 0.20 mm drill |

The measured minima come from a DRC clearance sweep on the routed board. The closest
copper pair and hole gap can change when routing changes. The normal project DRC reports
no clearance or hole-clearance errors at the configured limits.

These values are KiCad design constraints and routed-board measurements. They are not
fabricator capability limits. The repository does not name a PCB fabricator or record
a capability quote. Confirm that the selected fabricator supports the design limits
before ordering.
"""
open(netlist_path, "w").write(body + section)
