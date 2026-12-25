# Agent guide: GEBCO Grid: elevation of ocean and land, 15 arc-second

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/gebco/elevation/collection.json) · [Source repository](https://github.com/portolan-mirrors/gebco) · [Report a problem](https://github.com/portolan-mirrors/gebco/issues) · [Hosting repository](https://source.coop/portolan-mirrors/gebco)

## Facts a query needs

- One item per edition, id `gebco-<year>` (2025, 2026). The newest is `gebco-2026`.
- `data`: `https://data.source.coop/ausantarctic/gebco/GEBCO_2026.tif`. EPSG:4326, 86,400 x 43,200 cells of 1/240 degree, origin -180, 90,
  Int16 metres (negative below sea level), nodata -32767 (absent). DEFLATE with predictor 2,
  512 px tiles, average overviews. Range requests and CORS work.
- `visual` is a picture (RGB). Never read elevations from it.
- The value at (lon, lat) is in row `floor((90 - lat) * 240)`, column
  `floor((lon + 180) * 240)`.
- The ice-surface version: Antarctica and Greenland hold ice heights, not bedrock.
- The GEBCO Grid should NOT be used for navigation or for any other purpose involving safety at sea.

## Recipes (run against the published files)

Depth at the Challenger Deep, -10931:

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

A window (Tokyo Bay to the Izu Islands) as a NumPy array, read over HTTP:

```python
import rasterio
from rasterio.windows import from_bounds
with rasterio.open("https://data.source.coop/ausantarctic/gebco/GEBCO_2026.tif") as src:
    win = from_bounds(138.0, 33.0, 141.0, 36.0, src.transform)
    z = src.read(1, window=win)
print(z.shape, int(z.min()), int(z.max()))
```

<!-- output -->
```text
(720, 720) -6094 3659
```

The editions:

```sql
INSTALL httpfs; LOAD httpfs;
SELECT id, datetime, assets.data.href AS cog, assets.data."file:size" AS bytes
FROM read_parquet('https://data.source.coop/portolan-mirrors/gebco/elevation/items.parquet')
ORDER BY datetime DESC;
```

## Joins

The TID grid (`../tid/`) is on the same grid, so the same row and column give the source
type of an elevation cell.

## Provenance

`tools/convert.py` (downloads from CEDA, checks MD5s, compares the linked COG with BODC's
netCDF), `tools/make_visuals.py` and `tools/build_catalog.py` in [https://github.com/portolan-mirrors/gebco](https://github.com/portolan-mirrors/gebco).
Citation: GEBCO Bathymetric Compilation Group 2026 (2026). The GEBCO_2026 Grid - a continuous terrain model for oceans and land at 15 arc-second intervals. NERC EDS British Oceanographic Data Centre NOC. doi:10.5285/4f68d5c7-45eb-f999-e063-7086abc036fa
