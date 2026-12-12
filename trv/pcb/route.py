#!/usr/bin/env python3
"""Import the Freerouting session (trv.ses) into the generated board, pour GND,
run DRC and write trv.kicad_pcb. KiCad 7's ImportSpecctraSES needs the GUI, so
the session file is parsed here directly."""
import os
import re
import subprocess
import sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
board = pcbnew.LoadBoard(os.path.join(HERE, "trv_unrouted.kicad_pcb"))


def set_usb_netclass(target):
    usb_nc = next((nc for nc in target.GetAllNetClasses().values() if nc.GetName() == "USB"), None)
    if usb_nc is None:
        usb_nc = pcbnew.NETCLASS("USB")
        usb_nc.SetName("USB")
        usb_nc.SetClearance(pcbnew.FromMM(0.1))
        usb_nc.SetTrackWidth(pcbnew.FromMM(0.1))
        usb_nc.SetViaDiameter(pcbnew.FromMM(0.5))
        usb_nc.SetViaDrill(pcbnew.FromMM(0.3))
        target.GetDesignSettings().m_NetSettings.m_NetClasses["USB"] = usb_nc
    for name in ("USB_VBUS", "USB_CC1", "USB_CC2", "USB_DP_CONN", "USB_DM_CONN",
                 "USB_DP_MCU", "USB_DM_MCU"):
        target.FindNet(name).SetNetClass(usb_nc)


set_usb_netclass(board)
ses = open(os.path.join(HERE, "trv.ses")).read()

res = re.search(r"\(resolution (\w+) (\d+)\)", ses)
unit, div = res.group(1), int(res.group(2))
scale = {"um": 1000, "mm": 1000000}[unit] / div      # session unit -> nm


def P(x, y):
    return pcbnew.VECTOR2I(int(round(float(x) * scale)), int(round(-float(y) * scale)))


def dedup_coordinate(value):
    return int(round(value / 1000)) * 1000


def dedup_point(point):
    return dedup_coordinate(point.x), dedup_coordinate(point.y)


layers = {"F.Cu": pcbnew.F_Cu, "B.Cu": pcbnew.B_Cu}
out = ses[ses.index("(network_out"):]
net_blocks = []
for match in re.finditer(r"\(net (\"[^\"]+\"|\S+)(.*?)(?=\n      \(net |\n    \)\n)", out, re.S):
    name = match.group(1).strip('"')
    net = board.FindNet(name)
    if net is None:
        sys.exit("unknown net " + name)
    net_blocks.append((name, net, match.group(2)))

ntracks = nvias = 0
deduplicated_tracks = deduplicated_vias = 0
existing_tracks = set()
existing_vias = set()
via_positions = {}
for item in board.GetTracks():
    netcode = item.GetNetCode()
    if item.Type() == pcbnew.PCB_VIA_T:
        position = item.GetPosition()
        base_key = (netcode, *dedup_point(position))
        via_positions[base_key] = position
        existing_vias.add((netcode, *dedup_point(position),
                           dedup_coordinate(item.GetWidth()), dedup_coordinate(item.GetDrill())))
    else:
        a, b = item.GetStart(), item.GetEnd()
        ends = tuple(sorted((dedup_point(a), dedup_point(b))))
        existing_tracks.add((netcode, item.GetLayer(), ends, dedup_coordinate(item.GetWidth())))

for _, net, body in net_blocks:
    for match in re.finditer(r"\(via \"?Via\[0-1\]_(\d+):(\d+)_um\"?\s+(-?[\d.]+)\s+(-?[\d.]+)", body):
        position = P(match.group(3), match.group(4))
        base_key = (net.GetNetCode(), *dedup_point(position))
        key = (*base_key,
               dedup_coordinate(pcbnew.FromMM(int(match.group(1)) / 1000)),
               dedup_coordinate(pcbnew.FromMM(int(match.group(2)) / 1000)))
        if key in existing_vias:
            deduplicated_vias += 1
            continue
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(position)
        via.SetWidth(pcbnew.FromMM(int(match.group(1)) / 1000))
        via.SetDrill(pcbnew.FromMM(int(match.group(2)) / 1000))
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetNet(net)
        board.Add(via)
        existing_vias.add(key)
        via_positions[base_key] = via.GetPosition()
        nvias += 1

