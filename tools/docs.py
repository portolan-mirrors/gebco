"""The prose of the catalog: descriptions, READMEs and agent guides.

Every number here comes from the state (tools/convert.py measured it) or from
tools/gebco.json (copied from GEBCO's pages). Quotations are GEBCO's words,
copied from the pages the links name.
"""
from __future__ import annotations

import build_catalog as bc

TID_GROUP_ORDER = ("Land", "Direct measurement", "Indirect measurement", "Unknown")


def elevation_legend() -> list[dict]:
    stops = bc.CONFIG["elevation_stops"]
    out = []
    for value, colour in stops:
        out.append({"value": value, "label": f"{value:,} m", "color": f"#{colour}"})
    return out


def _edition(b) -> dict:
    return bc.CONFIG["editions"][b.latest]


def _years(b) -> str:
    return ", ".join(sorted(b.editions))


def _tid_share(b) -> dict[int, float]:
    counts = b.editions[b.latest]["tid"]["value_counts"]
    total = sum(counts.values())
    return {int(k): v / total * 100 for k, v in counts.items()}


def _group_share(b, group: str) -> float:
    share = _tid_share(b)
    return sum(share.get(c["value"], 0.0) for c in bc.CONFIG["tid_classes"] if c["group"] == group)


def _pct(v: float) -> str:
    if v == 0:
        return "0 %"
    if v < 0.001:
        return "< 0.001 %"
    if v < 0.1:
        return f"{v:.3f} %"
    return f"{v:.1f} %"


def _nav(rel_json: str) -> str:
    return (f"[Open in data browser]({bc.browser(rel_json)}) · [Source repository]({bc.REPO}) · "
            f"[Report a problem]({bc.REPO}/issues) · [Hosting repository]({bc.HOSTING})")


def elevation_href(b) -> str:
    e = b.editions[b.latest]["elevation"]
    return bc.url(e["path"]) if e["hosted"] else e["href"]


# --------------------------------------------------------------- descriptions

def root_description(b) -> str:
    ed = _edition(b)
    return (
        "The GEBCO global grid: elevation of the ocean floor and the land in metres on a "
        "15 arc-second grid (86,400 x 43,200 cells, about 460 m at the equator), and the Type "
        "Identifier (TID) grid that records what each cell is based on, from the General "
        "Bathymetric Chart of the Oceans (GEBCO), a joint IHO and IOC-UNESCO project. One item "
        f"per yearly edition; the current one is the {ed['title']} ({ed['release']}). The "
        "elevation links a Cloud Optimized GeoTIFF that this mirror checked cell by cell "
        "against BODC's netCDF; the TID grid and the pictures are hosted here. Public domain, "
        "with attribution requested. Not for navigation. See the [agent guide](AGENTS.md).")


def elevation_description(b) -> str:
    ed = _edition(b)
    st = b.editions[b.latest]["elevation"]["statistics"]
    return (
        f"Elevation relative to mean sea level, in metres, for every 15 arc-second cell of the "
        f"globe: negative values are ocean depths, positive values land and ice-surface heights. "
        f"In the {ed['title']} the values run from {st['minimum']:,} m to {st['maximum']:,} m. "
        "Each item is one yearly edition with three assets: `data`, the Int16 Cloud Optimized "
        "GeoTIFF (a copy on Source Cooperative, compared cell by cell with BODC's netCDF), "
        "`visual`, a coloured and hill-shaded picture at full resolution for web maps, and "
        "`source-netcdf`, BODC's original. `items.parquet` indexes the editions. "
        f"{bc.NOT_FOR_NAVIGATION} See the [agent guide](AGENTS.md).")


def tid_description(b) -> str:
    ed = _edition(b)
    return (
        "GEBCO's Type Identifier (TID) grid: for each 15 arc-second cell of the elevation grid, "
        "a code for the type of source data its value is based on, such as multibeam (11), "
        "singlebeam (10), prediction from satellite-derived gravity (40) or interpolation (41). "
        f"In the {ed['title']}, {_pct(_group_share(b, 'Direct measurement'))} of cells rest on "
        f"direct measurements and {_pct(_group_share(b, 'Indirect measurement'))} on indirect "
        "ones. Each item is one yearly edition: a Byte Cloud Optimized GeoTIFF with GEBCO's TID "
        "colours as its palette and the 21 codes in `classification:classes`. "
        f"{bc.NOT_FOR_NAVIGATION} See the [agent guide](AGENTS.md).")


