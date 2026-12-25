#!/usr/bin/env python3
"""Compare two single-band integer rasters cell by cell, and count values.

Used for two checks:

- the linked elevation COG (the Australian Antarctic Division's copy on Source
  Cooperative) against BODC's netCDF, before the catalog points at it;
- each COG this repository builds against the GeoTIFF tiles it came from.

Both rasters must share the grid (shape and geotransform). The comparison
reads full-width stripes in worker processes and fails on the first
difference. It also returns the cell count of every value, which the
catalog's statistics and the colour stops are derived from.

    python tools/verify_copy.py REFERENCE CANDIDATE --out counts.json
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import Window

STRIPE_ROWS = 512
# Values are counted with bincount over value + OFFSET, so int16 and int8/uint8
# rasters share one code path.
OFFSET = 32768
SPAN = 65536


def _stripe(args: tuple[str, str, int, int]) -> tuple[int, int, np.ndarray, tuple | None]:
    reference, candidate, row, rows = args
    with rasterio.open(reference) as ref, rasterio.open(candidate) as cand:
        window = Window(0, row, ref.width, rows)
        a = ref.read(1, window=window)
        b = cand.read(1, window=window)
        nodata = cand.nodata
    b32 = b.astype(np.int32)
    diff = int(np.count_nonzero(a.astype(np.int32) != b32))
    counts = np.bincount(b32.ravel() + OFFSET, minlength=SPAN)
    valid = b32 if nodata is None else np.where(b32 == int(nodata), np.iinfo(np.int32).max, b32)
    flat = int(np.argmin(valid))
    r, c = divmod(flat, b.shape[1])
    lowest = None if valid[r, c] == np.iinfo(np.int32).max else (int(valid[r, c]), row + r, c)
    return row, diff, counts, lowest


def check_grids(reference: str, candidate: str) -> dict:
    """The shared grid, or exit when the two rasters are on different grids."""
    with rasterio.open(reference) as ref, rasterio.open(candidate) as cand:
        if (ref.width, ref.height) != (cand.width, cand.height):
            sys.exit(f"shape differs: {ref.width}x{ref.height} vs {cand.width}x{cand.height}")
        if not ref.transform.almost_equals(cand.transform, precision=1e-9):
            sys.exit(f"geotransform differs: {ref.transform} vs {cand.transform}")
        return {"width": cand.width, "height": cand.height,
                "transform": list(cand.transform)[:6], "nodata": cand.nodata,
                "dtype": cand.dtypes[0]}


def compare(reference: str, candidate: str, workers: int = 16,
            stripe_rows: int = STRIPE_ROWS) -> dict:
    """Cell-by-cell comparison. Returns the grid, the diff count, the value counts
    and the lowest valid cell (value, row, column; the first in row order)."""
    grid = check_grids(reference, candidate)
    jobs = [(reference, candidate, row, min(stripe_rows, grid["height"] - row))
            for row in range(0, grid["height"], stripe_rows)]
    total = np.zeros(SPAN, dtype=np.int64)
    diffs = 0
    lowest = None
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for row, diff, counts, low in pool.map(_stripe, jobs, chunksize=1):
            diffs += diff
            total += counts
            if low is not None and (lowest is None or low[0] < lowest[0]):
                lowest = low
            if diff:
                print(f"stripe at row {row}: {diff} cells differ", file=sys.stderr)
    values = {int(v - OFFSET): int(c) for v, c in enumerate(total) if c}
    return {"grid": grid, "cells_compared": int(total.sum()), "cells_different": diffs,
            "value_counts": values,
            "lowest": None if lowest is None else dict(zip(("value", "row", "col"), lowest))}


def summarize(values: dict[int, int], nodata) -> dict:
    """Min, max, mean, standard deviation and valid count over non-nodata cells."""
    items = [(v, c) for v, c in values.items() if nodata is None or v != int(nodata)]
    v = np.array([i[0] for i in items], dtype=np.float64)
    c = np.array([i[1] for i in items], dtype=np.float64)
    n = c.sum()
    mean = float((v * c).sum() / n)
    std = float(np.sqrt(((v - mean) ** 2 * c).sum() / n))
    return {"minimum": int(v.min()), "maximum": int(v.max()), "mean": round(mean, 3),
            "stddev": round(std, 3), "valid_cells": int(n)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("reference")
    parser.add_argument("candidate")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=16)
    args = parser.parse_args()
    result = compare(args.reference, args.candidate, args.workers)
    result["statistics"] = summarize(result["value_counts"], result["grid"]["nodata"])
    result["value_counts"] = {str(k): v for k, v in sorted(result["value_counts"].items())}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({k: result[k] for k in ("grid", "cells_compared", "cells_different",
                                             "statistics")}, indent=1))
    return 0 if result["cells_different"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