for _, net, body in net_blocks:
    for wire in re.finditer(r"\(path (\S+) (\d+)\s+([-\d\s.]+)\)", body):
        points = wire.group(3).split()
        xy = [P(points[index], points[index + 1]) for index in range(0, len(points), 2)]
        for start, end in zip(xy, xy[1:]):
            start = via_positions.get((net.GetNetCode(), *dedup_point(start)), start)
            end = via_positions.get((net.GetNetCode(), *dedup_point(end)), end)
            ends = tuple(sorted((dedup_point(start), dedup_point(end))))
            width = int(round(int(wire.group(2)) * scale))
            key = (net.GetNetCode(), layers[wire.group(1)], ends, dedup_coordinate(width))
            if key in existing_tracks:
                deduplicated_tracks += 1
                continue
            track = pcbnew.PCB_TRACK(board)
            track.SetStart(start)
            track.SetEnd(end)
            track.SetWidth(width)
            track.SetLayer(layers[wire.group(1)])
            track.SetNet(net)
            board.Add(track)
            existing_tracks.add(key)
            ntracks += 1

# ---- GND stitching --------------------------------------------------------------
# Freerouting assumes the back pour reaches every GND via, but signal tracks on
# B.Cu cut the pour into pieces. So: fill, find the main pour island, and give
# every GND SMD pad (and every stranded GND item DRC reports) a via that lands
# inside that island.
import math
GND = board.FindNet("GND")
gcode = GND.GetNetCode()
mmf = pcbnew.ToMM
VIA_D, VIA_DRILL, TRK, CLR = 0.7, 0.35, 0.3, 0.21
filler = pcbnew.ZONE_FILLER(board)
zone = board.Zones()[0]

# second GND pour on the component side: bridges the gaps that B.Cu tracks cut
zf = pcbnew.ZONE(board)
zf.SetLayer(pcbnew.F_Cu)
zf.SetNetCode(gcode)
zf.SetLocalClearance(pcbnew.FromMM(0.3))
zf.SetMinThickness(pcbnew.FromMM(0.5))
zf.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
zf.SetThermalReliefGap(pcbnew.FromMM(0.3))
zf.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.5))
zf.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
_ol = zf.Outline()
_ol.NewOutline()
for _i in range(72):
    _a = math.radians(_i * 5)
    _ol.Append(pcbnew.FromMM(100 + 29 * math.cos(_a)), pcbnew.FromMM(100 + 29 * math.sin(_a)))
board.Add(zf)


def V(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


def refill():
    filler.Fill(board.Zones())
    poly = zone.GetFilledPolysList(pcbnew.B_Cu)
    areas = [abs(poly.Outline(i).Area()) for i in range(poly.OutlineCount())]
    return poly, areas.index(max(areas))


def in_main(x, y):
    return all(POLY.Contains(V(x + dx, y + dy), MAIN) for dx, dy in ((0, 0), (0.6, 0), (-0.6, 0), (0, 0.6), (0, -0.6)))


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def rect_dist(px, py, r):
    return math.hypot(max(r[0] - px, 0, px - r[2]), max(r[1] - py, 0, py - r[3]))


def obstacles():
    segs, rects, circs, gvias = [], [], [], []
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            (gvias if t.GetNetCode() == gcode else circs).append((mmf(p.x), mmf(p.y), mmf(t.GetWidth()) / 2))
        elif t.GetNetCode() != gcode:
            a, b = t.GetStart(), t.GetEnd()
            segs.append((mmf(a.x), mmf(a.y), mmf(b.x), mmf(b.y), mmf(t.GetWidth()) / 2, t.GetLayer()))
    for fp in board.GetFootprints():
        if fp.GetReference().startswith("H"):
            p = fp.GetPosition()
            circs.append((mmf(p.x), mmf(p.y), 3.9))
        for pad in fp.Pads():
            bb = pad.GetBoundingBox()
            rects.append((mmf(bb.GetLeft()), mmf(bb.GetTop()), mmf(bb.GetRight()), mmf(bb.GetBottom()),
                          pad.GetNetCode(), pad, pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH))
    return segs, rects, circs, gvias


def via_ok(x, y, own_pad, ob):
    segs, rects, circs, gvias = ob
    rx, ry = x - 100.0, y - 100.0
    if math.hypot(rx, ry) > 26.4 or (-10.0 < rx < 10.0 and ry < -19.0):
        return False
    need = VIA_D / 2 + CLR
    if any(seg_dist(x, y, ax, ay, bx, by) < need + hw for ax, ay, bx, by, hw, _ in segs):
        return False
    if any(math.hypot(x - cx, y - cy) < need + r for cx, cy, r in circs):
        return False
    if any(math.hypot(x - cx, y - cy) < 1.0 for cx, cy, r in gvias):
        return False
    for l, t, r, b, code, pad, tht in rects:
        if pad is not own_pad and rect_dist(x, y, (l, t, r, b)) < (need if code != gcode else VIA_D / 2 + 0.05):
            return False
    return in_main(x, y)


def track_ok(x0, y0, x1, y1, own_pad, ob, layer=pcbnew.F_Cu):
    segs, rects, circs, gvias = ob
    need = TRK / 2 + CLR
    n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 0.1))
    for i in range(n + 1):
        x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
        if any(l == layer and seg_dist(x, y, ax, ay, bx, by) < need + hw for ax, ay, bx, by, hw, l in segs):
            return False
        if any(math.hypot(x - cx, y - cy) < need + r for cx, cy, r in circs):
            return False
        for l, t, r, b, code, pad, tht in rects:
            if layer == pcbnew.B_Cu and not tht:
                continue
            if pad is not own_pad and code != gcode and rect_dist(x, y, (l, t, r, b)) < need:
                return False
    return True