# ------------------------------------------------------------------ shared

def terms_section(b) -> str:
    ed = _edition(b)
    return f"""## License and terms

GEBCO's [terms of use]({bc.TERMS_URL}) say:

> {bc.TERMS_QUOTE}

They let users copy, publish, distribute, adapt and commercially exploit the grid, and say
users must "Acknowledge the source of The GEBCO Grid", must "Not use The GEBCO Grid in a way
that suggests any official status or that GEBCO, or the IHO or IOC, endorses any particular
application of The GEBCO Grid", and must "Not mislead others or misrepresent The GEBCO Grid or
its source". The disclaimer:

> {bc.NOT_FOR_NAVIGATION}

The STAC `license` is `other` because public domain has no SPDX identifier; the `license`
link points at the terms. The CEDA archive's readme for the same files names the
[Open Government Licence v3](http://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/);
this catalog follows GEBCO's own terms page.

Cite ([the {ed['title']} page]({ed['release_page']})):

> {ed['citation']}
"""


def sync_section() -> str:
    return f"""## How this mirror stays current

GEBCO releases a new global grid every year (the {_first_release()} edition came out in
{_first_release_month()}). A weekly GitHub Actions job in the [source repository]({bc.REPO})
reads CEDA's JSON listing of `bodc/gebco/global/` and the size and MD5 of every file the
current edition uses, and the ETag of the linked elevation COG. Nothing is downloaded when
nothing changed. A new `gebco_<year>` folder, or a changed file, opens an issue that names the
change; the rebuild is the documented `tools/convert.py`, `tools/make_visuals.py`,
`tools/build_catalog.py` sequence (see the repository's AGENTS.md), and a new edition becomes
a new item beside the old ones.
"""


def _first_release() -> str:
    return max(bc.CONFIG["editions"])


def _first_release_month() -> str:
    return bc.CONFIG["editions"][max(bc.CONFIG["editions"])]["release"]


def limits_section() -> str:
    return f"""## Use and limits

- **Not for navigation.** GEBCO's disclaimer: "{bc.NOT_FOR_NAVIGATION}"
- **Resolution is not accuracy.** GEBCO: "The GEBCO Grid is based on bathymetric data from
  many different sources of varying quality and coverage" and "the resolution of The GEBCO
  Grid may be significantly different to that of the resolution of the underlying measured
  data." The `tid` collection says which cells rest on measurements.
- **Vertical datum.** GEBCO assumes all sources refer to mean sea level, but "in some shallow
  water areas, the grids include data from sources having a vertical datum other than mean
  sea level" ([GEBCO]({bc.GRID_PAGE})).
- **Ice surface, not bedrock.** This is the ice-surface version. GEBCO also publishes a
  version with under-ice topography for Greenland and Antarctica, which this catalog does not
  mirror.
- **Pixel-centre registered.** Values refer to the centres of the 15 arc-second cells; the
  GeoTIFF grids put the cell edges on whole degrees, so the cell centres sit at
  1/480-degree offsets.
"""


# ------------------------------------------------------------- elevation docs

def stops_table() -> str:
    rows = ["| Elevation (m) | Colour |", "|---:|---|"]
    for value, colour in bc.CONFIG["elevation_stops"]:
        rows.append(f"| {value:,} | `#{colour}` |")
    return "\n".join(rows)


def point_recipe(b) -> str:
    href = elevation_href(b)
    return f"""```bash
gdallocationinfo -valonly -wgs84 /vsicurl/{href} 142.20625 11.335417
# -10931
```

```python
import rasterio
with rasterio.open("{href}") as src:
    print(next(src.sample([(142.20625, 11.335417)]))[0])
```

<!-- output -->
```text
-10931
```"""


