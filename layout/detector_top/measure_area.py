"""Measure the DR-003 table from the stream. --check compares it to the record and klt stats."""

import argparse
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path

import klayout.db as db


ROOT = Path(__file__).resolve().parents[2]
GDS = Path("layout/detector_top.gds")
STATS = GDS.with_suffix("") / "stats.report.json"
RECORD = Path("spec/decision-records/DR-003-detector-area.md")


def measure():
    layout = db.Layout()
    layout.read(str(ROOT / GDS))
    tops = layout.top_cells()
    if len(tops) != 1 or tops[0].name != GDS.stem:
        raise SystemExit(f"expected one top cell named {GDS.stem}")

    bounds = db.Box()
    drawn = merged = 0
    for layer in layout.layer_indexes():
        # Region expands instances and polygonizes boxes and paths. Text has no area.
        shapes = db.Region(tops[0].begin_shapes_rec(layer))
        shapes.merged_semantics = False
        bounds += shapes.bbox()
        drawn += shapes.area()
        merged += shapes.merged().area()
    if bounds.area() <= 0:
        raise SystemExit("empty detector_top geometry")

    dbu = Decimal(str(layout.dbu))
    bbox = {
        "left": bounds.left * dbu, "right": bounds.right * dbu,
        "bottom": bounds.bottom * dbu, "top": bounds.top * dbu,
        "width": bounds.width() * dbu, "height": bounds.height() * dbu,
    }
    bbox_area = bbox["width"] * bbox["height"]
    total = {
        "area_um2": drawn * dbu**2,
        "merged_area_um2": merged * dbu**2,
        "density": drawn * dbu**2 / bbox_area,
    }
    digest = hashlib.sha256((ROOT / GDS).read_bytes()).hexdigest()
    table = f"""| Quantity | Layout measurement |
| --- | --- |
| Definition | DR-003 v1. Measure recursive geometry in `{GDS.stem}` on all layers and datatypes, including markers. Exclude text. Use integer DBU ({dbu} µm). |
| Bounding box (µm) | x {bbox['left']:f} … {bbox['right']:f}, y {bbox['bottom']:f} … {bbox['top']:f} |
| Width × height | {bbox['width'].normalize():f} µm × {bbox['height'].normalize():f} µm |
| **Row 12 bounding-box area** | **{bbox_area:,.2f} µm²** |
| Drawn area, summed over instances and layers (`total.area_um2`) | {total['area_um2']:,.2f} µm² |
| Drawn area, merged within each layer (`total.merged_area_um2`) | {total['merged_area_um2']:,.2f} µm² |
| Drawn area / bounding-box area (`total.density`) | {total['density']:.3f} |
| Stream SHA-256 (`{GDS}`) | `{digest}` |"""
    return table, bbox, total, dbu


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    table, bbox, total, dbu = measure()
    if args.check:
        stats = json.loads((ROOT / STATS).read_text())
        if (stats["file"], stats["top_cell"], Decimal(str(stats["dbu_um"]))) != (
            GDS.as_posix(), GDS.stem, dbu
        ):
            raise SystemExit(f"{STATS}: stream identity or DBU differs from the GDS")
        for section, measured in (("bbox_um", bbox), ("total", total)):
            for field, value in measured.items():
                if not math.isclose(stats[section][field], value, rel_tol=1e-12):
                    raise SystemExit(f"{STATS}: {section}.{field} differs from GDS value {value}")
        if table not in (ROOT / RECORD).read_text().split("\n\n"):
            raise SystemExit(f"{RECORD}: measurement table differs from the GDS\n{table}")
    print(table)


if __name__ == "__main__":
    main()
