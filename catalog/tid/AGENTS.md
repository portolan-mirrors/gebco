# Agent guide: GEBCO Grid: Type Identifier (TID), source of each cell, 15 arc-second

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/gebco/tid/collection.json) · [Source repository](https://github.com/portolan-mirrors/gebco) · [Report a problem](https://github.com/portolan-mirrors/gebco/issues) · [Hosting repository](https://source.coop/portolan-mirrors/gebco)

## Facts a query needs

- One item per edition, id `gebco-<year>` (2025, 2026), on the elevation grid: EPSG:4326,
  86,400 x 43,200 cells of 1/240 degree, origin -180, 90.
- `data`: `https://data.source.coop/portolan-mirrors/gebco/tid/gebco-2026/gebco_2026_tid.tif`. Byte, nodata 127 (absent), palette embedded. The codes are in
  `classification:classes` and in the collection README. 0 is land; 10 to 17 direct
  measurements; 40 to 48 indirect; 70 to 72 unknown or pre-generated.
- Overviews are mode-resampled: a coarse read over-represents the majority code of each
  block. Read the full-resolution level for counts.

## Recipes (run against the published files)

The share of measured cells in a window (the Gulf of Mexico):

```python
import numpy as np, rasterio
from rasterio.windows import from_bounds
with rasterio.open("https://data.source.coop/portolan-mirrors/gebco/tid/gebco-2026/gebco_2026_tid.tif") as src:
    tid = src.read(1, window=from_bounds(-98.0, 18.0, -80.0, 31.0, src.transform))
measured = np.isin(tid, list(range(10, 18))).sum() / (tid != 0).sum()
print(round(float(measured) * 100, 1))
```

<!-- output -->
```text
40.9
```

```sql
INSTALL httpfs; LOAD httpfs;
SELECT id, datetime, assets.data.href AS cog, assets.data."file:size" AS bytes
FROM read_parquet('https://data.source.coop/portolan-mirrors/gebco/tid/items.parquet')
ORDER BY datetime DESC;
```

## Provenance

`tools/convert.py` in [https://github.com/portolan-mirrors/gebco](https://github.com/portolan-mirrors/gebco). Citation: GEBCO Bathymetric Compilation Group 2026 (2026). The GEBCO_2026 Grid - a continuous terrain model for oceans and land at 15 arc-second intervals. NERC EDS British Oceanographic Data Centre NOC. doi:10.5285/4f68d5c7-45eb-f999-e063-7086abc036fa
