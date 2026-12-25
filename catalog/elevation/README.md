# GEBCO Grid: elevation of ocean and land, 15 arc-second

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/gebco/elevation/collection.json) · [Source repository](https://github.com/portolan-mirrors/gebco) · [Report a problem](https://github.com/portolan-mirrors/gebco/issues) · [Hosting repository](https://source.coop/portolan-mirrors/gebco)

How deep is the sea floor at a point, and how high is the land behind the coast? The GEBCO
grid answers both on one 15 arc-second grid (86,400 x 43,200 cells; about 460 m at the
equator) for the whole globe. GEBCO's documentation describes it as "a global terrain model
for ocean and land". Editions mirrored: 2025, 2026. The current one is the
[GEBCO_2026 Grid](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2026-grid), published in April 2026, built on SRTM15+
version 2.8 augmented with the Seabed 2030 regional centres' grids (GEBCO).

## Files

| Asset | What | Size | Host |
|---|---|---:|---|
| `data` | Elevation, Int16 metres, COG | 3.29 GB | [Australian Antarctic Division on Source Cooperative](https://source.coop/ausantarctic/gebco) |
| `visual` | Coloured, hill-shaded picture, RGB WebP COG, full resolution | 0.44 GB | this mirror |
| `source-netcdf` | BODC's original netCDF | 7.47 GB | CEDA |

The `data` COG is not copied: the Australian Antarctic Division already publishes it on Source
Cooperative ([conversion scripts](https://github.com/AustralianAntarcticDivision/gebco)), and it answers cross-origin range requests.
This mirror compared all 3,732,480,000 cells of it with BODC's netCDF (the file whose MD5
CEDA lists) and found 0 differences.

Values in the GEBCO_2026 Grid (derived, over every cell): minimum -10,931 m, maximum
8,627 m, mean -1,899.29 m; 66.0 % of cells are below 0 m. Nodata is
-32767 and no cell holds it.

## Quickstart: depth at a point

The deepest cell of the GEBCO_2026 Grid is in the Challenger Deep of the Mariana Trench, at
142.20625 E, 11.335417 N. Its value in the linked COG and in BODC's netCDF is -10,931 m:

```bash
gdallocationinfo -valonly -wgs84 /vsicurl/https://data.source.coop/ausantarctic/gebco/GEBCO_2026.tif 142.20625 11.335417
# -10931
```

```python
import rasterio
with rasterio.open("https://data.source.coop/ausantarctic/gebco/GEBCO_2026.tif") as src:
    print(next(src.sample([(142.20625, 11.335417)]))[0])
```

<!-- output -->
```text
-10931
```

All editions, from the index:

```sql
INSTALL httpfs; LOAD httpfs;
SELECT id, datetime, assets.data.href AS cog, assets.data."file:size" AS bytes
FROM read_parquet('https://data.source.coop/portolan-mirrors/gebco/elevation/items.parquet')
ORDER BY datetime DESC;
```

## Rendering

The default style and the item's `hypsometric` render draw the `visual` COG. Its colours are
these explicit stops, linear between them (GEBCO publishes no numeric colour table for the
grid, so the stops are this mirror's), times a hillshade (sun at 315 degrees, 45 degrees high,
3x vertical exaggeration):

| Elevation (m) | Colour |
|---:|---|
| -11,000 | `#08133a` |
| -8,000 | `#0b2457` |
| -6,000 | `#113a7c` |
| -5,000 | `#1a4f97` |
| -4,000 | `#2466ad` |
| -3,000 | `#3480bf` |
| -2,000 | `#4c9acd` |
| -1,000 | `#6fb4d9` |
| -500 | `#8fc8e3` |
| -200 | `#afd9ec` |
| -50 | `#cde8f3` |
| -1 | `#e3f3f8` |
| 0 | `#3c7d3a` |
| 50 | `#5e9a46` |
| 200 | `#8bb35a` |
| 500 | `#c3c97a` |
| 1,000 | `#dcc88a` |
| 1,500 | `#c9a874` |
| 2,000 | `#b08658` |
| 3,000 | `#93694a` |
| 4,000 | `#a1938b` |
| 5,000 | `#d7d2cf` |
| 9,000 | `#ffffff` |

## Use and limits

- **Not for navigation.** GEBCO's disclaimer: "The GEBCO Grid should NOT be used for navigation or for any other purpose involving safety at sea."
- **Resolution is not accuracy.** GEBCO: "The GEBCO Grid is based on bathymetric data from
  many different sources of varying quality and coverage" and "the resolution of The GEBCO
  Grid may be significantly different to that of the resolution of the underlying measured
  data." The `tid` collection says which cells rest on measurements.
- **Vertical datum.** GEBCO assumes all sources refer to mean sea level, but "in some shallow
  water areas, the grids include data from sources having a vertical datum other than mean
  sea level" ([GEBCO](https://www.gebco.net/data-products/gridded-bathymetry-data)).
- **Ice surface, not bedrock.** This is the ice-surface version. GEBCO also publishes a
  version with under-ice topography for Greenland and Antarctica, which this catalog does not
  mirror.
- **Pixel-centre registered.** Values refer to the centres of the 15 arc-second cells; the
  GeoTIFF grids put the cell edges on whole degrees, so the cell centres sit at
  1/480-degree offsets.

## License and terms

GEBCO's [terms of use](https://www.gebco.net/data-products/gridded-bathymetry/terms-of-use) say:

> The GEBCO Grid is placed in the public domain and may be used free of charge. Use of the GEBCO Grid indicates that the user accepts the conditions of use and disclaimer information given below.

They let users copy, publish, distribute, adapt and commercially exploit the grid, and say
users must "Acknowledge the source of The GEBCO Grid", must "Not use The GEBCO Grid in a way
that suggests any official status or that GEBCO, or the IHO or IOC, endorses any particular
application of The GEBCO Grid", and must "Not mislead others or misrepresent The GEBCO Grid or
its source". The disclaimer:

> The GEBCO Grid should NOT be used for navigation or for any other purpose involving safety at sea.

The STAC `license` is `other` because public domain has no SPDX identifier; the `license`
link points at the terms. The CEDA archive's readme for the same files names the
[Open Government Licence v3](http://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/);
this catalog follows GEBCO's own terms page.

Cite ([the GEBCO_2026 Grid page](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2026-grid)):

> GEBCO Bathymetric Compilation Group 2026 (2026). The GEBCO_2026 Grid - a continuous terrain model for oceans and land at 15 arc-second intervals. NERC EDS British Oceanographic Data Centre NOC. doi:10.5285/4f68d5c7-45eb-f999-e063-7086abc036fa

## Related

- [TID grid](../tid/README.md): what each cell is based on.
- [Copernicus DEM GLO-30](https://data.source.coop/portolan-mirrors/copernicus-dem/catalog.json): land only, 30 m.

## How this mirror stays current

GEBCO releases a new global grid every year (the 2026 edition came out in
April 2026). A weekly GitHub Actions job in the [source repository](https://github.com/portolan-mirrors/gebco)
reads CEDA's JSON listing of `bodc/gebco/global/` and the size and MD5 of every file the
current edition uses, and the ETag of the linked elevation COG. Nothing is downloaded when
nothing changed. A new `gebco_<year>` folder, or a changed file, opens an issue that names the
change; the rebuild is the documented `tools/convert.py`, `tools/make_visuals.py`,
`tools/build_catalog.py` sequence (see the repository's AGENTS.md), and a new edition becomes
a new item beside the old ones.
