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
import math
import os
import sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
KLIB = "/usr/share/kicad/footprints"
ESP_LIB = os.path.join(HERE, "lib", "Espressif.pretty")

CX, CY = 100.0, 100.0          # board centre on the sheet
BOARD_R = 28.0                 # 56 mm round board
MOUNT_R = 24.0                 # M3 screws at 210 deg and 330 deg (device frame)

R0805 = ("Resistor_SMD", "R_0805_2012Metric_Pad1.20x1.40mm_HandSolder")
R1206 = ("Resistor_SMD", "R_1206_3216Metric_Pad1.30x1.75mm_HandSolder")
C0805 = ("Capacitor_SMD", "C_0805_2012Metric_Pad1.18x1.45mm_HandSolder")
C1206 = ("Capacitor_SMD", "C_1206_3216Metric_Pad1.33x1.80mm_HandSolder")
CTAN = ("Capacitor_Tantalum_SMD", "CP_EIA-7343-31_Kemet-D_Pad2.25x2.55mm_HandSolder")
SOT23 = ("Package_TO_SOT_SMD", "SOT-23")
SOT236 = ("Package_TO_SOT_SMD", "SOT-23-6")
SOT89 = ("Package_TO_SOT_SMD", "SOT-89-3")
SOIC8 = ("Package_SO", "SOIC-8_3.9x4.9mm_P1.27mm")
PAD = ("TestPoint", "TestPoint_THTPad_D2.0mm_Drill1.0mm")
HOLE = ("MountingHole", "MountingHole_3.2mm_M3")


def hdr(n):
    return ("Connector_PinHeader_2.54mm", "PinHeader_1x%02d_P2.54mm_Vertical" % n)