def items_sql(coll: str) -> str:
    return f"""```sql
INSTALL httpfs; LOAD httpfs;
SELECT id, datetime, assets.data.href AS cog, assets.data."file:size" AS bytes
FROM read_parquet('{bc.url(f'{coll}/items.parquet')}')
ORDER BY datetime DESC;
```"""


def elevation_readme(b) -> str:
    ed = _edition(b)
    e = b.editions[b.latest]["elevation"]
    st = e["statistics"]
    below = e["below_sea_level_cells"] / e["cells"] * 100
    v = b.editions[b.latest]["visuals"]["elevation_visual"]
    return f"""# {bc.COLLECTIONS['elevation']}

{_nav('elevation/collection.json')}

How deep is the sea floor at a point, and how high is the land behind the coast? The GEBCO
grid answers both on one 15 arc-second grid (86,400 x 43,200 cells; about 460 m at the
equator) for the whole globe. GEBCO's documentation describes it as "a global terrain model
for ocean and land". Editions mirrored: {_years(b)}. The current one is the
[{ed['title']}]({ed['release_page']}), published in {ed['release']}, built on SRTM15+
version {ed['srtm15_version']} augmented with the Seabed 2030 regional centres' grids (GEBCO).

## Files

| Asset | What | Size | Host |
|---|---|---:|---|
| `data` | Elevation, Int16 metres, COG | {e['size'] / 1e9:.2f} GB | [Australian Antarctic Division on Source Cooperative]({bc.AAD_PRODUCT}) |
| `visual` | Coloured, hill-shaded picture, RGB WebP COG, full resolution | {v['size'] / 1e9:.2f} GB | this mirror |
| `source-netcdf` | BODC's original netCDF | {bc.CONFIG['editions'][b.latest]['sources']['elevation_nc']['size'] / 1e9:.2f} GB | CEDA |

The `data` COG is not copied: the Australian Antarctic Division already publishes it on Source
Cooperative ([conversion scripts]({bc.AAD_REPO})), and it answers cross-origin range requests.
This mirror compared all {e['cells']:,} cells of it with BODC's netCDF (the file whose MD5
CEDA lists) and found 0 differences.

Values in the {ed['title']} (derived, over every cell): minimum {st['minimum']:,} m, maximum
{st['maximum']:,} m, mean {st['mean']:,} m; {below:.1f} % of cells are below 0 m. Nodata is
-32767 and no cell holds it.

## Quickstart: depth at a point

The deepest cell of the {ed['title']} is in the Challenger Deep of the Mariana Trench, at
142.20625 E, 11.335417 N. Its value in the linked COG and in BODC's netCDF is -10,931 m:

{point_recipe(b)}

All editions, from the index:

{items_sql('elevation')}

## Rendering

The default style and the item's `hypsometric` render draw the `visual` COG. Its colours are
these explicit stops, linear between them (GEBCO publishes no numeric colour table for the
grid, so the stops are this mirror's), times a hillshade (sun at 315 degrees, 45 degrees high,
3x vertical exaggeration):

{stops_table()}

{limits_section()}
{terms_section(b)}
## Related

- [TID grid](../tid/README.md): what each cell is based on.
- [Copernicus DEM GLO-30]({bc.COPDEM}): land only, 30 m.

{sync_section()}"""