def add_track(a, b, layer=pcbnew.F_Cu):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(V(*a))
    t.SetEnd(V(*b))
    t.SetWidth(pcbnew.FromMM(TRK))
    t.SetLayer(layer)
    t.SetNet(GND)
    board.Add(t)


def add_via(x, y):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(V(x, y))
    via.SetWidth(pcbnew.FromMM(VIA_D))
    via.SetDrill(pcbnew.FromMM(VIA_DRILL))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(GND)
    board.Add(via)


def add_signal_track(net_name, a, b, layer=pcbnew.F_Cu):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(V(*a))
    track.SetEnd(V(*b))
    track.SetWidth(pcbnew.FromMM(TRK))
    track.SetLayer(layer)
    track.SetNet(board.FindNet(net_name))
    board.Add(track)


def add_signal_via(net_name, x, y):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(V(x, y))
    via.SetWidth(pcbnew.FromMM(VIA_D))
    via.SetDrill(pcbnew.FromMM(VIA_DRILL))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(board.FindNet(net_name))
    board.Add(via)


def signal_route(net_name, points, layer):
    for a, b in zip(points, points[1:]):
        add_signal_track(net_name, a, b, layer)


def pad_position(ref, number):
    fp = next(fp for fp in board.GetFootprints() if fp.GetReference() == ref)
    pad = next(pad for pad in fp.Pads() if pad.GetNumber() == number)
    p = pad.GetPosition()
    return mmf(p.x), mmf(p.y)


def stitch(x0, y0, own_pad, layers=(pcbnew.F_Cu,)):
    """Via within reach of (x0,y0) on the main pour island, joined by 1-2 F.Cu segments."""
    ob = obstacles()
    for dist in (1.3, 1.6, 1.0, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0):
        for k in range(36):
            a = math.radians(10 * k)
            x, y = x0 + dist * math.cos(a), y0 + dist * math.sin(a)
            if not via_ok(x, y, own_pad, ob):
                continue
            paths = [[(x0, y0), (x, y)]]
            for dd in (0.9, 1.4, 2.0):
                for j in range(8):
                    b = math.radians(45 * j)
                    paths.append([(x0, y0), (x0 + dd * math.cos(b), y0 + dd * math.sin(b)), (x, y)])
            for layer in layers:
                for path in paths:
                    if all(track_ok(p[0], p[1], q[0], q[1], own_pad, ob, layer) for p, q in zip(path, path[1:])):
                        add_via(x, y)
                        for p, q in zip(path, path[1:]):
                            add_track(p, q, layer)
                        return True
    return False


POLY, MAIN = refill()
nst = 0
epad = [p for fp in board.GetFootprints() if fp.GetReference() == "U1" for p in fp.Pads() if p.GetNumber() == "29"]
ex = sorted(set(round(mmf(p.GetPosition().x), 3) for p in epad))
ey = sorted(set(round(mmf(p.GetPosition().y), 3) for p in epad))
for y in ey:                       # tie the 3x3 thermal pad array together, one via in the middle
    add_track((ex[0], y), (ex[-1], y))
add_track((ex[1], ey[0]), (ex[1], ey[-1]))
add_via(ex[1], ey[1])
for fp in board.GetFootprints():
    for pad in fp.Pads():
        if pad.GetNetCode() != gcode or pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH or pad in epad:
            continue
        p = pad.GetPosition()
        nst += stitch(mmf(p.x), mmf(p.y), pad)
print("GND stitching vias:", nst)

