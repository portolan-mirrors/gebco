# Agent guide: GEBCO global bathymetry and land elevation grids

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/gebco/catalog.json) · [Source repository](https://github.com/portolan-mirrors/gebco) · [Report a problem](https://github.com/portolan-mirrors/gebco/issues) · [Hosting repository](https://source.coop/portolan-mirrors/gebco)

Two collections on one grid (EPSG:4326, 86,400 x 43,200 cells of 1/240 degree):

- `elevation`: item `gebco-<year>`, asset `data` (Int16 metres, COG; nodata -32767 absent).
  See the [elevation guide](elevation/AGENTS.md).
- `tid`: item `gebco-<year>`, asset `data` (Byte codes, COG; nodata 127 absent). See the
  [TID guide](tid/AGENTS.md).

Both collections have an `items.parquet` index:

```sql
INSTALL httpfs; LOAD httpfs;
SELECT id, datetime, assets.data.href AS cog, assets.data."file:size" AS bytes
FROM read_parquet('https://data.source.coop/portolan-mirrors/gebco/elevation/items.parquet')
ORDER BY datetime DESC;
```

The GEBCO Grid should NOT be used for navigation or for any other purpose involving safety at sea. The grid is public domain; GEBCO asks for attribution (see the
[README](README.md)).

Provenance: `tools/convert.py`, `tools/make_visuals.py` and `tools/build_catalog.py` in
[https://github.com/portolan-mirrors/gebco](https://github.com/portolan-mirrors/gebco).
