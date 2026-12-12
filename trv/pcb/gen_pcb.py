#!/usr/bin/env python3
"""
TRV main board generator (KiCad 7 pcbnew scripting).

The board is defined as code: PARTS holds every component with its footprint,
position and pad->net map. Running this script produces trv.kicad_pcb
(placed, unrouted) and trv.dsn for Freerouting. route.py then imports the
routed session, pours GND and writes the final board.

Coordinates are in mm relative to the board centre, KiCad convention (y down).
Component side (F.Cu) faces the batteries; device "up" is -y.
"""
import csv
import math
import os
import re
import sys
from collections import defaultdict
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
KLIB = os.environ.get("KICAD_FOOTPRINTS", "/usr/share/kicad/footprints")
ESP_LIB = os.path.join(HERE, "lib", "Espressif.pretty")

CX, CY = 100.0, 100.0          # board centre on the sheet
BOARD_R = 28.0                 # 56 mm round board
MOUNT_R = 24.0                 # M3 screws at 210 deg and 330 deg (device frame)

R0805 = ("Resistor_SMD", "R_0805_2012Metric_Pad1.20x1.40mm_HandSolder")
R1206 = ("Resistor_SMD", "R_1206_3216Metric_Pad1.30x1.75mm_HandSolder")
C0805 = ("Capacitor_SMD", "C_0805_2012Metric_Pad1.18x1.45mm_HandSolder")
C1206 = ("Capacitor_SMD", "C_1206_3216Metric_Pad1.33x1.80mm_HandSolder")
SOT23 = ("Package_TO_SOT_SMD", "SOT-23")
SOT236 = ("Package_TO_SOT_SMD", "SOT-23-6")
SOT89 = ("Package_TO_SOT_SMD", "SOT-89-3")
SOIC8 = ("Package_SO", "SOIC-8_3.9x4.9mm_P1.27mm")
PAD = ("TestPoint", "TestPoint_THTPad_D2.0mm_Drill1.0mm")
HOLE = ("MountingHole", "MountingHole_3.2mm_M3")
USB_C = ("Connector_USB", "USB_C_Receptacle_HRO_TYPE-C-31-M-12")


def hdr(n):
    return ("Connector_PinHeader_2.54mm", "PinHeader_1x%02d_P2.54mm_Vertical" % n)


