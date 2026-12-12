#!/usr/bin/env python3
"""Create validated JLCPCB BOM and CPL files from the board's CSV exports."""

import argparse
import csv
import math
import re
import sys
from collections import Counter
from pathlib import Path


BOM_FIELDS = ("Qty", "Value", "Footprint", "References")
POS_FIELDS = ("Ref", "Val", "Package", "PosX", "PosY", "Rot", "Side")
OUT_BOM_FIELDS = ("Designator", "Footprint", "Quantity", "Comment", "LCSC Part #")
OUT_CPL_FIELDS = ("Designator", "Mid X", "Mid Y", "Rotation", "Layer")
WIRE_CONNECTORS = {f"J{n}" for n in range(1, 7)}


def fail(message):
    raise ValueError(message)


def read_csv(path, expected_fields):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != expected_fields:
            fail(f"{path}: expected columns {', '.join(expected_fields)}")
        return list(reader)


def is_excluded(ref, value, footprint):
    return (
        ref in WIRE_CONNECTORS
        or ref.upper().startswith("TP")
        or re.search(r"\bDNP\b", value, re.IGNORECASE) is not None
        or "testpoint" in footprint.lower()
        or "mountinghole" in footprint.lower()
        or "np_throughhole" in footprint.lower()
    )


def is_position_excluded(row):
    ref = row["Ref"]
    value = row["Val"]
    footprint = row["Package"]
    return is_excluded(ref, value, footprint)


def natural_key(text):
    return tuple(int(part) if part.isdigit() else part.lower()
                 for part in re.split(r"(\d+)", text))


def convert(bom_path, pos_path, out_dir):
    bom_rows = read_csv(bom_path, BOM_FIELDS)
    pos_rows = read_csv(pos_path, POS_FIELDS)

    bom_by_ref = {}
    included_bom = []
    for row in bom_rows:
        refs = row["References"].split()
        if not refs:
            fail(f"BOM row has no references: {row}")
        try:
            quantity = int(row["Qty"])
        except ValueError:
            fail(f"BOM quantity is not an integer: {row}")
        if quantity != len(refs):
            fail(f"BOM quantity/reference count mismatch: {row}")
        for ref in refs:
            if ref in bom_by_ref:
                fail(f"duplicate BOM reference: {ref}")
            bom_by_ref[ref] = row
        retained = [ref for ref in refs if not is_excluded(
            ref, row["Value"], row["Footprint"])]
        if retained:
            if len(retained) > 200:
                fail(f"BOM row exceeds JLCPCB's 200-reference limit: {row}")
            included_bom.append({
                "Designator": " ".join(sorted(retained, key=natural_key)),
                "Footprint": row["Footprint"],
                "Quantity": str(len(retained)),
                "Comment": row["Value"],
                # The source contains no verified JLC/LCSC catalog numbers.
                "LCSC Part #": "",
            })

    positions = {}
    for row in pos_rows:
        ref = row["Ref"]
        if ref in positions:
            fail(f"duplicate position reference: {ref}")
        source_item = bom_by_ref.get(ref)
        if source_item is not None and (
            row["Val"] != source_item["Value"]
            or row["Package"] != source_item["Footprint"]
        ):
            fail(f"BOM/POS value or footprint mismatch for {ref}: "
                 f"{source_item['Value']!r}/{source_item['Footprint']!r} vs "
                 f"{row['Val']!r}/{row['Package']!r}")
        try:
            x, y, rotation = (float(row[field]) for field in ("PosX", "PosY", "Rot"))
        except ValueError:
            fail(f"non-numeric position/rotation for {ref}")
        if not all(math.isfinite(value) for value in (x, y, rotation)):
            fail(f"non-finite position/rotation for {ref}")
        side = row["Side"].strip().lower()
        if side not in {"top", "bottom"}:
            fail(f"unknown board side for {ref}: {row['Side']!r}")
        positions[ref] = {
            "Designator": ref,
            # KiCad generated coordinates are mm, with board Y inverted in
            # gen_pcb.py; JLCPCB's KiCad guide calls for direct column renaming.
            "Mid X": f"{x:.6f}",
            "Mid Y": f"{y:.6f}",
            # KiCad's positive counter-clockwise rotation is JLCPCB's convention.
            "Rotation": f"{rotation:.6f}",
            "Layer": "Top" if side == "top" else "Bottom",
        }

    expected = {ref for ref, row in bom_by_ref.items()
                if not is_excluded(ref, row["Value"], row["Footprint"])}
    actual = {ref for ref in positions
              if ref in bom_by_ref and not is_excluded(
                  ref, bom_by_ref[ref]["Value"], bom_by_ref[ref]["Footprint"])}
    absent_from_pos = expected - actual
    absent_from_bom = {ref for ref, row in ((r["Ref"], r) for r in pos_rows)
                       if ref not in bom_by_ref and not is_position_excluded(row)}
    if absent_from_pos or absent_from_bom:
        fail("filtered BOM/POS references differ; missing from POS: "
             f"{sorted(absent_from_pos, key=natural_key)}; missing from BOM: "
             f"{sorted(absent_from_bom, key=natural_key)}")

    cpl_rows = [positions[ref] for ref in sorted(expected, key=natural_key)]
    if len(cpl_rows) != len(expected) or Counter(r["Designator"] for r in cpl_rows) != Counter(expected):
        fail("CPL reference validation failed")
    bom_refs = [ref for row in included_bom for ref in row["Designator"].split()]
    if Counter(bom_refs) != Counter(expected):
        fail("BOM reference validation failed")
    if any(row["LCSC Part #"] for row in included_bom):
        fail("unverified catalog part number found")

    out_dir.mkdir(parents=True, exist_ok=True)
    write_csv(out_dir / "bom.csv", OUT_BOM_FIELDS, included_bom)
    write_csv(out_dir / "cpl.csv", OUT_CPL_FIELDS, cpl_rows)
    print(f"Wrote {len(included_bom)} BOM rows / {len(expected)} parts and "
          f"{len(cpl_rows)} CPL rows to {out_dir}")
    print("Validated one-to-one filtered BOM/CPL reference coverage; "
          "coordinates and rotations passed through in mm/degrees.")


def write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bom", type=Path, default=Path(__file__).with_name("bom.csv"))
    parser.add_argument("--positions", type=Path,
                        default=Path(__file__).with_name("trv-pos.csv"))
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        convert(args.bom, args.positions, args.output_dir)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
