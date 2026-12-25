#!/usr/bin/env python3
"""Write every STAC object, README, agent guide and style under catalog/.

    python tools/build_catalog.py                   # from work/state/state.json
    python tools/build_catalog.py --from-published  # fetch sync/state.json first

The state (written by tools/convert.py and tools/make_visuals.py, published
at sync/state.json) records each edition's files: sizes, checksums, headers,
statistics and TID cell counts. Nothing under catalog/ is hand-written. The
item JSON and items.parquet are git-ignored; the rest is committed, so CI can
check that the generator and git agree.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import docs  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
STATE_FILE = Path(os.environ.get("GEBCO_STATE", ROOT / "work" / "state" / "state.json"))
CONFIG = json.loads((ROOT / "tools" / "gebco.json").read_text())
SLUG = "gebco"
PUBLIC = f"https://data.source.coop/portolan-mirrors/{SLUG}"
REPO = f"https://github.com/portolan-mirrors/{SLUG}"
HOSTING = f"https://source.coop/portolan-mirrors/{SLUG}"
BROWSER = "https://browser.portolan-sdi.org/#/external/"
CONTACT = "nissim@radiant.earth"
ISSUE = "https://github.com/portolan-sdi/portolan-data/issues/105"
GEBCO_URL = "https://www.gebco.net/"
GRID_PAGE = "https://www.gebco.net/data-products/gridded-bathymetry-data"
TERMS_URL = "https://www.gebco.net/data-products/gridded-bathymetry/terms-of-use"
TID_WMS = "https://wms.gebco.net/mapserv?request=GetCapabilities&service=WMS&version=1.3.0"
AAD_PRODUCT = "https://source.coop/ausantarctic/gebco"
AAD_REPO = "https://github.com/AustralianAntarcticDivision/gebco"
COPDEM = "https://data.source.coop/portolan-mirrors/copernicus-dem/catalog.json"
PORTOLAN_SCHEMA = "https://schemas.portolan-sdi.org/portolan/v0.3.0/schema.json"
EXT = {
    "portolan": PORTOLAN_SCHEMA,
    "file": "https://stac-extensions.github.io/file/v2.1.0/schema.json",
    "proj": "https://stac-extensions.github.io/projection/v2.0.0/schema.json",
    "raster": "https://stac-extensions.github.io/raster/v2.0.0/schema.json",
    "classification": "https://stac-extensions.github.io/classification/v2.0.0/schema.json",
    "render": "https://stac-extensions.github.io/render/v2.0.0/schema.json",
    "item_assets": "https://stac-extensions.github.io/item-assets/v1.0.0/schema.json",
    "sci": "https://stac-extensions.github.io/scientific/v1.0.0/schema.json",
    "contacts": "https://stac-extensions.github.io/contacts/v1.0.0/schema.json",
}
COG = "image/tiff; application=geotiff; profile=cloud-optimized"
NETCDF = "application/x-netcdf"
PARQUET = "application/vnd.apache.parquet"
STYLE = "application/vnd.mapbox.style+json"
MULTIHASH = "d50110"
ROOT_TITLE = "GEBCO global bathymetry and land elevation grids"
NOT_FOR_NAVIGATION = ("The GEBCO Grid should NOT be used for navigation or for any other "
                      "purpose involving safety at sea.")
TERMS_QUOTE = ("The GEBCO Grid is placed in the public domain and may be used free of charge. "
               "Use of the GEBCO Grid indicates that the user accepts the conditions of use and "
               "disclaimer information given below.")
BBOX = [-180.0, -90.0, 180.0, 90.0]
COLLECTIONS = {
    "elevation": "GEBCO Grid: elevation of ocean and land, 15 arc-second",
    "tid": "GEBCO Grid: Type Identifier (TID), source of each cell, 15 arc-second",
}


def multihash(md5_hex: str) -> str:
    return MULTIHASH + md5_hex


def md5_file(path: Path) -> str:
    digest = hashlib.md5()  # noqa: S324 - a checksum
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def dump(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n")


def url(rel: str) -> str:
    return f"{PUBLIC}/{rel}"


def browser(rel_json: str) -> str:
    return BROWSER + f"{PUBLIC}/{rel_json}".removeprefix("https://")


def nav_links(rel_json: str) -> list[dict]:
    return [
        {"rel": "alternate", "href": browser(rel_json), "type": "text/html",
         "title": "Open in the data browser"},
        {"rel": "vcs", "href": REPO, "type": "text/html", "title": "Source repository"},
        {"rel": "issues", "href": f"{REPO}/issues", "type": "text/html",
         "title": "Report a problem"},
        {"rel": "about", "href": HOSTING, "type": "text/html",
         "title": "Hosting repository on Source Cooperative"},
    ]


def doc_links() -> list[dict]:
    return [
        {"rel": "describedby", "href": "./README.md", "type": "text/markdown", "title": "README"},
        {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown", "title": "Agent guide"},
    ]


def license_link() -> dict:
    return {"rel": "license", "href": TERMS_URL, "type": "text/html",
            "title": "Terms of use for the GEBCO Grid (public domain, attribution requested)"}


def ceda(edition: dict, key: str) -> str:
    return f"{CONFIG['ceda_data']}/{edition['ceda_dir']}/{edition['sources'][key]['path']}"


# ------------------------------------------------------------------- state

def state_problems(state) -> list[str]:
    """What makes a state unusable for a build, or [] when it is complete."""
    found = []
    if not isinstance(state, dict) or not isinstance(state.get("editions"), dict) \
            or not state["editions"]:
        return ["the state lists no editions"]
    for year, ed in state["editions"].items():
        if year not in CONFIG["editions"]:
            found.append(f"{year}: not in tools/gebco.json")
            continue
        for key in ("tid", "elevation", "visuals", "sources", "samples"):
            if key not in ed:
                found.append(f"{year}: no {key} record")
        if "elevation" in ed:
            e = ed["elevation"]
            if not e.get("hosted") and e.get("href") != CONFIG["editions"][year].get("elevation_copy"):
                found.append(f"{year}: elevation href differs from tools/gebco.json")
            if e.get("cells") != 86400 * 43200:
                found.append(f"{year}: elevation was not compared over the whole grid")
        if "tid" in ed:
            counts = ed["tid"].get("value_counts", {})
            if sum(counts.values()) != 86400 * 43200:
                found.append(f"{year}: TID value counts do not cover the grid")
            known = {str(c["value"]) for c in CONFIG["tid_classes"]} | {"127"}
            if set(counts) - known:
                found.append(f"{year}: TID values outside the class table")
        want = {k: {"size": v["size"], "md5": v["md5"]}
                for k, v in CONFIG["editions"][year]["sources"].items()}
        if "sources" in ed and ed["sources"] != want:
            found.append(f"{year}: the sources in tools/gebco.json differ from the ones built "
                         "from; rebuild the edition")
        data_md5 = {"elevation_visual": ed.get("elevation", {}).get("md5"),
                    "elevation_overview": ed.get("elevation", {}).get("md5"),
                    "tid_overview": ed.get("tid", {}).get("md5")}
        for key, md5 in data_md5.items():
            pic = ed.get("visuals", {}).get(key)
            if pic is None:
                found.append(f"{year}: no {key}")
            elif pic.get("source_md5") != md5:
                found.append(f"{year}: {key} was drawn from other data; run make_visuals.py")
    return found


def download_published() -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    data = urllib.request.urlopen(url("sync/state.json"), timeout=120).read()
    STATE_FILE.write_bytes(data)


# ------------------------------------------------------------------ assets

def header_proj(h: dict) -> dict:
    gt = h["geotransform"]
    transform = [gt[1], gt[2], gt[0], gt[4], gt[5], gt[3]]
    w, hh = h["size"]
    return {"proj:code": "EPSG:4326", "proj:shape": [hh, w],
            "proj:transform": [round(v, 12) for v in transform]}


def file_fields(rec: dict) -> dict:
    return {"file:size": rec["size"], "file:checksum": multihash(rec["md5"])}


def elevation_data(year: str, ed: dict) -> dict:
    e = ed["elevation"]
    st = e["statistics"]
    if e["hosted"]:
        href, who = url(e["path"]), "this mirror's COG"
    else:
        href, who = e["href"], (f"the Australian Antarctic Division's copy on Source Cooperative "
                                f"([ausantarctic/gebco]({AAD_PRODUCT}))")
    return {
        "href": href,
        "type": COG,
        "roles": ["data"],
        "title": f"Elevation, GEBCO_{year} (COG, metres)",
        "description": (
            f"Elevation in metres relative to mean sea level, negative below it, ice surface for "
            f"Greenland and Antarctica. {who[0].upper() + who[1:]}: a Cloud Optimized GeoTIFF "
            "made from BODC's netCDF with `gdal_translate` (DEFLATE, predictor 2, 512 px tiles, "
            "7 average overviews). This mirror compared all "
            f"{e['cells']:,} cells with BODC's netCDF (MD5 as CEDA lists it) on "
            f"{ed['built'][:10]}: 0 differ. Int16, nodata -32767 (no cell holds it)."),
        **file_fields(e),
        **header_proj(e["header"]),
        "nodata": -32767,
        "bands": [{
            "name": "elevation", "description": "Elevation relative to sea level",
            "data_type": "int16", "nodata": -32767, "unit": "m",
            "raster:spatial_resolution": 463.8,
            "statistics": {"minimum": st["minimum"], "maximum": st["maximum"],
                           "mean": st["mean"], "stddev": st["stddev"], "valid_percent": 100.0},
        }],
    }


def elevation_visual(year: str, ed: dict) -> dict:
    v = ed["visuals"]["elevation_visual"]
    return {
        "href": url(v["path"]),
        "type": COG,
        "roles": ["visual"],
        "title": f"Visual: GEBCO_{year} elevation, coloured and hill-shaded (RGB COG)",
        "description": (
            "The elevation at its full 15 arc-second resolution, coloured with the explicit "
            "stops listed in the collection README (blues from -11,000 m to the shoreline, "
            "greens, tans, browns and greys above 0 m) and shaded with a hillshade (sun at "
            "315 degrees, 45 degrees high, 3x vertical exaggeration). WebP quality 90, 512 px "
            "tiles, 8 internal overviews, so web maps draw full detail at every zoom. A picture: "
            "read values from the `data` asset. Built by `tools/make_visuals.py`."),
        **file_fields(v),
        **header_proj(v["header"]),
        "bands": [{"name": n, "data_type": "uint8"} for n in ("red", "green", "blue")],
    }


def tid_classes() -> list[dict]:
    return [{"value": c["value"], "name": c["name"], "title": f"{c['value']}: {c['title']}",
             "description": f"{c['group']}. {c['description']}", "color_hint": c["color"].upper()}
            for c in CONFIG["tid_classes"]]


def tid_data(year: str, ed: dict) -> dict:
    t = ed["tid"]
    return {
        "href": url(t["path"]),
        "type": COG,
        "roles": ["data"],
        "title": f"Type Identifier (TID), GEBCO_{year} (COG, classes)",
        "description": (
            "The source type of each elevation cell, one code per cell (see "
            "`classification:classes`). BODC's eight Int8 GeoTIFF tiles mosaicked into one "
            "Byte COG with GEBCO's TID colours as an embedded palette: the codes (0 to 72) are "
            "the same bytes in Int8 and Byte, and all "
            f"{t['cells']:,} cells were compared with the tiles: 0 differ. DEFLATE, 512 px "
            "tiles, mode-resampled overviews. Nodata 127 (no cell holds it)."),
        **file_fields(t),
        **header_proj(t["header"]),
        "nodata": 127,
        "bands": [{"name": "tid", "description": "GEBCO Type Identifier", "data_type": "uint8",
                   "nodata": 127, "raster:spatial_resolution": 463.8}],
        "classification:classes": tid_classes(),
    }


def tid_colormap() -> dict:
    out = {}
    for c in CONFIG["tid_classes"]:
        r, g, b = (int(c["color"][i:i + 2], 16) for i in (0, 2, 4))
        out[str(c["value"])] = [r, g, b, c["alpha"]]
    return out


def source_asset(edition: dict, key: str, title: str, mime: str, role: str = "source") -> dict:
    s = edition["sources"][key]
    return {"href": ceda(edition, key), "type": mime, "roles": [role], "title": title,
            "description": ("BODC's original file in the CEDA archive (the GEBCO site's "
                            "download link). Size and MD5 as CEDA's listing gives them."),
            "file:size": s["size"], "file:checksum": multihash(s["md5"])}


def edition_metadata_assets(edition: dict) -> dict:
    return {
        "documentation": source_asset(edition, "documentation", "GEBCO grid documentation (PDF)",
                                      "application/pdf", "metadata"),
        "terms-of-use": source_asset(edition, "terms_of_use", "GEBCO Grid terms of use (PDF)",
                                     "application/pdf", "metadata"),
        "contributors": source_asset(edition, "contributors",
                                     "BODC dataset metadata: authors, organisations, contributors (CSV)", "text/csv",
                                     "metadata"),
    }


METADATA_ITEM_ASSETS = {
    "documentation": {"type": "application/pdf", "roles": ["metadata"],
                      "title": "GEBCO grid documentation (PDF)"},
    "terms-of-use": {"type": "application/pdf", "roles": ["metadata"],
                     "title": "GEBCO Grid terms of use (PDF)"},
    "contributors": {"type": "text/csv", "roles": ["metadata"],
                     "title": "BODC dataset metadata: authors, organisations, contributors (CSV)"},
}


def attribution(year: str) -> str:
    ed = CONFIG["editions"][year]
    return f"{ed['author']}, {ed['title']}"


def item_links(coll: str, year: str, edition: dict) -> list[dict]:
    return [
        {"rel": "root", "href": "../../catalog.json", "type": "application/json",
         "title": ROOT_TITLE},
        {"rel": "parent", "href": "../collection.json", "type": "application/json",
         "title": COLLECTIONS[coll]},
        {"rel": "collection", "href": "../collection.json", "type": "application/json",
         "title": COLLECTIONS[coll]},
        license_link(),
        {"rel": "via", "href": edition["release_page"], "type": "text/html",
         "title": f"The {edition['title']} on gebco.net"},
        {"rel": "cite-as", "href": f"https://doi.org/{edition['doi']}", "type": "text/html",
         "title": f"{edition['title']} DOI"},
        {"rel": "alternate", "href": browser(f"{coll}/gebco-{year}/gebco-{year}.json"),
         "type": "text/html", "title": "Open in the data browser"},
    ]


def item_for(coll: str, year: str, ed: dict) -> dict:
    edition = CONFIG["editions"][year]
    geom = {"type": "Polygon", "coordinates": [[[-180, -90], [180, -90], [180, 90], [-180, 90],
                                                [-180, -90]]]}
    if coll == "elevation":
        assets = {"data": elevation_data(year, ed), "visual": elevation_visual(year, ed),
                  "source-netcdf": source_asset(edition, "elevation_nc",
                                                f"BODC original: {edition['title']} netCDF",
                                                NETCDF)}
        renders = {"hypsometric": {
            "title": "Hypsometric colours with hillshade (from the visual COG)",
            "assets": ["visual"], "bidx": [1, 2, 3]}}
        title = f"{edition['title']}: elevation (ice surface)"
        desc = (f"The {edition['title']}, ice-surface version: elevation in metres for every "
                "15 arc-second cell of the globe, with a full-resolution picture for web maps "
                "and BODC's original netCDF.")
        exts = ("portolan", "file", "proj", "raster", "render")
    else:
        assets = {"data": tid_data(year, ed),
                  "source-netcdf": source_asset(edition, "tid_nc",
                                                f"BODC original: {edition['title']} TID netCDF",
                                                NETCDF),
                  "source-geotiff": source_asset(edition, "tid_zip",
                                                 f"BODC original: {edition['title']} TID GeoTIFF "
                                                 "tiles (zip), the file converted", "application/zip")}
        renders = {"tid": {"title": "TID classes in GEBCO's colours", "assets": ["data"],
                           "colormap": tid_colormap(), "nodata": 127, "resampling": "nearest"}}
        title = f"{edition['title']}: Type Identifier (TID)"
        desc = (f"The TID grid of the {edition['title']}: for each 15 arc-second cell, the type "
                "of source data its elevation is based on.")
        exts = ("portolan", "file", "proj", "raster", "classification", "render")
    assets.update(edition_metadata_assets(edition))
    return {
        "type": "Feature",
        "stac_version": "1.1.0",
        "stac_extensions": [EXT[k] for k in exts],
        "id": f"gebco-{year}",
        "geometry": geom,
        "bbox": BBOX,
        "properties": {
            "title": title,
            "description": desc,
            "datetime": edition["nominal_datetime"],
            "created": ed["built"],
            "updated": ed["built"],
            "license": "other",
            "proj:code": "EPSG:4326",
            "renders": renders,
        },
        "links": item_links(coll, year, edition),
        "assets": assets,
        "collection": coll,
    }


def absolute_links(item: dict, rel_path: str) -> dict:
    base = f"{PUBLIC}/{rel_path}"
    row = dict(item)
    row["assets"] = {k: dict(a, href=urllib.parse.urljoin(base, a["href"]))
                     for k, a in item["assets"].items()}
    row["links"] = [{"rel": "self", "href": base, "type": "application/geo+json"}] + [
        dict(link, href=urllib.parse.urljoin(base, link["href"])) for link in item["links"]]
    return row


# ------------------------------------------------------------------ styles

def elevation_style(year: str, ed: dict) -> dict:
    v = ed["visuals"]["elevation_visual"]
    return {
        "version": 8,
        "name": f"GEBCO_{year} elevation, coloured and hill-shaded",
        "metadata": {
            "description": "Ocean depth in blues and land height in greens to greys, hill-shaded.",
            "portolan:description": (
                f"The GEBCO_{year} elevation from the item's full-resolution RGB visual COG "
                "(15 arc-second cells, about 460 m, with internal overviews), coloured with "
                "explicit stops (`portolan:legend`) and hill-shaded. The grid covers ocean and "
                "land, so no basemap is drawn under it. Needs maplibre-cog-protocol for cog:// "
                "sources."),
            "portolan:legend": docs.elevation_legend(),
        },
        "sources": {
            "gebco": {"type": "raster", "tileSize": 256, "url": f"cog://{url(v['path'])}",
                      "attribution": attribution(year)},
        },
        "layers": [{"id": "gebco", "type": "raster", "source": "gebco",
                    "paint": {"raster-resampling": "linear"}}],
    }


def tid_style(year: str, ed: dict) -> dict:
    return {
        "version": 8,
        "name": f"GEBCO_{year} TID, source data types",
        "metadata": {
            "description": "Which cells rest on measurements and which on prediction or interpolation.",
            "portolan:description": (
                f"The GEBCO_{year} TID COG drawn with its embedded palette, GEBCO's own TID "
                "colours (`portolan:legend`), over a light basemap. Cells predicted from "
                "satellite gravity (40) are light grey and interpolated cells (41) muted teal, "
                "so the measured tracks and surveys stand out. GEBCO's own map draws 40 and 41 "
                "at 60 % opacity; a TIFF palette cannot hold opacity, so this style draws them "
                "solid (the item's `tid` render and the thumbnail apply the 60 %). Needs "
                "maplibre-cog-protocol for cog:// sources."),
            "portolan:legend": [{"value": c["value"],
                                 "label": f"{c['value']}: {c['title']}",
                                 "color": f"#{c['color']}"} for c in CONFIG["tid_classes"]],
        },
        "sources": {
            "basemap": {
                "type": "raster", "tileSize": 256,
                "attribution": "Esri, HERE, Garmin, (c) OpenStreetMap contributors",
                "tiles": ["https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/"
                          "World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"],
            },
            "tid": {"type": "raster", "tileSize": 256, "url": f"cog://{url(ed['tid']['path'])}",
                    "attribution": attribution(year)},
        },
        "layers": [
            {"id": "basemap", "type": "raster", "source": "basemap"},
            {"id": "tid", "type": "raster", "source": "tid",
             "paint": {"raster-resampling": "nearest", "raster-opacity": 0.9}},
        ],
    }


def tid_relief_style(year: str, ed: dict) -> dict:
    v = ed["visuals"]["elevation_visual"]
    base = tid_style(year, ed)
    return {
        "version": 8,
        "name": f"GEBCO_{year} TID over the relief",
        "metadata": {
            "description": "The source of each cell over the hill-shaded elevation it describes.",
            "portolan:description": (
                f"The GEBCO_{year} TID COG in GEBCO's colours at 55 % opacity over the item's "
                "hill-shaded elevation picture (the elevation collection's `visual` COG), so "
                "survey tracks and gravity-predicted areas read against the sea-floor features "
                "they cover. The legend gives the TID colours unblended; on the map they mix "
                "with the relief beneath, so a code's colour shifts with depth and height (code "
                "40's light grey reads as a pale blue over the deep ocean). Needs "
                "maplibre-cog-protocol for cog:// sources."),
            "portolan:legend": base["metadata"]["portolan:legend"],
        },
        "sources": {
            "relief": {"type": "raster", "tileSize": 256, "url": f"cog://{url(v['path'])}",
                       "attribution": base["sources"]["tid"]["attribution"]},
            "tid": base["sources"]["tid"],
        },
        "layers": [
            {"id": "relief", "type": "raster", "source": "relief",
             "paint": {"raster-resampling": "linear"}},
            {"id": "tid", "type": "raster", "source": "tid",
             "paint": {"raster-resampling": "nearest", "raster-opacity": 0.55}},
        ],
    }


STYLE_TITLES = {
    ("elevation", "default"): ("Elevation, coloured and hill-shaded", "visual"),
    ("tid", "default"): ("TID classes in GEBCO's colours", "data"),
    ("tid", "relief"): ("TID classes over the hill-shaded relief", "data"),
}


# --------------------------------------------------------------- collection

def overview_asset(coll: str, year: str, ed: dict) -> dict:
    key = "elevation_overview" if coll == "elevation" else "tid_overview"
    ov = ed["visuals"][key]
    if coll == "elevation":
        what = ("The coloured, hill-shaded elevation picture averaged to 1/16 of the grid "
                "(5,400 x 2,700 cells, about 7.4 km), RGB WebP.")
        bands = [{"name": n, "data_type": "uint8"} for n in ("red", "green", "blue")]
    else:
        what = ("The TID codes mode-resampled to 1/16 of the grid (5,400 x 2,700 cells, about "
                "7.4 km), Byte with GEBCO's TID palette, nodata 127.")
        bands = [{"name": "tid", "data_type": "uint8", "nodata": 127}]
    return {
        "href": url(ov["path"]),
        "type": COG,
        "roles": ["overview", "visual"],
        "title": f"Overview: GEBCO_{year} {'elevation' if coll == 'elevation' else 'TID'}, whole globe",
        "description": f"{what} A picture of the whole grid for a collection map; read values "
                       "from the item. Built by `tools/make_visuals.py`.",
        **file_fields(ov),
        **header_proj(ov["header"]),
        "datetime": CONFIG["editions"][year]["nominal_datetime"],
        "raster:spatial_resolution": round(463.8 * 16, 1),
        "bands": bands,
    }


def providers(coll: str, ed: dict) -> list[dict]:
    out = [
        {"name": "General Bathymetric Chart of the Oceans (GEBCO)",
         "roles": ["producer", "licensor"], "url": GEBCO_URL,
         "description": ("GEBCO, a joint project of the International Hydrographic Organization "
                         "(IHO) and the Intergovernmental Oceanographic Commission (IOC) of "
                         "UNESCO, compiles the grid through the Nippon Foundation-GEBCO Seabed "
                         "2030 Project and places it in the public domain.")},
        {"name": "British Oceanographic Data Centre (BODC), National Oceanography Centre",
         "roles": ["processor"], "url": "https://www.bodc.ac.uk/",
         "description": ("The Seabed 2030 Global Center at BODC assembles the grid from the "
                         "regional centres' compilations and publishes it through the CEDA "
                         "archive.")},
    ]
    if coll == "elevation" and not ed["elevation"]["hosted"]:
        out.append({"name": "Australian Antarctic Division", "roles": ["processor"],
                    "url": AAD_PRODUCT,
                    "description": ("Converted BODC's netCDF to the Cloud Optimized GeoTIFF the "
                                    f"`data` asset links ([conversion scripts]({AAD_REPO})).")})
    out.append({"name": "Portolan Mirrors", "roles": ["host", "processor"], "url": HOSTING,
                "email": CONTACT,
                "description": (("Builds the elevation COG from BODC's netCDF and compares the "
                                 "two cell by cell, " if ed["elevation"]["hosted"] else
                                 "Checks the linked elevation COG against BODC's netCDF, ")
                                + "builds the TID COG, the pictures and the indexes, and hosts "
                                "the catalog on Source Cooperative.")})
    return out


def collection_for(coll: str, b: "Build", thumb: Path, style_paths: dict[str, Path]) -> dict:
    year = b.latest
    ed = b.editions[year]
    edition = CONFIG["editions"][year]
    assets = {
        "items": {"href": "./items.parquet", "type": PARQUET, "roles": ["collection-mirror"],
                  "title": "Item index (stac-geoparquet)",
                  "description": "Every edition of this collection, one row per item."},
        "thumbnail": {"href": "./thumbnail.png", "type": "image/png", "roles": ["thumbnail"],
                      "title": ("Thumbnail: Japan and the Izu-Bonin and Mariana trenches"
                                if coll == "elevation" else "Thumbnail: the North Atlantic"),
                      "description": (f"The GEBCO_{year} elevation picture, 125 to 155 E and 15 "
                                      "to 35 N." if coll == "elevation" else
                                      f"The GEBCO_{year} TID classes in GEBCO's colours, 75 W "
                                      "to 15 E and 0 to 60 N."),
                      "file:size": thumb.stat().st_size,
                      "file:checksum": multihash(md5_file(thumb))},
        "overview": overview_asset(coll, year, ed),
    }
    for name, path in style_paths.items():
        title, over = STYLE_TITLES[(coll, name)]
        extra = (" and the elevation collection's visual COG" if name == "relief" else "")
        assets[f"style-{name}"] = {
            "href": f"./styles/{path.name}", "type": STYLE,
            "roles": ["style", "default"] if name == "default" else ["style"],
            "title": title,
            "description": f"MapLibre style over the GEBCO_{year} item's {over} COG{extra}.",
            "file:size": path.stat().st_size, "file:checksum": multihash(md5_file(path))}
    if coll == "elevation":
        item_assets = {"data": {"type": COG, "roles": ["data"], "title": "Elevation (COG, metres)",
                                "bands": [{"name": "elevation", "data_type": "int16",
                                           "nodata": -32767, "unit": "m",
                                           "raster:spatial_resolution": 463.8}]},
                       "visual": {"type": COG, "roles": ["visual"],
                                  "title": "Visual: coloured, hill-shaded elevation (RGB COG)",
                                  "bands": [{"name": n, "data_type": "uint8"}
                                            for n in ("red", "green", "blue")]},
                       "source-netcdf": {"type": NETCDF, "roles": ["source"],
                                         "title": "BODC original netCDF"},
                       **METADATA_ITEM_ASSETS}
        description = docs.elevation_description(b)
        keywords = ["bathymetry", "topography", "elevation", "ocean depth", "seafloor", "DEM",
                    "GEBCO", "Seabed 2030", "global", "15 arc-second"]
        exts = ("portolan", "item_assets", "file", "proj", "raster", "sci", "contacts")
    else:
        item_assets = {"data": {"type": COG, "roles": ["data"],
                                "title": "Type Identifier (COG, classes)",
                                "bands": [{"name": "tid", "data_type": "uint8", "nodata": 127,
                                           "raster:spatial_resolution": 463.8}],
                                "classification:classes": tid_classes()},
                       "source-netcdf": {"type": NETCDF, "roles": ["source"],
                                         "title": "BODC original TID netCDF"},
                       "source-geotiff": {"type": "application/zip", "roles": ["source"],
                                          "title": "BODC original TID GeoTIFF tiles (zip)"},
                       **METADATA_ITEM_ASSETS}
        description = docs.tid_description(b)
        keywords = ["bathymetry", "data source", "type identifier", "TID", "multibeam",
                    "satellite gravity", "GEBCO", "Seabed 2030", "global"]
        exts = ("portolan", "item_assets", "file", "proj", "raster", "classification", "sci",
                "contacts")
    links = [
        {"rel": "root", "href": "../catalog.json", "type": "application/json", "title": ROOT_TITLE},
        {"rel": "parent", "href": "../catalog.json", "type": "application/json", "title": ROOT_TITLE},
        *doc_links(),
        license_link(),
        {"rel": "via", "href": GRID_PAGE, "type": "text/html",
         "title": "GEBCO gridded bathymetry data (original source)"},
        {"rel": "cite-as", "href": f"https://doi.org/{edition['doi']}", "type": "text/html",
         "title": f"{edition['title']} DOI"},
        {"rel": "describedby", "href": edition["release_page"], "type": "text/html",
         "title": f"About the {edition['title']} (GEBCO)"},
    ]
    if coll == "elevation":
        links.append({"rel": "related", "href": COPDEM, "type": "application/json",
                      "title": "Copernicus DEM GLO-30 (land only, 30 m), a Portolan catalog"})
        links.append({"rel": "related", "href": "../tid/collection.json", "type": "application/json",
                      "title": COLLECTIONS["tid"]})
    else:
        links.append({"rel": "related", "href": "../elevation/collection.json",
                      "type": "application/json", "title": COLLECTIONS["elevation"]})
        links.append({"rel": "describedby", "href": TID_WMS, "type": "application/xml",
                      "title": "GEBCO WMS capabilities (layer GEBCO_LATEST_TID_2, the source of the class colours)"})
    for y in sorted(b.editions, reverse=True):
        links.append({"rel": "item", "href": f"./gebco-{y}/gebco-{y}.json",
                      "type": "application/geo+json", "title": CONFIG["editions"][y]["title"]})
    links += nav_links(f"{coll}/collection.json")
    years = sorted(b.editions)
    return {
        "type": "Collection",
        "stac_version": "1.1.0",
        "stac_extensions": [EXT[k] for k in exts],
        "id": coll,
        "title": COLLECTIONS[coll],
        "description": description,
        "keywords": keywords,
        "license": "other",
        "providers": providers(coll, ed),
        "contacts": [{"name": "Portolan Mirrors", "organization": "Portolan Mirrors",
                      "roles": ["maintainer"], "emails": [{"value": CONTACT}]}],
        "extent": {"spatial": {"bbox": [BBOX]},
                   "temporal": {"interval": [[CONFIG["editions"][years[0]]["nominal_datetime"],
                                              CONFIG["editions"][years[-1]]["nominal_datetime"]]]}},
        "updated": b.updated,
        "sci:doi": edition["doi"],
        "sci:citation": edition["citation"],
        "item_assets": item_assets,
        "links": links,
        "assets": assets,
    }


def root_catalog(b: "Build") -> dict:
    return {
        "type": "Catalog",
        "stac_version": "1.1.0",
        "stac_extensions": [PORTOLAN_SCHEMA],
        "id": SLUG,
        "title": ROOT_TITLE,
        "description": docs.root_description(b),
        "updated": b.updated,
        "links": [
            {"rel": "root", "href": "./catalog.json", "type": "application/json", "title": ROOT_TITLE},
            {"rel": "self", "href": f"{PUBLIC}/catalog.json", "type": "application/json"},
            *doc_links(),
            {"rel": "child", "href": "./elevation/collection.json", "type": "application/json",
             "title": COLLECTIONS["elevation"]},
            {"rel": "child", "href": "./tid/collection.json", "type": "application/json",
             "title": COLLECTIONS["tid"]},
            license_link(),
            {"rel": "icon", "href": "./_assets/logo.png", "type": "image/png",
             "title": "Portolan Mirrors logo (the host's)"},
            {"rel": "via", "href": GRID_PAGE, "type": "text/html",
             "title": "GEBCO gridded bathymetry data (original source)"},
            {"rel": "related", "href": COPDEM, "type": "application/json",
             "title": "Copernicus DEM GLO-30 (land only, 30 m), a Portolan catalog"},
            *nav_links("catalog.json"),
        ],
    }


# ------------------------------------------------------------------- build

class Build:
    def __init__(self, state: dict):
        self.state = state
        self.editions = state["editions"]
        self.latest = max(self.editions)
        self.updated = max(ed["built"] for ed in self.editions.values())


def build(from_published: bool = False) -> Build:
    import rustac

    if from_published:
        download_published()
    state = json.loads(STATE_FILE.read_text())
    problems = state_problems(state)
    if problems:
        raise SystemExit(f"{STATE_FILE}: {problems[:6]}")
    b = Build(state)
    for coll in COLLECTIONS:
        cdir = CATALOG / coll
        for sub in cdir.iterdir() if cdir.exists() else []:
            if sub.is_dir() and sub.name != "styles":
                shutil.rmtree(sub)
        rows = []
        for year in sorted(b.editions):
            item = item_for(coll, year, b.editions[year])
            rel = f"{coll}/gebco-{year}/gebco-{year}.json"
            dump(CATALOG / rel, item)
            rows.append(absolute_links(item, rel))
        rustac.write_sync(str(cdir / "items.parquet"), rows)
        ed = b.editions[b.latest]
        styles = ({"default": elevation_style(b.latest, ed)} if coll == "elevation" else
                  {"default": tid_style(b.latest, ed), "relief": tid_relief_style(b.latest, ed)})
        style_paths = {}
        for name, style in styles.items():
            style_paths[name] = cdir / "styles" / f"{name}.json"
            dump(style_paths[name], style)
        write_text(cdir / "README.md", docs.collection_readme(coll, b))
        write_text(cdir / "AGENTS.md", docs.collection_agents(coll, b))
        thumb = cdir / "thumbnail.png"
        if not thumb.exists():
            raise SystemExit(f"{thumb} is missing; run tools/make_visuals.py")
        c = collection_for(coll, b, thumb, style_paths)
        pq = cdir / "items.parquet"
        c["assets"]["items"].update({"file:size": pq.stat().st_size,
                                     "file:checksum": multihash(md5_file(pq))})
        dump(cdir / "collection.json", c)
        print(f"{coll}: {len(rows)} item(s)", flush=True)
    dump(CATALOG / "catalog.json", root_catalog(b))
    write_text(CATALOG / "README.md", docs.root_readme(b))
    write_text(CATALOG / "AGENTS.md", docs.root_agents(b))
    return b


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--from-published", action="store_true",
                    help="download the state from the bucket's sync/ folder first")
    args = ap.parse_args()
    build(args.from_published)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