# ref: (footprint, value, x, y, rotation, {pad: net})
PARTS = {
    # ---- MCU -------------------------------------------------------------
    "U1": ((ESP_LIB, "ESP32-C6-WROOM-1"), "ESP32-C6-WROOM-1-N8", 0, -9.75, 0, {
        "1": "GND", "2": "+3V3", "3": "EN",
        "4": "BUTTON_MINUS", "5": "BUTTON_PLUS", "6": "IO6", "7": "ENC_PWR",
        "8": "ENC_A", "9": "ENC_B", "10": "IO8", "11": "MOT_IA", "12": "MOT_IB",
        "15": "IO9", "20": "SDA", "21": "SCL",
        "24": "RXD", "25": "TXD", "26": "ISENSE", "27": "VBAT_SENSE",
        "13": "USB_DM_MCU", "14": "USB_DP_MCU", "28": "GND", "29": "GND"}),
    "R3": (R0805, "10k", -7.5, 3.0, 0, {"1": "+3V3", "2": "EN"}),
    "C8": (C0805, "1u", -3.5, 3.0, 0, {"1": "EN", "2": "GND"}),
    "R4": (R0805, "10k", 4.5, 3.0, 0, {"1": "+3V3", "2": "IO8"}),
    "R5": (R0805, "10k", 8.5, 3.0, 0, {"1": "+3V3", "2": "IO9"}),
    "C4": (C0805, "100n", -13.6, -19.6, 0, {"1": "+3V3", "2": "GND"}),
    "J2": (hdr(6), "PROG GND 3V3 TX RX EN IO9", -6.35, 7.6, 90, {
        "1": "GND", "2": "+3V3", "3": "TXD", "4": "RXD", "5": "EN", "6": "IO9"}),
    # USB-C native USB Serial/JTAG service port. Rotated 90° so the mating
    # face points radially out through the +X shell aperture.
    "J7": (USB_C, "USB-C UPDATE (data only)", 25.3, -0.5, 90, {
        "A1": "GND", "A4": "USB_VBUS", "A5": "USB_CC1", "A6": "USB_DP_CONN",
        "A7": "USB_DM_CONN", "A9": "USB_VBUS", "A12": "GND", "B1": "GND",
        "B4": "USB_VBUS", "B5": "USB_CC2", "B6": "USB_DP_CONN", "B7": "USB_DM_CONN",
        "B9": "USB_VBUS", "B12": "GND", "S1": "GND"}),
    "R14": (R0805, "5.1k", 10.0, 6.0, 0, {"1": "USB_CC1", "2": "GND"}),
    "R15": (R0805, "5.1k", 17.0, 17.0, 0, {"1": "USB_CC2", "2": "GND"}),
    "U7": (SOT236, "USBLC6-2SC6", 24.25, 6.7, 0, {
        "1": "USB_DP_CONN", "6": "USB_DP_MCU", "3": "USB_DM_CONN", "4": "USB_DM_MCU",
        "2": "GND", "5": "USB_VBUS"}),

    # ---- power -----------------------------------------------------------
    "J1": (PAD, "BAT+", 19.3, -17.6, 0, {"1": "VBAT_RAW"}),
    "J6": (PAD, "BAT-", 20.9, -14.0, 0, {"1": "GND"}),
    "Q3": (SOT23, "AO3401A", 14.0, -16.2, 0, {"1": "GND", "2": "VBAT", "3": "VBAT_RAW"}),
    "U2": (SOT89, "HT7833", 14.6, -9.6, 0, {"1": "GND", "2": "VBAT", "3": "+3V3"}),
    "C1": (C0805, "10u", 19.6, -9.6, 90, {"1": "VBAT", "2": "GND"}),
    "C2": (C0805, "10u", 22.4, -9.6, 90, {"1": "+3V3", "2": "GND"}),
    "C3": (C1206, "22u 10V", -17.5, -13.6, 90, {"1": "+3V3", "2": "GND"}),
    "R1": (R0805, "1M", 13.4, 2.2, 0, {"1": "VBAT", "2": "VBAT_SENSE"}),
    "R2": (R0805, "1M", 17.5, 2.2, 0, {"1": "VBAT_SENSE", "2": "GND"}),
    "C7": (C0805, "100n", 14.0, 6.5, 0, {"1": "VBAT_SENSE", "2": "GND"}),

    # ---- external two-button controls -----------------------------------
    # Normally-open momentary switches connect each input to GND.
    "R16": (R0805, "10k", -12.9, -15.0, 0, {"1": "+3V3", "2": "BUTTON_MINUS"}),
    "R17": (R0805, "10k", -12.9, -8.5, 0, {"1": "+3V3", "2": "BUTTON_PLUS"}),
    "J8": (hdr(3), "BUTTONS - GND +", -22.0, -4.0, 90, {
        "1": "BUTTON_MINUS", "2": "GND", "3": "BUTTON_PLUS"}),

    # ---- motor driver + current sense --------------------------------------
    "U3": (SOIC8, "L9110S", -10.0, 13.2, 0, {
        "1": "MOT_A", "2": "VBAT", "3": "VBAT", "4": "MOT_B",
        "5": "MGND", "6": "MOT_IA", "7": "MOT_IB", "8": "MGND"}),
    "C10": (C0805, "100n", -11.5, 9.4, 0, {"1": "VBAT", "2": "GND"}),
    "C5": (C1206, "22u 10V", -15.3, 12.5, 90, {"1": "VBAT", "2": "GND"}),
    "R10": (R0805, "100k", -15.2, 17.2, 0, {"1": "MOT_IA", "2": "GND"}),
    "R11": (R0805, "100k", -5.5, 17.2, 0, {"1": "MOT_IB", "2": "GND"}),
    "R12": (R1206, "0R33", -4.9, 12.0, 90, {"1": "MGND", "2": "GND"}),
    "R13": (R0805, "10k", -2.4, 12.2, 90, {"1": "MGND", "2": "ISENSE"}),
    "C11": (C0805, "100n", -0.2, 12.2, 90, {"1": "ISENSE", "2": "GND"}),
    "J5": (hdr(6), "MOTOR GND EVCC A B M+ M-", -15.24, 20.4, 90, {
        "1": "GND", "2": "ENC_PWR", "3": "ENC_A", "4": "ENC_B", "5": "MOT_A", "6": "MOT_B"}),

    # ---- I2C OLED display ------------------------------------------------
    "J4": (hdr(4), "OLED GND 3V3 SCL SDA", 2.54, 20.4, 90, {
        "1": "GND", "2": "+3V3", "3": "SCL", "4": "SDA"}),

    # ---- SHT31 breakout ----------------------------------------------------
    "J3": (hdr(4), "SHT31 GND 3V3 SDA SCL", -3.81, 24.8, 90, {
        "1": "GND", "2": "+3V3", "3": "SDA", "4": "SCL"}),
    "R6": (R0805, "DNP 4k7", -8.4, 23.4, 0, {"1": "+3V3", "2": "SDA"}),
    "R7": (R0805, "DNP 4k7", 8.4, 23.6, 0, {"1": "+3V3", "2": "SCL"}),

    # ---- mechanical ----------------------------------------------------------
    "H1": (HOLE, "M3", MOUNT_R * math.cos(math.radians(210)), -MOUNT_R * math.sin(math.radians(210)), 0, {}),
    "H2": (HOLE, "M3", MOUNT_R * math.cos(math.radians(330)), -MOUNT_R * math.sin(math.radians(330)), 0, {}),
}