# ref: (footprint, value, x, y, rotation, {pad: net})
PARTS = {
    # ---- MCU -------------------------------------------------------------
    "U1": ((ESP_LIB, "ESP32-C6-WROOM-1"), "ESP32-C6-WROOM-1-N4", 0, -9.75, 0, {
        "1": "GND", "2": "+3V3", "3": "EN",
        "4": "T_MINUS", "5": "T_PLUS", "6": "T_MODE", "7": "ENC_PWR",
        "8": "ENC_A", "9": "ENC_B", "10": "IO8", "11": "MOT_IA", "12": "MOT_IB",
        "15": "IO9", "16": "DISP_CLK", "17": "DISP_DIN", "18": "DISP_CS",
        "19": "DISP_EN", "20": "SDA", "21": "SCL",
        "24": "RXD", "25": "TXD", "26": "ISENSE", "27": "VBAT_SENSE",
        "28": "GND", "29": "GND"}),
    "R3": (R0805, "10k", -7.5, 3.0, 0, {"1": "+3V3", "2": "EN"}),
    "C8": (C0805, "1u", -3.5, 3.0, 0, {"1": "EN", "2": "GND"}),
    "R4": (R0805, "10k", 4.5, 3.0, 0, {"1": "+3V3", "2": "IO8"}),
    "R5": (R0805, "10k", 8.5, 3.0, 0, {"1": "+3V3", "2": "IO9"}),
    "C4": (C0805, "100n", -13.6, -19.6, 0, {"1": "+3V3", "2": "GND"}),
    "J2": (hdr(6), "PROG GND 3V3 TX RX EN IO9", -6.35, 7.6, 90, {
        "1": "GND", "2": "+3V3", "3": "TXD", "4": "RXD", "5": "EN", "6": "IO9"}),

    # ---- power -----------------------------------------------------------
    "J1": (PAD, "BAT+", 19.3, -17.6, 0, {"1": "VBAT_RAW"}),
    "J6": (PAD, "BAT-", 20.9, -14.0, 0, {"1": "GND"}),
    "Q3": (SOT23, "AO3401A", 14.0, -16.2, 0, {"1": "GND", "2": "VBAT", "3": "VBAT_RAW"}),
    "U2": (SOT89, "HT7833", 14.6, -9.6, 0, {"1": "GND", "2": "VBAT", "3": "+3V3"}),
    "C1": (C0805, "10u", 19.6, -9.6, 90, {"1": "VBAT", "2": "GND"}),
    "C2": (C0805, "10u", 22.4, -9.6, 90, {"1": "+3V3", "2": "GND"}),
    "C3": (CTAN, "220u 6.3V", 17.6, -3.6, 0, {"1": "+3V3", "2": "GND"}),
    "R1": (R0805, "1M", 13.4, 2.2, 0, {"1": "VBAT", "2": "VBAT_SENSE"}),
    "R2": (R0805, "1M", 17.5, 2.2, 0, {"1": "VBAT_SENSE", "2": "GND"}),
    "C7": (C0805, "100n", 21.6, 2.2, 0, {"1": "VBAT_SENSE", "2": "GND"}),

    # ---- touch (3x TTP223, copper-tape electrodes on wires) ---------------
    "U4": (SOT236, "TTP223-BA6", -12.9, -15.0, 0, {"1": "T_MINUS", "2": "GND", "3": "TS_MINUS", "5": "+3V3"}),
    "C12": (C0805, "100n", -16.2, -15.0, 90, {"1": "+3V3", "2": "GND"}),
    "C15": (C0805, "DNP (0-47p)", -18.5, -15.0, 90, {"1": "TS_MINUS", "2": "GND"}),
    "TP1": (PAD, "TOUCH -", -21.4, -15.0, 0, {"1": "TS_MINUS"}),
    "U5": (SOT236, "TTP223-BA6", -12.9, -8.5, 0, {"1": "T_PLUS", "2": "GND", "3": "TS_PLUS", "5": "+3V3"}),
    "C13": (C0805, "100n", -16.2, -8.5, 90, {"1": "+3V3", "2": "GND"}),
    "C16": (C0805, "DNP (0-47p)", -18.5, -8.5, 90, {"1": "TS_PLUS", "2": "GND"}),
    "TP2": (PAD, "TOUCH +", -21.6, -8.5, 0, {"1": "TS_PLUS"}),
    "U6": (SOT236, "TTP223-BA6", -12.9, -2.0, 0, {"1": "T_MODE", "2": "GND", "3": "TS_MODE", "5": "+3V3"}),
    "C14": (C0805, "100n", -16.2, -2.0, 90, {"1": "+3V3", "2": "GND"}),
    "C17": (C0805, "DNP (0-47p)", -18.5, -2.0, 90, {"1": "TS_MODE", "2": "GND"}),
    "TP3": (PAD, "TOUCH M", -21.6, -2.0, 0, {"1": "TS_MODE"}),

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

    # ---- display (MAX7219 module on switched battery rail) -----------------
    "Q1": (SOT23, "AO3401A", 10.0, 12.6, 0, {"1": "DISP_GATE", "2": "VBAT", "3": "VDISP"}),
    "Q2": (SOT23, "2N7002", 5.6, 12.6, 0, {"1": "DISP_EN", "2": "GND", "3": "DISP_GATE"}),
    "R8": (R0805, "100k", 13.5, 12.6, 90, {"1": "VBAT", "2": "DISP_GATE"}),
    "R9": (R0805, "100k", 6.6, 16.6, 0, {"1": "DISP_EN", "2": "GND"}),
    "C9": (C0805, "1u", 2.0, 12.2, 90, {"1": "VDISP", "2": "GND"}),
    "J4": (hdr(5), "DISP VCC DIN CS CLK GND", 2.54, 20.4, 90, {
        "1": "VDISP", "2": "DISP_DIN", "3": "DISP_CS", "4": "DISP_CLK", "5": "GND"}),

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
BACK_LABELS = [("BAT+", 19.3, -20.0, 0), ("BAT-", 24.2, -14.0, 90),
               ("T-", -24.0, -15.0, 0), ("T+", -24.2, -8.5, 0), ("TM", -24.6, -2.0, 0),
               ("TRV main v0.1", 0, -5.0, 0), ("PROG", -10.5, 7.6, 0), ("MOTOR", -8.9, 17.6, 0),
               ("DISPLAY", 7.6, 17.6, 0), ("SHT31", 0, 27.0, 0)]
PIN_LABELS = {"J2": ["GND", "3V3", "TX", "RX", "EN", "IO9"],
              "J5": ["GND", "EV", "A", "B", "M+", "M-"],
              "J4": ["VCC", "DIN", "CS", "CLK", "GND"],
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
    ds.m_TrackMinWidth = mm(0.2)
    ds.m_ViasMinSize = mm(0.6)
    ds.m_MinThroughDrill = mm(0.3)
    ds.m_CopperEdgeClearance = mm(0.4)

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
        z.SetThermalReliefSpokeWidth(mm(0.5))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline()
        ol.NewOutline()
        for i in range(72):
            a = math.radians(i * 5)
            ol.Append(mm(CX + (BOARD_R + 1) * math.cos(a)), mm(CY + (BOARD_R + 1) * math.sin(a)))
        board.Add(z)

    return board


if __name__ == "__main__":
    b = build()
    out = os.path.join(HERE, "trv_unrouted.kicad_pcb")
    pcbnew.SaveBoard(out, b)
    b = pcbnew.LoadBoard(out)
    # DSN for the autorouter: 0.7 mm smaller outline so no track hugs the edge, and no
    # pour, so GND is routed as a real net instead of being assumed to reach a plane
    tmp = os.path.join(HERE, "_dsn_tmp.kicad_pcb")
    pcbnew.SaveBoard(tmp, build(BOARD_R - 0.7, pour=False))
    ok = pcbnew.ExportSpecctraDSN(pcbnew.LoadBoard(tmp), os.path.join(HERE, "trv.dsn"))
    for f in os.listdir(HERE):
        if f.startswith("_dsn_tmp"):
            os.remove(os.path.join(HERE, f))
    print("saved", out, "dsn:", ok, "footprints:", len(b.GetFootprints()), "nets:", b.GetNetCount())
