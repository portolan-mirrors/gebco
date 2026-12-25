#!/usr/bin/env python3
"""Download one GEBCO edition from CEDA, build the TID COG, and check both grids.

    python tools/convert.py --year 2026 [--work DIR]

Steps, each skipped when its output exists and was made from the same inputs
(a `<output>.inputs` sidecar records them; `--rebuild` ignores the sidecars):

1. Download the TID GeoTIFF zip and the elevation netCDF zip from CEDA, one
   file at a time, and check each MD5 against CEDA's own listing
   (`tools/gebco.json` records the values the catalog was built from).
2. TID: mosaic the eight Int8 GeoTIFF tiles, write them as one Byte COG with
   GEBCO's TID colours as an embedded palette (mode-resampled overviews,
   DEFLATE), then compare it cell by cell with the tiles.
3. Elevation: the catalog links a copy that is already a COG. Compare it cell
   by cell with BODC's netCDF. When no copy exists (`elevation_copy` empty),
   write our own COG from the netCDF with the same options the copy used.

4. Samples for the docs, measured on the local files: the deepest cell (its
   position, value and TID code), a window off Tokyo and the share of measured
   cells in the Gulf of Mexico. `tools/docs.py` prints these, and
   `tests/test_doc_queries.py` re-runs them against the published files.

Writes the edition into `<work>/state/state.json` with the CEDA sources used
(size and MD5), sizes, checksums, headers, statistics, value counts and the
samples. `tools/build_catalog.py` reads only the state.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_copy  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "tools" / "gebco.json").read_text())
DEFAULT_WORK = ROOT / "work"
USER_AGENT = "portolan-mirrors-gebco/1.0 (+https://github.com/portolan-mirrors/gebco)"


def multihash_sha256(path: Path) -> tuple[str, str]:
    """The sha2-256 multihash (hex) and the MD5 of a file, in one read."""
    sha, md5 = hashlib.sha256(), hashlib.md5()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 24), b""):
            sha.update(chunk)
            md5.update(chunk)
    return "1220" + sha.hexdigest(), md5.hexdigest()


def md5_of(path: Path) -> str:
    return multihash_sha256(path)[1]


def inputs_key(**inputs) -> str:
    return json.dumps(inputs, sort_keys=True)


def fresh(out: Path, key: str, rebuild: bool) -> bool:
    """True when `out` exists and its sidecar says it was made from `key`."""
    side = out.with_name(out.name + ".inputs")
    return not rebuild and out.exists() and side.exists() and side.read_text() == key


def mark(out: Path, key: str) -> None:
    out.with_name(out.name + ".inputs").write_text(key)


def ceda_url(edition: dict, key: str) -> str:
    return f"{CONFIG['ceda_data']}/{edition['ceda_dir']}/{edition['sources'][key]['path']}"


def download(url: str, dest: Path, size: int, md5: str) -> None:
    """Fetch one file with curl, then check its size and MD5.

    The download goes to `<dest>.<md5>.part`, so only an interrupted download
    of this very file (the MD5 CEDA lists) is resumed. A file under the final
    name with another MD5, whatever its size, is discarded and fetched again.
    CEDA is a shared archive: one file at a time, never in parallel.
    """
    if dest.exists() and dest.stat().st_size == size and md5_of(dest) == md5:
        print(f"have {dest.name}")
        return
    if dest.exists():
        print(f"discard {dest.name}: not the file CEDA lists")
        dest.unlink()
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(f"{dest.name}.{md5}.part")
    for stale in dest.parent.glob(f"{dest.name}.*.part"):
        if stale != part:
            stale.unlink()
    if part.exists() and part.stat().st_size > size:
        part.unlink()
    print(f"download {url}")
    subprocess.run(["curl", "-sS", "-L", "--fail", "--retry", "3", "--retry-delay", "10",
                    "-A", USER_AGENT, "-C", "-", "-o", str(part), url + "?download=1"], check=True)
    if part.stat().st_size != size:
        sys.exit(f"{dest.name}: {part.stat().st_size} bytes, CEDA lists {size}; run again to resume")
    got = md5_of(part)
    if got != md5:
        part.unlink()
        sys.exit(f"{dest.name}: MD5 {got}, CEDA lists {md5}; the download was removed, run again")
    part.rename(dest)
    time.sleep(1)


def gdal_header(path: str) -> dict:
    out = subprocess.run(["gdalinfo", "-json", path], check=True, capture_output=True, text=True)
    info = json.loads(out.stdout)
    band = info["bands"][0]
    return {
        "size": info["size"],
        "geotransform": info["geoTransform"],
        "data_type": band["type"],
        "nodata": band.get("noDataValue"),
        "block": band["block"],
        "overviews": [o["size"] for o in band.get("overviews", [])],
        "compression": info.get("metadata", {}).get("IMAGE_STRUCTURE", {}).get("COMPRESSION"),
        "layout": info.get("metadata", {}).get("IMAGE_STRUCTURE", {}).get("LAYOUT"),
    }


def palette_vrt(src_vrt: Path, dst_vrt: Path) -> None:
    """A Byte VRT of the Int8 mosaic with the TID colour table attached.

    The TID values (0 to 72) and the nodata 127 are the same bytes in Int8 and
    Byte, so the cast is lossless; `verify_copy` proves it after the COG.
    """
    subprocess.run(["gdal_translate", "-q", "-of", "VRT", "-ot", "Byte", "-a_nodata", "127",
                    str(src_vrt), str(dst_vrt)], check=True)
    colours = {c["value"]: c for c in CONFIG["tid_classes"]}
    entries = []
    for value in range(256):
        c = colours.get(value)
        if c:
            r, g, b = (int(c["color"][i:i + 2], 16) for i in (0, 2, 4))
            # A TIFF colour map has no alpha, so GEBCO's 60 % opacity for 40
            # and 41 cannot be embedded; the render and the thumbnail apply it.
            entries.append(f'<Entry c1="{r}" c2="{g}" c3="{b}" c4="255"/>')
        else:
            entries.append('<Entry c1="0" c2="0" c3="0" c4="0"/>')
    text = dst_vrt.read_text()
    table = "<ColorInterp>Palette</ColorInterp><ColorTable>" + "".join(entries) + "</ColorTable>"
    text = text.replace("<ColorInterp>Gray</ColorInterp>", table, 1)
    if "<ColorTable>" not in text:
        sys.exit("could not attach the colour table to the TID VRT")
    dst_vrt.write_text(text)


def build_tid(edition: dict, year: str, work: Path, rebuild: bool = False) -> dict:
    src = work / "src" / year
    zpath = src / Path(edition["sources"]["tid_zip"]["path"]).name
    tiles = src / "tid"
    tiles_key = inputs_key(tid_zip=edition["sources"]["tid_zip"]["md5"])
    stamp = tiles / "tiles"
    with zipfile.ZipFile(zpath) as zf:
        members = [m for m in zf.namelist() if m.endswith(".tif")]
        if len(members) != 8:
            sys.exit(f"expected 8 TID tiles in {zpath.name}, found {len(members)}")
        if not (fresh(stamp, tiles_key, rebuild)
                and all((tiles / Path(m).name).exists() for m in members)):
            if tiles.exists():
                for old in tiles.glob("*.tif"):
                    old.unlink()
            tiles.mkdir(parents=True, exist_ok=True)
            for m in members:
                (tiles / Path(m).name).write_bytes(zf.read(m))
            stamp.write_text("")
            mark(stamp, tiles_key)
    mosaic = tiles / "mosaic.vrt"
    subprocess.run(["gdalbuildvrt", "-q", "-overwrite", str(mosaic)]
                   + sorted(str(p) for p in tiles.glob("*.tif")), check=True)
    paletted = tiles / "palette.vrt"
    palette_vrt(mosaic, paletted)
    out = work / "data" / "tid" / f"gebco-{year}" / f"gebco_{year}_tid.tif"
    out.parent.mkdir(parents=True, exist_ok=True)
    cog_key = inputs_key(tid_zip=edition["sources"]["tid_zip"]["md5"],
                         palette=[[c["value"], c["color"]] for c in CONFIG["tid_classes"]])
    if not fresh(out, cog_key, rebuild):
        tmp = out.with_suffix(".tmp.tif")
        subprocess.run(["gdal_translate", "-q", "-of", "COG", "-a_srs", "EPSG:4326",
                        "-co", "COMPRESS=DEFLATE", "-co", "PREDICTOR=NO", "-co", "BLOCKSIZE=512",
                        "-co", "OVERVIEW_RESAMPLING=MODE", "-co", "BIGTIFF=YES",
                        "-co", "NUM_THREADS=16", "-co", "STATISTICS=NO",
                        str(paletted), str(tmp)], check=True)
        tmp.rename(out)
        mark(out, cog_key)
    check = verify_copy.compare(str(mosaic), str(out))
    if check["cells_different"]:
        sys.exit(f"TID COG differs from the tiles in {check['cells_different']} cells")
    allowed = {c["value"] for c in CONFIG["tid_classes"]} | {127}
    unknown = set(check["value_counts"]) - allowed
    if unknown:
        sys.exit(f"TID values outside the class table: {sorted(unknown)}")
    checksum, md5 = multihash_sha256(out)
    return {"path": str(out.relative_to(work / "data")), "size": out.stat().st_size,
            "checksum": checksum, "md5": md5, "header": gdal_header(str(out)),
            "cells": check["cells_compared"],
            "value_counts": {str(k): v for k, v in sorted(check["value_counts"].items())}}


def elevation(edition: dict, year: str, work: Path, rebuild: bool = False) -> dict:
    src = work / "src" / year
    zinfo = edition["sources"]["elevation_zip"]
    want = edition["sources"]["elevation_nc"]
    nc = src / zinfo["member"]
    if not (nc.exists() and nc.stat().st_size == want["size"] and md5_of(nc) == want["md5"]):
        with zipfile.ZipFile(src / Path(zinfo["path"]).name) as zf:
            zf.extract(zinfo["member"], src)
        if nc.stat().st_size != want["size"] or md5_of(nc) != want["md5"]:
            sys.exit(f"{nc.name} does not match CEDA's listing")
    reference = f"NETCDF:{nc}:elevation"
    copy_url = edition.get("elevation_copy") or ""
    etag = None
    if copy_url:
        # The copy is reused only when it is the object the copy URL serves now
        # (same ETag and size as when it was downloaded).
        remote = copy_head(copy_url)
        etag = remote["etag"]
        target = src / "elevation-copy.tif"
        key = inputs_key(url=copy_url, **remote)
        if not (fresh(target, key, rebuild) and target.stat().st_size == remote["size"]):
            tmp = target.with_suffix(".part")
            subprocess.run(["curl", "-sS", "--fail", "-L", "-A", USER_AGENT, "-o", str(tmp),
                            copy_url], check=True)
            if tmp.stat().st_size != remote["size"]:
                sys.exit(f"{copy_url}: got {tmp.stat().st_size} bytes, HEAD said {remote['size']}")
            tmp.rename(target)
            mark(target, key)
        href, hosted = copy_url, False
    else:
        target = work / "data" / "elevation" / f"gebco-{year}" / f"gebco_{year}_elevation.tif"
        target.parent.mkdir(parents=True, exist_ok=True)
        key = inputs_key(elevation_nc=want["md5"])
        if not fresh(target, key, rebuild):
            tmp = target.with_suffix(".tmp.tif")
            subprocess.run(["gdal_translate", "-q", "-of", "COG", "-a_srs", "EPSG:4326",
                            "-co", "COMPRESS=DEFLATE", "-co", "PREDICTOR=2", "-co", "BLOCKSIZE=512",
                            "-co", "OVERVIEW_RESAMPLING=AVERAGE", "-co", "BIGTIFF=YES",
                            "-co", "NUM_THREADS=16", reference, str(tmp)], check=True)
            tmp.rename(target)
            mark(target, key)
        href, hosted = None, True
    check = verify_copy.compare(reference, str(target))
    if check["cells_different"]:
        sys.exit(f"elevation COG differs from the netCDF in {check['cells_different']} cells")
    checksum, md5 = multihash_sha256(target)
    stats = verify_copy.summarize(check["value_counts"], check["grid"]["nodata"])
    record = {"href": href, "hosted": hosted, "size": target.stat().st_size,
              "checksum": checksum, "md5": md5, "header": gdal_header(str(target)),
              "cells": check["cells_compared"], "statistics": stats,
              "below_sea_level_cells": sum(c for v, c in check["value_counts"].items() if v < 0),
              "lowest": check["lowest"]}
    if hosted:
        record["path"] = str(target.relative_to(work / "data"))
    else:
        after = copy_head(copy_url)
        if after["etag"] != etag or after["size"] != record["size"]:
            sys.exit(f"{copy_url} changed while it was being compared; run again")
        record["etag"] = etag
    return record, target


def copy_head(url: str) -> dict:
    """The size and ETag of the linked copy, which tools/check_upstream.py watches."""
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return {"size": int(resp.headers["Content-Length"]),
                "etag": (resp.headers.get("ETag") or "").strip('"')}


# Windows the docs read. The bounds are fixed; the numbers come from the data.
TOKYO = (138.0, 33.0, 141.0, 36.0)
GULF = (-98.0, 18.0, -80.0, 31.0)
MEASURED = list(range(10, 18))


def samples(elevation_path: Path, tid_path: Path, lowest: dict) -> dict:
    """The values the documentation recipes print, measured on the local files."""
    import numpy as np
    import rasterio
    from rasterio.windows import from_bounds

    with rasterio.open(elevation_path) as src:
        lon, lat = src.xy(lowest["row"], lowest["col"])
        z = src.read(1, window=from_bounds(*TOKYO, src.transform))
    with rasterio.open(tid_path) as src:
        deepest_tid = int(next(src.sample([(lon, lat)]))[0])
        tid = src.read(1, window=from_bounds(*GULF, src.transform))
    measured = np.isin(tid, MEASURED).sum() / (tid != 0).sum()
    return {
        "deepest": {"lon": round(lon, 6), "lat": round(lat, 6), "value": lowest["value"],
                    "tid": deepest_tid},
        "tokyo": {"bounds": list(TOKYO), "shape": list(z.shape), "min": int(z.min()),
                  "max": int(z.max())},
        "gulf_measured_pct": {"bounds": list(GULF), "value": round(float(measured) * 100, 1)},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--year", required=True)
    parser.add_argument("--work", type=Path, default=DEFAULT_WORK)
    parser.add_argument("--rebuild", action="store_true",
                        help="rebuild every derived file even when its inputs are unchanged")
    args = parser.parse_args()
    edition = CONFIG["editions"].get(args.year)
    if not edition:
        sys.exit(f"edition {args.year} is not in tools/gebco.json")
    src = args.work / "src" / args.year
    for key in ("tid_zip", "elevation_zip", "documentation", "terms_of_use", "contributors"):
        info = edition["sources"][key]
        download(ceda_url(edition, key), src / Path(info["path"]).name, info["size"], info["md5"])
    tid = build_tid(edition, args.year, args.work, args.rebuild)
    elev, elev_path = elevation(edition, args.year, args.work, args.rebuild)
    lowest = elev.pop("lowest")
    state = {"year": args.year, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
             "sources": {k: {"size": v["size"], "md5": v["md5"]}
                         for k, v in edition["sources"].items()},
             "tid": tid, "elevation": elev,
             "samples": samples(elev_path, args.work / "data" / tid["path"], lowest)}
    out = args.work / "state" / "state.json"
    whole = json.loads(out.read_text()) if out.exists() else {"editions": {}}
    whole["editions"].setdefault(args.year, {}).update(state)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(whole, indent=1) + "\n")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