# back-side silkscreen: (text, x, y, rotation)
BACK_LABELS = [("BAT+", 15.0, -17.6, 0), ("BAT-", 16.6, -14.0, 0),
               ("TRV main v0.2", 0, -5.0, 0), ("PROG", -10.5, 7.6, 0), ("MOTOR", -8.9, 14.0, 0),
               ("SHT31", 0, 27.0, 0)]
PIN_LABELS = {"J2": ["GND", "3V3", "TX", "RX", "EN", "IO9"],
              "J5": ["GND", "EV", "A", "B", "M+", "M-"],
              "J4": ["GND", "3V3", "SCL", "SDA"],
              "J8": ["-", "GND", "+"],
              "J3": ["GND", "3V3", "SDA", "SCL"]}


def mm(v):
    return pcbnew.FromMM(v)


def pt(x, y):
    return pcbnew.VECTOR2I(mm(CX + x), mm(CY + y))


def build(edge_r=BOARD_R, pour=True):
    board = pcbnew.BOARD()
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(2)
    nc = ds.m_NetSettings.m_DefaultNetClass
    nc.SetClearance(mm(0.2))
    nc.SetTrackWidth(mm(0.3))
    nc.SetViaDiameter(mm(0.7))
    nc.SetViaDrill(mm(0.35))
    ds.m_TrackMinWidth = mm(0.1)
    ds.m_ViasMinSize = mm(0.45)
    ds.m_MinThroughDrill = mm(0.3)
    ds.m_HoleClearance = mm(0.2)
    ds.m_CopperEdgeClearance = mm(0.4)

    usb_nc = pcbnew.NETCLASS("USB")
    usb_nc.SetName("USB")
    usb_nc.SetClearance(mm(0.1))
    usb_nc.SetTrackWidth(mm(0.1))
    usb_nc.SetViaDiameter(mm(0.5))
    usb_nc.SetViaDrill(mm(0.3))
    ds.m_NetSettings.m_NetClasses["USB"] = usb_nc

    nets = {}

    def net(name):
        if name not in nets:
            ni = pcbnew.NETINFO_ITEM(board, name)
            board.Add(ni)
            nets[name] = ni
        return nets[name]

    for ref, (fpid, value, x, y, rot, padmap) in PARTS.items():
        lib, name = fpid
        libpath = lib if os.path.isabs(lib) else os.path.join(KLIB, lib + ".pretty")
        fp = pcbnew.FootprintLoad(libpath, name)
        if fp is None:
            sys.exit("footprint not found: %s/%s" % (lib, name))
        fp.SetReference(ref)
        fp.SetValue(value)
        fp.SetPosition(pt(x, y))
        fp.SetOrientationDegrees(rot)
        board.Add(fp)
        seen = set()
        for pad in fp.Pads():
            n = padmap.get(pad.GetNumber())
            if n:
                pad.SetNet(net(n))
                seen.add(pad.GetNumber())
        missing = set(padmap) - seen
        if missing:
            sys.exit("%s: pads %s not in footprint" % (ref, missing))
        if ref.startswith("H"):
            fp.Reference().SetVisible(False)

    for reference, pad_number in (("C3", "2"), ("J7", "S1")):
        fp = next(f for f in board.GetFootprints() if f.GetReference() == reference)
        pad = next(p for p in fp.Pads() if p.GetNumber() == pad_number)
        pad.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)

    for name in ("USB_VBUS", "USB_CC1", "USB_CC2", "USB_DP_CONN", "USB_DM_CONN",
                 "USB_DP_MCU", "USB_DM_MCU"):
        net(name).SetNetClass(usb_nc)

    # outline
    edge = pcbnew.PCB_SHAPE(board)
    edge.SetShape(pcbnew.SHAPE_T_CIRCLE)
    edge.SetCenter(pt(0, 0))
    edge.SetEnd(pt(edge_r, 0))
    edge.SetLayer(pcbnew.Edge_Cuts)
    edge.SetWidth(mm(0.1))
    board.Add(edge)

    def btext(text, x, y, rot, size=0.8):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(text)
        t.SetPosition(pt(x, y))
        t.SetLayer(pcbnew.B_SilkS)
        t.SetMirrored(True)
        t.SetTextAngleDegrees(rot)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(0.13))
        board.Add(t)

    for text, x, y, rot in BACK_LABELS:
        btext(text, x, y, rot)
    for ref, names in PIN_LABELS.items():
        _, _, x, y, _, _ = PARTS[ref]
        for i, n in enumerate(names):
            btext(n, x + 2.54 * i, y - 2.6 if ref != "J3" else y - 2.4, 90, 0.7)

    # GND pour on the back layer (the module's own keep-out zone clears the antenna).
    # GND SMD pads get stitching vias in route.py.
    for layer in ((pcbnew.B_Cu,) if pour else ()):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNetCode(net("GND").GetNetCode())
        z.SetLocalClearance(mm(0.3))
        z.SetMinThickness(mm(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(0.3))
        z.SetThermalReliefSpokeWidth(mm(0.3))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline()
        ol.NewOutline()
        for i in range(72):
            a = math.radians(i * 5)
            ol.Append(mm(CX + (BOARD_R + 1) * math.cos(a)), mm(CY + (BOARD_R + 1) * math.sin(a)))
        board.Add(z)

    return board



def ref_sort(reference):
    match = re.fullmatch(r"([A-Za-z]+)(\d+)", reference)
    return (match.group(1), int(match.group(2))) if match else (reference, 0)


def write_release_artifacts(board):
    footprints = sorted(board.GetFootprints(), key=lambda fp: ref_sort(fp.GetReference()))
    grouped = defaultdict(list)
    for fp in footprints:
        if fp.GetFPIDAsString().startswith("MountingHole_"):
            continue
        grouped[(fp.GetValue(), fp.GetFPIDAsString())].append(fp.GetReference())

    bom_path = os.path.join(HERE, "bom.csv")
    with open(bom_path, "w", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(("Qty", "Value", "Footprint", "References"))
        for (value, footprint), references in sorted(
                grouped.items(), key=lambda item: ref_sort(item[1][0])):
            writer.writerow((len(references), value, footprint,
                             " ".join(references)))

    pos_path = os.path.join(HERE, "trv-pos.csv")
    with open(pos_path, "w", newline="") as output:
        writer = csv.writer(output, lineterminator="\n", quoting=csv.QUOTE_ALL)
        writer.writerow(("Ref", "Val", "Package", "PosX", "PosY", "Rot", "Side"))
        for fp in footprints:
            if fp.IsExcludedFromPosFiles():
                continue
            position = fp.GetPosition()
            side = "top" if fp.GetLayer() == pcbnew.F_Cu else "bottom"
            writer.writerow((fp.GetReference(), fp.GetValue(), fp.GetFPIDAsString(),
                             f"{pcbnew.ToMM(position.x):.6f}",
                             f"{-pcbnew.ToMM(position.y):.6f}",
                             f"{fp.GetOrientationDegrees():.6f}", side))

    pins_by_net = defaultdict(list)
    for fp in footprints:
        for pad in fp.Pads():
            name = pad.GetNetname()
            if name:
                pins_by_net[name].append(f"{fp.GetReference()}.{pad.GetNumber()}")
    netlist_path = os.path.join(HERE, "..", "docs", "netlist.md")
    clearance_marker = "\n## Clearance and fabrication limits\n"
    clearance_notes = ""
    if os.path.exists(netlist_path):
        previous = open(netlist_path).read()
        if clearance_marker in previous:
            clearance_notes = clearance_marker + previous.split(clearance_marker, 1)[1]
    with open(netlist_path, "w") as output:
        output.write("# Netlist (generated from pcb/gen_pcb.py)\n\n")
        output.write("There is no .kicad_sch; this table and gen_pcb.py are the schematic.\n\n")
        output.write("| Net | Pins |\n|---|---|\n")
        for name in sorted(pins_by_net):
            pins = sorted(pins_by_net[name], key=lambda pin: ref_sort(pin.split(".", 1)[0]))
            output.write(f"| {name} | {', '.join(pins)} |\n")
        output.write(clearance_notes)

def add_usb_fanouts(board):
    """Add connector-side vias where the dense USB-C pad row fans out."""
    fp = next(f for f in board.GetFootprints() if f.GetReference() == "J7")
    fanouts = {"A5": -1.455, "A6": -1.455, "A7": -1.905,
               "B5": -1.455, "B6": -1.455, "B7": -1.805}
    for number, dx in fanouts.items():
        pad = next(p for p in fp.Pads() if p.GetNumber() == number)
        center = pad.GetPosition()
        x0, y0 = pcbnew.ToMM(center.x), pcbnew.ToMM(center.y)
        net = pad.GetNetCode()
        via_x, via_y = x0 + dx, y0
        points = [(x0, y0), (via_x, via_y)]
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            track = pcbnew.PCB_TRACK(board)
            track.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(x1), pcbnew.FromMM(y1)))
            track.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(x2), pcbnew.FromMM(y2)))
            track.SetWidth(pcbnew.FromMM(0.1))
            track.SetLayer(pcbnew.F_Cu)
            track.SetNetCode(net)
            board.Add(track)
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(via_x), pcbnew.FromMM(via_y)))
        via.SetWidth(pcbnew.FromMM(0.5))
        via.SetDrill(pcbnew.FromMM(0.3))
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetNetCode(net)
        board.Add(via)


