#!/usr/bin/env python3
"""tools/verify_copy.py, offline: small rasters whose height crosses a stripe
boundary with a short last stripe.

Identical rasters give 0 differences over every cell; one changed cell in the
last stripe is counted; Int8 tiles and a Byte copy with the same codes match;
the lowest valid cell is found and nodata is left out of it and of
summarize(); a shifted geotransform stops the comparison.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import verify_copy as vc  # noqa: E402

failures = []


def check(ok, what):
    print(("ok  " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


def write(path, data, dtype, nodata, origin=(-180.0, 90.0)):
    with rasterio.open(path, "w", driver="GTiff", width=data.shape[1], height=data.shape[0],
                       count=1, dtype=dtype, nodata=nodata, crs="EPSG:4326",
                       transform=from_origin(origin[0], origin[1], 1.0, 1.0)) as dst:
        dst.write(data.astype(dtype), 1)


with tempfile.TemporaryDirectory(dir=ROOT / "work" if (ROOT / "work").exists() else None) as d:
    d = Path(d)
    rng = np.random.default_rng(7)
    h, w, stripe = 23, 17, 5            # stripes of 5, 5, 5, 5 and a short one of 3
    z = rng.integers(-11000, 9000, size=(h, w)).astype(np.int16)
    z[3, 4] = -32767                     # nodata, lower than any value
    z[9, 2] = -11005                     # the lowest valid cell
    write(d / "a.tif", z, "int16", -32767)
    write(d / "b.tif", z, "int16", -32767)
    r = vc.compare(str(d / "a.tif"), str(d / "b.tif"), workers=2, stripe_rows=stripe)
    check(r["cells_different"] == 0 and r["cells_compared"] == h * w,
          "identical rasters: 0 differ over every cell")
    check(r["lowest"] == {"value": -11005, "row": 9, "col": 2}, f"lowest valid cell {r['lowest']}")
    check(sum(r["value_counts"].values()) == h * w and r["value_counts"][-32767] == 1,
          "value counts cover the grid, nodata included")
    st = vc.summarize(r["value_counts"], -32767)
    check(st["minimum"] == -11005 and st["valid_cells"] == h * w - 1, "summarize leaves out nodata")

    z2 = z.copy()
    z2[h - 1, w - 1] += 1                # in the short last stripe
    write(d / "c.tif", z2, "int16", -32767)
    r = vc.compare(str(d / "a.tif"), str(d / "c.tif"), workers=2, stripe_rows=stripe)
    check(r["cells_different"] == 1, "one changed cell in the last stripe is counted")

    codes = rng.choice([0, 10, 11, 40, 41, 70, 72], size=(h, w)).astype(np.int8)
    write(d / "t8.tif", codes, "int8", 127)
    write(d / "tu8.tif", codes.astype(np.uint8), "uint8", 127)
    r = vc.compare(str(d / "t8.tif"), str(d / "tu8.tif"), workers=2, stripe_rows=stripe)
    check(r["cells_different"] == 0, "Int8 tiles and a Byte copy with equal codes match")

    write(d / "shift.tif", z, "int16", -32767, origin=(-179.0, 90.0))
    code = subprocess.run([sys.executable, "-c",
                           "import sys; sys.path.insert(0, sys.argv[1]); import verify_copy as v; "
                           "v.compare(sys.argv[2], sys.argv[3], workers=1)",
                           str(ROOT / "tools"), str(d / "a.tif"), str(d / "shift.tif")],
                          capture_output=True, text=True)
    check(code.returncode != 0 and "geotransform differs" in code.stderr,
          "a shifted geotransform stops the comparison")

if failures:
    sys.exit(1)
print("verify_copy ok")