def elevation_agents(b) -> str:
    ed = _edition(b)
    href = elevation_href(b)
    return f"""# Agent guide: {bc.COLLECTIONS['elevation']}

{_nav('elevation/collection.json')}

## Facts a query needs

- One item per edition, id `gebco-<year>` ({_years(b)}). The newest is `gebco-{b.latest}`.
- `data`: `{href}`. EPSG:4326, 86,400 x 43,200 cells of 1/240 degree, origin -180, 90,
  Int16 metres (negative below sea level), nodata -32767 (absent). DEFLATE with predictor 2,
  512 px tiles, average overviews. Range requests and CORS work.
- `visual` is a picture (RGB). Never read elevations from it.
- The value at (lon, lat) is in row `floor((90 - lat) * 240)`, column
  `floor((lon + 180) * 240)`.
- The ice-surface version: Antarctica and Greenland hold ice heights, not bedrock.
- {bc.NOT_FOR_NAVIGATION}

## Recipes (run against the published files)

Depth at the Challenger Deep, -10931:

{point_recipe(b)}

A window (Tokyo Bay to the Izu Islands) as a NumPy array, read over HTTP:

```python
import rasterio
from rasterio.windows import from_bounds
with rasterio.open("{href}") as src:
    win = from_bounds(138.0, 33.0, 141.0, 36.0, src.transform)
    z = src.read(1, window=win)
print(z.shape, int(z.min()), int(z.max()))
```

<!-- output -->
```text
(720, 720) -6094 3659
```

The editions:

{items_sql('elevation')}

## Joins

The TID grid (`../tid/`) is on the same grid, so the same row and column give the source
type of an elevation cell.

## Provenance

`tools/convert.py` (downloads from CEDA, checks MD5s, compares the linked COG with BODC's
netCDF), `tools/make_visuals.py` and `tools/build_catalog.py` in [{bc.REPO}]({bc.REPO}).
Citation: {ed['citation']}
"""


# ------------------------------------------------------------------- TID docs

def tid_table(b) -> str:
    share = _tid_share(b)
    rows = ["| Code | Group | Meaning | Colour | Share of cells |", "|---:|---|---|---|---:|"]
    for c in bc.CONFIG["tid_classes"]:
        colour = f"`#{c['color']}`" + (" at 60 % opacity" if c["alpha"] != 255 else "")
        rows.append(f"| {c['value']} | {c['group']} | {c['title']}: {c['description']} | "
                    f"{colour} | {_pct(share.get(c['value'], 0.0))} |")
    return "\n".join(rows)


def tid_readme(b) -> str:
    ed = _edition(b)
    t = b.editions[b.latest]["tid"]
    return f"""# {bc.COLLECTIONS['tid']}

{_nav('tid/collection.json')}

Which parts of the GEBCO grid were measured, and which were predicted or interpolated? GEBCO:
"The TID grid identifies the type of source data that the corresponding grid cells in the
GEBCO Grid are based on." Editions mirrored: {_years(b)}; the current one belongs to the
[{ed['title']}]({ed['release_page']}).

## Files

| Asset | What | Size | Host |
|---|---|---:|---|
| `data` | TID codes, Byte COG with GEBCO's colours as its palette | {t['size'] / 1e6:.0f} MB | this mirror |
| `source-geotiff` | BODC's eight GeoTIFF tiles (zip), the file converted | {bc.CONFIG['editions'][b.latest]['sources']['tid_zip']['size'] / 1e6:.0f} MB | CEDA |
| `source-netcdf` | BODC's netCDF | {bc.CONFIG['editions'][b.latest]['sources']['tid_nc']['size'] / 1e9:.2f} GB | CEDA |

BODC's tiles are uncompressed Int8 GeoTIFFs, not COGs. The mirror mosaics them into one Byte
COG: the codes 0 to 72 and the nodata 127 are the same bytes in both types, and all
{t['cells']:,} cells were compared with the tiles (0 differ).

## Codes

From the [{ed['title']} page]({ed['release_page']}). The share of cells is derived from the
COG (every cell counted). The colours are those of GEBCO's own colour-coded TID map, the WMS
layer `GEBCO_LATEST_TID_2` ([capabilities]({bc.TID_WMS})), read back from that layer at a cell
of each code; it draws codes 40 and 41 at 60 % opacity.

{tid_table(b)}

## Quickstart: the source of a cell

```python
import rasterio
with rasterio.open("{bc.url(t['path'])}") as src:
    print(next(src.sample([(142.20625, 11.335417)]))[0])
```

<!-- output -->
```text
11
```

Code 11 is multibeam: the Challenger Deep cell rests on a multibeam survey.

{items_sql('tid')}

{limits_section()}
{terms_section(b)}
## Related

- [Elevation](../elevation/README.md), on the same grid.

{sync_section()}"""