def add_isense_fanout(board):
    """Protect a short route from the MCU current-sense pad to a board via."""
    fp = next(f for f in board.GetFootprints() if f.GetReference() == "U1")
    pad = next(p for p in fp.Pads() if p.GetNumber() == "26")
    via_pos = pcbnew.VECTOR2I(pcbnew.FromMM(110.6), pcbnew.FromMM(84.53))

    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pad.GetPosition())
    track.SetEnd(via_pos)
    track.SetWidth(pcbnew.FromMM(0.3))
    track.SetLayer(pcbnew.F_Cu)
    track.SetNetCode(pad.GetNetCode())
    track.SetLocked(True)
    board.Add(track)

    via = pcbnew.PCB_VIA(board)
    via.SetPosition(via_pos)
    via.SetWidth(pcbnew.FromMM(0.7))
    via.SetDrill(pcbnew.FromMM(0.35))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNetCode(pad.GetNetCode())
    via.SetLocked(True)
    board.Add(via)


def deduplicate_dsn_netclasses(dsn, usb_names):
    classes = []
    for match in re.finditer(r"\(class\s+([^\s()]+)", dsn):
        circuit_start = dsn.find("(circuit", match.end())
        if circuit_start < 0:
            raise ValueError(f"DSN class {match.group(1)} has no circuit block")
        classes.append((match.group(1), match.end(), circuit_start))

    if sum(name == "USB" for name, _, _ in classes) != 1:
        raise ValueError("DSN must contain exactly one USB netclass")

    for class_name, header_start, circuit_start in reversed(classes):
        if class_name == "USB":
            header = " " + " ".join(usb_names) + "\n      "
        else:
            header = dsn[header_start:circuit_start]
            for net_name in usb_names:
                header = re.sub(
                    rf"(?<![A-Za-z0-9_]){re.escape(net_name)}(?![A-Za-z0-9_])",
                    "",
                    header,
                )
        dsn = dsn[:header_start] + header + dsn[circuit_start:]

    final_classes = []
    for match in re.finditer(r"\(class\s+([^\s()]+)", dsn):
        circuit_start = dsn.find("(circuit", match.end())
        final_classes.append((match.group(1), dsn[match.end():circuit_start]))
    for net_name in usb_names:
        owners = [
            class_name
            for class_name, header in final_classes
            if re.search(rf"(?<![A-Za-z0-9_]){re.escape(net_name)}(?![A-Za-z0-9_])", header)
        ]
        if owners != ["USB"]:
            raise ValueError(f"DSN net {net_name} must belong to USB exactly once; found {owners}")
    return dsn