# GND through-hole pads that the back pour does not reach from the main island
for fp in board.GetFootprints():
    for pad in fp.Pads():
        if pad.GetNetCode() == gcode and pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            p = pad.GetPosition()
            x0, y0 = mmf(p.x), mmf(p.y)
            if not any(POLY.Contains(V(x0 + dx, y0 + dy), MAIN) for dx, dy in ((1.2, 0), (-1.2, 0), (0, 1.2), (0, -1.2))):
                ok = stitch(x0, y0, pad, (pcbnew.F_Cu, pcbnew.B_Cu))
                print("tie THT", fp.GetReference(), pad.GetNumber(), ok)

# tie every island of the front pour to the main back island
POLY, MAIN = refill()
fpoly = zf.GetFilledPolysList(pcbnew.F_Cu)
tied = 0
for i in range(fpoly.OutlineCount()):
    anchors = []          # GND vias / through-hole pads inside this island
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T and t.GetNetCode() == gcode and fpoly.Contains(t.GetPosition(), i, pcbnew.FromMM(0.3)):
            anchors.append(t.GetPosition())
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetCode() == gcode and fpoly.Contains(pad.GetPosition(), i, pcbnew.FromMM(0.7)):
                if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                    anchors.append(pad.GetPosition())
    if any(POLY.Contains(a, MAIN) for a in anchors):
        continue
    bb = fpoly.Outline(i).BBox()
    ob = obstacles()
    got = False
    y = mmf(bb.GetTop()) + 0.6
    while y < mmf(bb.GetBottom()) and not got:
        x = mmf(bb.GetLeft()) + 0.6
        while x < mmf(bb.GetRight()) and not got:
            if all(fpoly.Contains(V(x + dx, y + dy), i) for dx, dy in ((0, 0), (0.55, 0), (-0.55, 0), (0, 0.55), (0, -0.55))) \
                    and via_ok(x, y, None, ob):
                add_via(x, y)
                got = True
            x += 0.3
        y += 0.3
    for a in anchors:      # no room inside the island: run a link from one of its vias
        if got:
            break
        got = stitch(mmf(a.x), mmf(a.y), None, (pcbnew.F_Cu, pcbnew.B_Cu))
    tied += got
    if not got:
        c = bb.GetCenter()
        print("front island not tied at", round(mmf(c.x) - 100, 1), round(mmf(c.y) - 100, 1), "anchors", len(anchors))
print("front pour islands:", fpoly.OutlineCount(), "extra ties:", tied)

final = os.path.join(HERE, "trv.kicad_pcb")
rpt = os.path.join(HERE, "drc.rpt")
for attempt in range(6):
    POLY, MAIN = refill()
    pcbnew.SaveBoard(final, board)
    subprocess.run([sys.executable, os.path.join(HERE, "drc_check.py"), final, rpt],
                   cwd=HERE, check=True)
    txt = open(rpt).read()
    errors = re.findall(r"Severity: error", txt)
    stranded = re.findall(r"\[unconnected_items\].*?\n.*?\n\s+@\(([\d.]+) mm, ([\d.]+) mm\): (.*?)\n\s+@\(([\d.]+) mm, ([\d.]+) mm\): (.*?)\n", txt)
    if not stranded:
        if errors:
            raise SystemExit(f"DRC found {len(errors)} errors; see {rpt}")
        break
    fixed = 0
    for x1, y1, d1, x2, y2, d2 in stranded:
        for x, y, d in ((x1, y1, d1), (x2, y2, d2)):
            if "[GND]" in d and "Zone" not in d:
                fixed += stitch(float(x), float(y), None, (pcbnew.F_Cu, pcbnew.B_Cu) if "PTH" in d else (pcbnew.F_Cu,))
    print("repair pass", attempt + 1, "stranded", len(stranded), "added", fixed)
    if not fixed:
        raise SystemExit(f"DRC found {len(stranded)} unconnected items with no GND repairs; see {rpt}")
else:
    raise SystemExit(f"DRC repair limit reached; see {rpt}")

board = pcbnew.LoadBoard(final)
board.BuildConnectivity()
unconnected = board.GetConnectivity().GetUnconnectedCount(False)
print("tracks+vias", len(board.GetTracks()), "unconnected", unconnected)
print("deduplicated session copper", deduplicated_tracks, "tracks and", deduplicated_vias, "vias")
if unconnected:
    raise SystemExit(f"Connectivity still has {unconnected} unconnected items")
subprocess.run([
    sys.executable,
    os.path.join(HERE, "drc_check.py"),
    final,
    rpt,
    "--update-notes",
], cwd=HERE, check=True)