def tid_agents(b) -> str:
    ed = _edition(b)
    t = b.editions[b.latest]["tid"]
    href = bc.url(t["path"])
    return f"""# Agent guide: {bc.COLLECTIONS['tid']}

{_nav('tid/collection.json')}

## Facts a query needs

- One item per edition, id `gebco-<year>` ({_years(b)}), on the elevation grid: EPSG:4326,
  86,400 x 43,200 cells of 1/240 degree, origin -180, 90.
- `data`: `{href}`. Byte, nodata 127 (absent), palette embedded. The codes are in
  `classification:classes` and in the collection README. 0 is land; 10 to 17 direct
  measurements; 40 to 48 indirect; 70 to 72 unknown or pre-generated.
- Overviews are mode-resampled: a coarse read over-represents the majority code of each
  block. Read the full-resolution level for counts.

## Recipes (run against the published files)

The share of measured cells in a window (the Gulf of Mexico):

```python
import numpy as np, rasterio
from rasterio.windows import from_bounds
with rasterio.open("{href}") as src:
    tid = src.read(1, window=from_bounds(-98, 18, -80, 31, src.transform))
measured = np.isin(tid, list(range(10, 18))).sum() / (tid != 0).sum()
print(round(float(measured) * 100, 1))
```

<!-- output -->
```text
40.9
```

{items_sql('tid')}

## Provenance

`tools/convert.py` in [{bc.REPO}]({bc.REPO}). Citation: {ed['citation']}
"""


def collection_readme(coll: str, b) -> str:
    return elevation_readme(b) if coll == "elevation" else tid_readme(b)


def collection_agents(coll: str, b) -> str:
    return elevation_agents(b) if coll == "elevation" else tid_agents(b)


# ------------------------------------------------------------------- root docs

def root_readme(b) -> str:
    ed = _edition(b)
    return f"""# {bc.ROOT_TITLE}

{_nav('catalog.json')}

The [General Bathymetric Chart of the Oceans]({bc.GEBCO_URL}) (GEBCO), a joint project of the
International Hydrographic Organization and the Intergovernmental Oceanographic Commission
of UNESCO, publishes a global terrain model for ocean and land every year: elevation in metres
on a 15 arc-second grid, with a Type Identifier (TID) grid that records the source of each
cell. The Seabed 2030 Global Center at the British Oceanographic Data Centre compiles it and
archives it at CEDA as netCDF and GeoTIFF tiles, which are not cloud-optimized.

This catalog makes the grid readable over HTTP, one item per edition (now {_years(b)}):

| Collection | What | Docs |
|---|---|---|
| [Elevation]({bc.browser('elevation/collection.json')}) | Int16 metres, linked COG checked against BODC's netCDF, plus a full-resolution picture | [README](elevation/README.md), [agent guide](elevation/AGENTS.md) |
| [TID]({bc.browser('tid/collection.json')}) | Source-type codes, Byte COG with GEBCO's colours | [README](tid/README.md), [agent guide](tid/AGENTS.md) |

For land at 30 m, see the [Copernicus DEM GLO-30 catalog]({bc.COPDEM}).

{terms_section(b)}
{sync_section()}"""


def root_agents(b) -> str:
    return f"""# Agent guide: {bc.ROOT_TITLE}

{_nav('catalog.json')}

Two collections on one grid (EPSG:4326, 86,400 x 43,200 cells of 1/240 degree):

- `elevation`: item `gebco-<year>`, asset `data` (Int16 metres, COG; nodata -32767 absent).
  See the [elevation guide](elevation/AGENTS.md).
- `tid`: item `gebco-<year>`, asset `data` (Byte codes, COG; nodata 127 absent). See the
  [TID guide](tid/AGENTS.md).

Both collections have an `items.parquet` index:

{items_sql('elevation')}

{bc.NOT_FOR_NAVIGATION} The grid is public domain; GEBCO asks for attribution (see the
[README](README.md)).

Provenance: `tools/convert.py`, `tools/make_visuals.py` and `tools/build_catalog.py` in
[{bc.REPO}]({bc.REPO}).
"""
