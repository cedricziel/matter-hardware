#!/usr/bin/env python3
"""Write a project-aware DRC report and optionally publish routed-board notes."""
import argparse
import os
import re
import tempfile


HERE = os.path.dirname(os.path.abspath(__file__))
USB_NET_PREFIX = "USB_"
NOTE_MARKER = "\n## Clearance and fabrication limits\n"


class DRCReportError(RuntimeError):
    pass


def write_report(board, report_path, units, writer):
    report_path = os.path.abspath(report_path)
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    try:
        os.unlink(report_path)
    except FileNotFoundError:
        pass
    if not writer(board, report_path, units, True):
        raise DRCReportError(f"KiCad could not write DRC report: {report_path}")
    try:
        with open(report_path, encoding="utf-8") as report:
            text = report.read()
    except OSError as error:
        raise DRCReportError(f"KiCad reported success but report is unreadable: {report_path}") from error
    if not text.strip():
        raise DRCReportError(f"KiCad wrote an empty DRC report: {report_path}")
    return text


def parse_sweep_minimum(report_text, category):
    blocks = [
        block for block in re.split(r"(?=\[)", report_text)
        if block.startswith(f"[{category}]")
    ]
    values = []
    for block in blocks:
        match = re.search(r"actual ([0-9.]+) mm", block)
        if match is None:
            raise DRCReportError(f"Could not parse an actual clearance in [{category}] report")
        values.append(float(match.group(1)))
    return min(values) if values else None


def usb_dimensions(board, pcbnew):
    track_widths = []
    via_diameters = []
    via_drills = []
    for item in board.GetTracks():
        if not item.GetNetname().startswith(USB_NET_PREFIX):
            continue
        if item.Type() == pcbnew.PCB_VIA_T:
            via_diameters.append(pcbnew.ToMM(item.GetWidth()))
            via_drills.append(pcbnew.ToMM(item.GetDrill()))
        else:
            track_widths.append(pcbnew.ToMM(item.GetWidth()))
    return {
        "track_width": min(track_widths) if track_widths else None,
        "via_diameter": min(via_diameters) if via_diameters else None,
        "via_drill": min(via_drills) if via_drills else None,
    }


def format_sweep_result(value, threshold):
    if value is None:
        return f"No violation found at {threshold:.2f} mm sweep threshold"
    return f"{value:.4f} mm"