def assign_usb_netclass(board):
    usb_nc = next(nc for nc in board.GetAllNetClasses().values() if nc.GetName() == "USB")
    for name in ("USB_VBUS", "USB_CC1", "USB_CC2", "USB_DP_CONN", "USB_DM_CONN",
                 "USB_DP_MCU", "USB_DM_MCU"):
        board.FindNet(name).SetNetClass(usb_nc)


def protect_isense_fanout(dsn):
    wire_pattern = (
        r'\(wire \(path F\.Cu 300\s+108750 -84530\s+110600 -84530\)'
        r'\(net ISENSE\)\(type fix\)\)'
    )
    via_pattern = (
        r'\(via "Via\[0-1\]_700:350_um"\s+110600 -84530 '
        r'\(net ISENSE\)\(type fix\)\)'
    )
    dsn, wires = re.subn(wire_pattern, lambda match: match.group(0).replace("type fix", "type protect"), dsn)
    dsn, vias = re.subn(via_pattern, lambda match: match.group(0).replace("type fix", "type protect"), dsn)
    if wires != 1 or vias != 1:
        raise ValueError(f"expected one locked ISENSE fanout wire and via, found {wires} and {vias}")
    return dsn


if __name__ == "__main__":
    b = build()
    write_release_artifacts(b)
    add_usb_fanouts(b)
    add_isense_fanout(b)
    out = os.path.join(HERE, "trv_unrouted.kicad_pcb")
    pcbnew.SaveBoard(out, b)
    b = pcbnew.LoadBoard(out)
    # DSN for the autorouter: 0.7 mm smaller outline so no track hugs the edge, and no
    # pour, so GND is routed as a real net instead of being assumed to reach a plane
    tmp = os.path.join(HERE, "_dsn_tmp.kicad_pcb")
    pcbnew.SaveBoard(tmp, build(BOARD_R - 0.7, pour=False))
    dsn_board = pcbnew.LoadBoard(tmp)
    assign_usb_netclass(dsn_board)
    add_usb_fanouts(dsn_board)
    add_isense_fanout(dsn_board)
    dsn_path = os.path.join(HERE, "trv.dsn")
    ok = pcbnew.ExportSpecctraDSN(dsn_board, dsn_path)
    if ok:
        dsn = open(dsn_path).read()
        usb_names = ("USB_VBUS", "USB_CC1", "USB_CC2", "USB_DP_CONN", "USB_DM_CONN",
                     "USB_DP_MCU", "USB_DM_MCU")
        dsn = deduplicate_dsn_netclasses(dsn, usb_names)
        dsn = protect_isense_fanout(dsn)
        open(dsn_path, "w").write(dsn)
    for f in os.listdir(HERE):
        if f.startswith("_dsn_tmp"):
            os.remove(os.path.join(HERE, f))
    print("saved", out, "dsn:", ok, "footprints:", len(b.GetFootprints()), "nets:", b.GetNetCount())
