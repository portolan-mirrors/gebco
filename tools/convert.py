#!/usr/bin/env python3
"""Download one GEBCO edition from CEDA, build the TID COG, and check both grids.

    python tools/convert.py --year 2026 [--work DIR]

Steps, each skipped when its output already exists and checks out:

1. Download the TID GeoTIFF zip and the elevation netCDF zip from CEDA, one
   file at a time, and check each MD5 against CEDA's own listing
   (`tools/gebco.json` records the values the catalog was built from).
2. TID: mosaic the eight Int8 GeoTIFF tiles, write them as one Byte COG with
   GEBCO's TID colours as an embedded palette (mode-resampled overviews,
   DEFLATE), then compare it cell by cell with the tiles.
3. Elevation: the catalog links a copy that is already a COG. Compare it cell
   by cell with BODC's netCDF. When no copy exists (`elevation_copy` empty),
   write our own COG from the netCDF with the same options the copy used.

Writes the edition into `<work>/state/state.json` with sizes, checksums, headers, statistics
and value counts. `tools/build_catalog.py` reads only those state files.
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


def ceda_url(edition: dict, key: str) -> str:
    return f"{CONFIG['ceda_data']}/{edition['ceda_dir']}/{edition['sources'][key]['path']}"


def download(url: str, dest: Path, size: int, md5: str) -> None:
    """Fetch one file with curl (resumable), then check its size and MD5.

    CEDA is a shared archive: one file at a time, never in parallel.
    """
    if dest.exists() and dest.stat().st_size == size and md5_of(dest) == md5:
        print(f"have {dest.name}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"download {url}")
    subprocess.run(["curl", "-sS", "-L", "--fail", "--retry", "3", "--retry-delay", "10",
                    "-A", USER_AGENT, "-C", "-", "-o", str(dest), url + "?download=1"], check=True)
    if dest.stat().st_size != size:
        sys.exit(f"{dest.name}: {dest.stat().st_size} bytes, CEDA lists {size}")
    got = md5_of(dest)
    if got != md5:
        sys.exit(f"{dest.name}: MD5 {got}, CEDA lists {md5}")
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
            entries.append(f'<Entry c1="{r}" c2="{g}" c3="{b}" c4="255"/>')
        else:
            entries.append('<Entry c1="0" c2="0" c3="0" c4="0"/>')
    text = dst_vrt.read_text()
    table = "<ColorInterp>Palette</ColorInterp><ColorTable>" + "".join(entries) + "</ColorTable>"
    text = text.replace("<ColorInterp>Gray</ColorInterp>", table, 1)
    if "<ColorTable>" not in text:
        sys.exit("could not attach the colour table to the TID VRT")
    dst_vrt.write_text(text)


def build_tid(edition: dict, year: str, work: Path) -> dict:
    src = work / "src" / year
    zpath = src / Path(edition["sources"]["tid_zip"]["path"]).name
    tiles = src / "tid"
    with zipfile.ZipFile(zpath) as zf:
        members = [m for m in zf.namelist() if m.endswith(".tif")]
        if len(members) != 8:
            sys.exit(f"expected 8 TID tiles in {zpath.name}, found {len(members)}")
        if not all((tiles / Path(m).name).exists() for m in members):
            tiles.mkdir(parents=True, exist_ok=True)
            for m in members:
                (tiles / Path(m).name).write_bytes(zf.read(m))
    mosaic = tiles / "mosaic.vrt"
    subprocess.run(["gdalbuildvrt", "-q", "-overwrite", str(mosaic)]
                   + sorted(str(p) for p in tiles.glob("*.tif")), check=True)
    paletted = tiles / "palette.vrt"
    palette_vrt(mosaic, paletted)
    out = work / "data" / "tid" / f"gebco-{year}" / f"gebco_{year}_tid.tif"
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists():
        tmp = out.with_suffix(".tmp.tif")
        subprocess.run(["gdal_translate", "-q", "-of", "COG", "-a_srs", "EPSG:4326",
                        "-co", "COMPRESS=DEFLATE", "-co", "PREDICTOR=NO", "-co", "BLOCKSIZE=512",
                        "-co", "OVERVIEW_RESAMPLING=MODE", "-co", "BIGTIFF=YES",
                        "-co", "NUM_THREADS=16", "-co", "STATISTICS=NO",
                        str(paletted), str(tmp)], check=True)
        tmp.rename(out)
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


def elevation(edition: dict, year: str, work: Path) -> dict:
    src = work / "src" / year
    zinfo = edition["sources"]["elevation_zip"]
    nc = src / zinfo["member"]
    if not nc.exists():
        with zipfile.ZipFile(src / Path(zinfo["path"]).name) as zf:
            zf.extract(zinfo["member"], src)
    want = edition["sources"]["elevation_nc"]
    if nc.stat().st_size != want["size"] or md5_of(nc) != want["md5"]:
        sys.exit(f"{nc.name} does not match CEDA's listing")
    reference = f"NETCDF:{nc}:elevation"
    copy_url = edition.get("elevation_copy") or ""
    if copy_url:
        local = src / "elevation-copy.tif"
        if not local.exists():
            subprocess.run(["curl", "-sS", "--fail", "-A", USER_AGENT, "-o", str(local), copy_url],
                           check=True)
        href, hosted = copy_url, False
        target = local
    else:
        target = work / "data" / "elevation" / f"gebco-{year}" / f"gebco_{year}_elevation.tif"
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            subprocess.run(["gdal_translate", "-q", "-of", "COG", "-a_srs", "EPSG:4326",
                            "-co", "COMPRESS=DEFLATE", "-co", "PREDICTOR=2", "-co", "BLOCKSIZE=512",
                            "-co", "OVERVIEW_RESAMPLING=AVERAGE", "-co", "BIGTIFF=YES",
                            "-co", "NUM_THREADS=16", reference, str(target)], check=True)
        href, hosted = None, True
    check = verify_copy.compare(reference, str(target))
    if check["cells_different"]:
        sys.exit(f"elevation COG differs from the netCDF in {check['cells_different']} cells")
    checksum, md5 = multihash_sha256(target)
    stats = verify_copy.summarize(check["value_counts"], check["grid"]["nodata"])
    record = {"href": href, "hosted": hosted, "size": target.stat().st_size,
              "checksum": checksum, "md5": md5, "header": gdal_header(str(target)),
              "cells": check["cells_compared"], "statistics": stats,
              "below_sea_level_cells": sum(c for v, c in check["value_counts"].items() if v < 0)}
    if hosted:
        record["path"] = str(target.relative_to(work / "data"))
    else:
        record["etag"] = copy_etag(copy_url)
    return record


def copy_etag(url: str) -> str:
    """The ETag of the linked copy, which tools/check_upstream.py watches."""
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return (resp.headers.get("ETag") or "").strip('"')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--year", required=True)
    parser.add_argument("--work", type=Path, default=DEFAULT_WORK)
    args = parser.parse_args()
    edition = CONFIG["editions"].get(args.year)
    if not edition:
        sys.exit(f"edition {args.year} is not in tools/gebco.json")
    src = args.work / "src" / args.year
    for key in ("tid_zip", "elevation_zip", "documentation", "terms_of_use", "contributors"):
        info = edition["sources"][key]
        download(ceda_url(edition, key), src / Path(info["path"]).name, info["size"], info["md5"])
    state = {"year": args.year, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
             "tid": build_tid(edition, args.year, args.work),
             "elevation": elevation(edition, args.year, args.work)}
    out = args.work / "state" / "state.json"
    whole = json.loads(out.read_text()) if out.exists() else {"editions": {}}
    whole["editions"].setdefault(args.year, {}).update(state)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(whole, indent=1) + "\n")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
