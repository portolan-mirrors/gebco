#!/usr/bin/env python3
"""Build the pictures of one GEBCO edition: visual COG, overviews, thumbnails.

    python tools/make_visuals.py --year 2026 [--work DIR]

- `elevation/gebco-<year>/gebco_<year>_elevation_visual.tif`: the elevation
  at its full 15 arc-second resolution as an RGB COG (WebP, internal
  overviews), coloured with the explicit stops in `tools/gebco.json`
  (`elevation_stops`) and shaded with a hillshade (sun at 315 degrees,
  45 degrees high, vertical exaggeration 3). Web maps draw it at every zoom.
- `elevation/overview-<year>.tif`, `tid/overview-<year>.tif`: whole-grid pictures at 1/16
  of the resolution (about 7.4 km), for a collection map.
- `elevation/thumbnail.png`: a 3:2 crop of Japan and the Izu-Bonin and
  Mariana trenches; `tid/thumbnail.png`: a 3:2 crop of the North Atlantic.

Reads the verified elevation COG and the TID COG that tools/convert.py
recorded in `<work>/state/state.json`, and adds the pictures to it, each with
the MD5 of the data it was drawn from. A picture is redrawn when its
`<file>.inputs` sidecar (data MD5, colour stops, sun) differs, or with
`--rebuild`. The thumbnails are drawn for the newest edition only.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from rasterio.windows import Window

sys.path.insert(0, str(Path(__file__).resolve().parent))
from convert import CONFIG, DEFAULT_WORK, fresh, gdal_header, inputs_key, mark, multihash_sha256  # noqa: E402

STRIPE = 512
CELL = 1 / 240                      # 15 arc-seconds, in degrees
EARTH_RADIUS = 6371008.8
SUN_AZIMUTH, SUN_ALTITUDE, EXAGGERATION = 315.0, 45.0, 3.0
OVERVIEW_FACTOR = 16
# Japan, the Izu-Bonin and Mariana trenches: 30 x 20 degrees, so 3:2.
THUMB_BOX = (125.0, 15.0, 155.0, 35.0)
# The North Atlantic, 90 x 60 degrees: ship tracks, the multibeam surveys of
# the European shelf and the gravity-predicted ocean between them.
TID_THUMB_BOX = (-75.0, 0.0, 15.0, 60.0)
THUMB_SIZE = (900, 600)


def lut() -> tuple[np.ndarray, int]:
    """RGB for every int16 elevation from the lowest to the highest stop."""
    stops = CONFIG["elevation_stops"]
    lo, hi = stops[0][0], stops[-1][0]
    values = np.arange(lo, hi + 1)
    xs = [s[0] for s in stops]
    table = np.zeros((len(values), 3), dtype=np.uint8)
    for ch in range(3):
        ys = [int(s[1][2 * ch:2 * ch + 2], 16) for s in stops]
        table[:, ch] = np.round(np.interp(values, xs, ys)).astype(np.uint8)
    return table, lo


def shade_stripe(args: tuple[str, int, int]) -> tuple[int, np.ndarray]:
    path, row, rows = args
    with rasterio.open(path) as ds:
        top = max(row - 1, 0)
        bottom = min(row + rows + 1, ds.height)
        z = ds.read(1, window=Window(0, top, ds.width, bottom - top)).astype(np.float32)
    table, lo = lut()
    core = z[row - top: row - top + rows]
    idx = np.clip(core.astype(np.int32) - lo, 0, len(table) - 1)
    rgb = table[idx].astype(np.float32)
    # Gradients in metres per metre. x wraps around the globe; y uses the
    # halo rows, or repeats the edge row at the poles.
    full = np.pad(z, ((1 if top == row else 0, 1 if bottom == row + rows else 0), (0, 0)), mode="edge")
    dy = EARTH_RADIUS * math.radians(CELL)
    lat = 90 - (np.arange(row, row + rows) + 0.5) * CELL
    dx = np.maximum(dy * np.cos(np.radians(lat)), 1.0)[:, None]
    dzdx = (np.roll(core, -1, axis=1) - np.roll(core, 1, axis=1)) / (2 * dx)
    dzdy = (full[0:rows] - full[2:rows + 2]) / (2 * dy)       # northward
    dzdx *= EXAGGERATION
    dzdy *= EXAGGERATION
    az, alt = math.radians(SUN_AZIMUTH), math.radians(SUN_ALTITUDE)
    light = (math.sin(az) * math.cos(alt), math.cos(az) * math.cos(alt), math.sin(alt))
    norm = np.sqrt(dzdx ** 2 + dzdy ** 2 + 1)
    hs = (-dzdx * light[0] - dzdy * light[1] + light[2]) / norm
    factor = np.clip(hs / math.sin(alt), 0, 1.4)
    shade = 0.55 + 0.45 * factor
    out = np.clip(rgb * shade[..., None], 0, 255).astype(np.uint8)
    return row, np.moveaxis(out, -1, 0)


def build_visual(src: Path, out: Path, scratch: Path, workers: int) -> None:
    raw = scratch / (out.stem + ".raw.tif")
    with rasterio.open(src) as ds:
        profile = {"driver": "GTiff", "width": ds.width, "height": ds.height, "count": 3,
                   "dtype": "uint8", "crs": ds.crs, "transform": ds.transform, "tiled": True,
                   "blockxsize": 512, "blockysize": 512, "BIGTIFF": "YES", "photometric": "RGB"}
        jobs = [(str(src), r, min(STRIPE, ds.height - r)) for r in range(0, ds.height, STRIPE)]
    scratch.mkdir(parents=True, exist_ok=True)
    with rasterio.open(raw, "w", **profile) as dst, ProcessPoolExecutor(workers) as pool:
        # Submit one batch per worker count, so finished stripes never pile up
        # in memory while the writer catches up.
        for start in range(0, len(jobs), workers):
            for row, block in pool.map(shade_stripe, jobs[start:start + workers]):
                dst.write(block, window=Window(0, row, profile["width"], block.shape[1]))
    tmp = out.with_suffix(".tmp.tif")
    subprocess.run(["gdal_translate", "-q", "-of", "COG", "-co", "COMPRESS=WEBP", "-co", "QUALITY=90",
                    "-co", "BLOCKSIZE=512", "-co", "OVERVIEW_RESAMPLING=AVERAGE", "-co", "BIGTIFF=YES",
                    "-co", f"NUM_THREADS={workers}", str(raw), str(tmp)], check=True)
    tmp.rename(out)
    raw.unlink()


def overview(src: Path, out: Path, resampling: str, compress: list[str]) -> None:
    with rasterio.open(src) as ds:
        w, h = ds.width // OVERVIEW_FACTOR, ds.height // OVERVIEW_FACTOR
    subprocess.run(["gdal_translate", "-q", "-of", "COG", "-outsize", str(w), str(h), "-r", resampling,
                    "-co", "BLOCKSIZE=512", "-co", f"OVERVIEW_RESAMPLING={resampling.upper()}"]
                   + compress + [str(src), str(out)], check=True)


def crop(src: Path, box: tuple[float, float, float, float]) -> np.ndarray:
    """A 3:2 window, averaged for the RGB picture and sampled (nearest) for
    the TID codes: a mode over many cells paints sparse ship tracks solid."""
    with rasterio.open(src) as ds:
        win = rasterio.windows.from_bounds(*box, transform=ds.transform)
        return ds.read(window=win, out_shape=(ds.count, THUMB_SIZE[1], THUMB_SIZE[0]),
                       resampling=rasterio.enums.Resampling.average if ds.count == 3
                       else rasterio.enums.Resampling.nearest)


def thumbnails(visual: Path, tid: Path, elev_png: Path, tid_png: Path) -> None:
    rgb = crop(visual, THUMB_BOX)
    Image.fromarray(np.moveaxis(rgb, 0, -1)).save(elev_png, optimize=True)
    classes = crop(tid, TID_THUMB_BOX)[0]
    canvas = np.full((*classes.shape, 3), 255, dtype=np.float32)
    for c in CONFIG["tid_classes"]:
        colour = np.array([int(c["color"][i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)
        a = c["alpha"] / 255
        mask = classes == c["value"]
        canvas[mask] = colour * a + 255 * (1 - a)
    Image.fromarray(canvas.astype(np.uint8)).save(tid_png, optimize=True)


def record(path: Path, data: Path, source_md5: str) -> dict:
    checksum, md5 = multihash_sha256(path)
    return {"path": str(path.relative_to(data)), "size": path.stat().st_size, "checksum": checksum,
            "md5": md5, "header": gdal_header(str(path)), "source_md5": source_md5}


def visual_key(elevation_md5: str) -> str:
    """What the elevation picture depends on: the data and the drawing parameters."""
    return inputs_key(elevation=elevation_md5, stops=CONFIG["elevation_stops"],
                      sun=[SUN_AZIMUTH, SUN_ALTITUDE, EXAGGERATION])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--year", required=True)
    parser.add_argument("--work", type=Path, default=DEFAULT_WORK)
    parser.add_argument("--scratch", type=Path, default=None,
                        help="where the uncompressed intermediate goes (default <work>/src)")
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--rebuild", action="store_true",
                        help="redraw every picture even when its inputs are unchanged")
    args = parser.parse_args()
    state_path = args.work / "state" / "state.json"
    whole = json.loads(state_path.read_text())
    state = whole["editions"][args.year]
    data = args.work / "data"
    if state["elevation"]["hosted"]:
        elevation = data / state["elevation"]["path"]
    else:
        elevation = args.work / "src" / args.year / "elevation-copy.tif"
    tid = data / state["tid"]["path"]
    item_dir = data / "elevation" / f"gebco-{args.year}"
    item_dir.mkdir(parents=True, exist_ok=True)
    visual = item_dir / f"gebco_{args.year}_elevation_visual.tif"
    vkey = visual_key(state["elevation"]["md5"])
    tkey = inputs_key(tid=state["tid"]["md5"])
    if not fresh(visual, vkey, args.rebuild):
        build_visual(elevation, visual, args.scratch or args.work / "src", args.workers)
        mark(visual, vkey)
    pictures = {}
    elev_ov = data / "elevation" / f"overview-{args.year}.tif"
    tid_ov = data / "tid" / f"overview-{args.year}.tif"
    if not fresh(elev_ov, vkey, args.rebuild):
        overview(visual, elev_ov, "average", ["-co", "COMPRESS=WEBP", "-co", "QUALITY=90"])
        mark(elev_ov, vkey)
    if not fresh(tid_ov, tkey, args.rebuild):
        overview(tid, tid_ov, "mode", ["-co", "COMPRESS=DEFLATE"])
        mark(tid_ov, tkey)
    repo = Path(__file__).resolve().parent.parent / "catalog"
    elev_png, tid_png = repo / "elevation" / "thumbnail.png", repo / "tid" / "thumbnail.png"
    elev_png.parent.mkdir(parents=True, exist_ok=True)
    tid_png.parent.mkdir(parents=True, exist_ok=True)
    # The collection thumbnails show the newest edition only.
    if args.year == max(whole["editions"]):
        thumbnails(visual, tid, elev_png, tid_png)
    pictures["elevation_visual"] = record(visual, data, state["elevation"]["md5"])
    pictures["elevation_overview"] = record(elev_ov, data, state["elevation"]["md5"])
    pictures["tid_overview"] = record(tid_ov, data, state["tid"]["md5"])
    state["visuals"] = pictures
    state_path.write_text(json.dumps(whole, indent=1) + "\n")
    print(json.dumps({k: (v["path"], v["size"]) for k, v in pictures.items()}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