def update_notes(path, configured, measured, dimensions):
    clearance_measurement = format_sweep_result(measured["clearance"], 0.20)
    hole_measurement = format_sweep_result(measured["hole_clearance"], 0.25)
    track_width = "—" if dimensions["track_width"] is None else f'{dimensions["track_width"]:.2f} mm'
    via = "—"
    if dimensions["via_diameter"] is not None and dimensions["via_drill"] is not None:
        via = (
            f'{dimensions["via_diameter"]:.2f} mm diameter, '
            f'{dimensions["via_drill"]:.2f} mm drill'
        )

    with open(path, encoding="utf-8") as source_file:
        source = source_file.read()
    body = source.split(NOTE_MARKER, 1)[0]
    section = f"""\n## Clearance and fabrication limits

| Check | Configured design limit | Measured routed minimum / sweep result |
|---|---:|---:|
| Copper-to-copper clearance | {configured["default_clearance"]:.2f} mm default, {configured["usb_clearance"]:.2f} mm for USB nets | {clearance_measurement} |
| Copper-to-drilled-hole clearance | {configured["hole_clearance"]:.2f} mm | {hole_measurement} |
| Minimum via copper diameter | {configured["minimum_via_diameter"]:.2f} mm | DRC rule |
| Minimum plated through-hole drill | {configured["minimum_through_drill"]:.2f} mm | DRC rule |
| USB track width | {configured["usb_track_width"]:.2f} mm minimum | {track_width} |
| USB via | {configured["usb_via_diameter"]:.2f} mm diameter, {configured["usb_via_drill"]:.2f} mm drill | {via} |

The clearance results come from a routed-board sweep at the stated thresholds. A numeric
minimum is shown only when the sweep reported an actual clearance violation. Track and
via dimensions are measured from routed USB nets. The normal project DRC error gate and
connectivity check passed before these notes were updated.

These values are KiCad design constraints and routed-board measurements. They are not
fabricator capability limits. The repository does not name a PCB fabricator or record
a capability quote. Confirm that the selected fabricator supports the design limits
before ordering.
"""
    fd, temporary_path = tempfile.mkstemp(prefix="netlist-", suffix=".md", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            output.write(body + section)
        os.replace(temporary_path, path)
    finally:
        if os.path.exists(temporary_path):
            os.unlink(temporary_path)


def configured_limits(board, pcbnew):
    settings = board.GetDesignSettings()
    classes = {netclass.GetName(): netclass for netclass in board.GetAllNetClasses().values()}
    default = classes["Default"]
    usb = classes["USB"]
    return {
        "default_clearance": pcbnew.ToMM(default.GetClearance()),
        "usb_clearance": pcbnew.ToMM(usb.GetClearance()),
        "hole_clearance": pcbnew.ToMM(settings.m_HoleClearance),
        "minimum_via_diameter": pcbnew.ToMM(settings.m_ViasMinSize),
        "minimum_through_drill": pcbnew.ToMM(settings.m_MinThroughDrill),
        "usb_track_width": pcbnew.ToMM(usb.GetTrackWidth()),
        "usb_via_diameter": pcbnew.ToMM(usb.GetViaDiameter()),
        "usb_via_drill": pcbnew.ToMM(usb.GetViaDrill()),
    }, classes


def run(board_path, report_path, publish_notes, pcbnew):
    board = pcbnew.LoadBoard(board_path)
    report_text = write_report(
        board,
        report_path,
        pcbnew.EDA_UNITS_MILLIMETRES,
        pcbnew.WriteDRCReport,
    )
    if not publish_notes:
        return

    errors = re.findall(r"Severity:\s*error\b", report_text, re.IGNORECASE)
    board.BuildConnectivity()
    unconnected = board.GetConnectivity().GetUnconnectedCount(False)
    if errors or unconnected:
        raise DRCReportError(
            f"Refusing to publish DRC notes: {len(errors)} DRC errors, "
            f"{unconnected} unconnected items"
        )

    configured, classes = configured_limits(board, pcbnew)
    for netclass in classes.values():
        netclass.SetClearance(pcbnew.FromMM(0.20))
    board.GetDesignSettings().m_NetSettings.m_DefaultNetClass.SetClearance(pcbnew.FromMM(0.20))
    board.GetDesignSettings().m_HoleClearance = pcbnew.FromMM(0.25)

    fd, sweep_path = tempfile.mkstemp(prefix="trv-drc-sweep-", suffix=".rpt")
    os.close(fd)
    os.unlink(sweep_path)
    try:
        write_report(board, sweep_path, pcbnew.EDA_UNITS_MILLIMETRES, pcbnew.WriteDRCReport)
        with open(sweep_path, encoding="utf-8") as report:
            sweep = report.read()
    finally:
        if os.path.exists(sweep_path):
            os.unlink(sweep_path)

    measured = {
        "clearance": parse_sweep_minimum(sweep, "clearance"),
        "hole_clearance": parse_sweep_minimum(sweep, "hole_clearance"),
    }
    dimensions = usb_dimensions(board, pcbnew)
    update_notes(os.path.join(HERE, "..", "docs", "netlist.md"), configured, measured, dimensions)


def main(argv=None):
    import pcbnew

    parser = argparse.ArgumentParser()
    parser.add_argument("board")
    parser.add_argument("report")
    parser.add_argument("--update-notes", action="store_true")
    args = parser.parse_args(argv)
    run(args.board, args.report, args.update_notes, pcbnew)


if __name__ == "__main__":
    main()
