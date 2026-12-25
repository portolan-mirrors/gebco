# GEBCO Grid: Type Identifier (TID), source of each cell, 15 arc-second

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/gebco/tid/collection.json) · [Source repository](https://github.com/portolan-mirrors/gebco) · [Report a problem](https://github.com/portolan-mirrors/gebco/issues) · [Hosting repository](https://source.coop/portolan-mirrors/gebco)

Which parts of the GEBCO grid were measured, and which were predicted or interpolated? GEBCO:
"The TID grid identifies the type of source data that the corresponding grid cells in the
GEBCO Grid are based on." Editions mirrored: 2025, 2026; the current one belongs to the
[GEBCO_2026 Grid](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2026-grid).

## Files

| Asset | What | Size | Host |
|---|---|---:|---|
| `data` | TID codes, Byte COG with GEBCO's colours as its palette | 119 MB | this mirror |
| `source-geotiff` | BODC's eight GeoTIFF tiles (zip), the file converted | 96 MB | CEDA |
| `source-netcdf` | BODC's netCDF | 3.73 GB | CEDA |
| `documentation`, `terms-of-use`, `contributors` | GEBCO's grid documentation and terms (PDF), and BODC's dataset metadata record: authors, organisations, contributors, abstract (CSV) | under 1 MB | CEDA |

BODC's tiles are uncompressed Int8 GeoTIFFs, not COGs. The mirror mosaics them into one Byte
COG: the codes 0 to 72 and the nodata 127 are the same bytes in both types, and all
3,732,480,000 cells were compared with the tiles (0 differ).

## Codes

From the [GEBCO_2026 Grid page](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2026-grid). The share of cells is derived from the
COG (every cell counted). The colours are those of GEBCO's own colour-coded TID map, the WMS
layer `GEBCO_LATEST_TID_2` ([capabilities](https://wms.gebco.net/mapserv?request=GetCapabilities&service=WMS&version=1.3.0)), read back from that layer at a cell
of each code; it draws codes 40 and 41 at 60 % opacity.

| Code | Group | Meaning | Colour | Share of cells |
|---:|---|---|---|---:|
| 0 | Land | Land: Land. | `#ffebba` | 23.7 % |
| 10 | Direct measurement | Singlebeam: Depth value collected by a single beam echo-sounder. | `#b57db5` | 0.4 % |
| 11 | Direct measurement | Multibeam: Depth value collected by a multibeam echo-sounder. | `#e60000` | 17.1 % |
| 12 | Direct measurement | Seismic: Depth value collected by seismic methods. | `#739450` | 0.076 % |
| 13 | Direct measurement | Isolated sounding: Depth value that is not part of a regular survey or trackline. | `#a87000` | 0.009 % |
| 14 | Direct measurement | ENC sounding: Depth value extracted from an Electronic Navigation Chart (ENC). | `#ffa6d6` | 0.012 % |
| 15 | Direct measurement | Lidar: Depth derived from a bathymetric lidar sensor. | `#baff73` | 0.020 % |
| 16 | Direct measurement | Optical: Depth measured by optical light sensor. | `#004da8` | 0.3 % |
| 17 | Direct measurement | Combination of direct measurement methods: Combination of direct measurement methods. | `#ffff00` | 2.7 % |
| 40 | Indirect measurement | Predicted from satellite-derived gravity: Depth value is an interpolated value guided by satellite-derived gravity data. | `#e1e1e1` at 60 % opacity | 30.8 % |
| 41 | Indirect measurement | Interpolated by a computer algorithm: Depth value is an interpolated value based on a computer algorithm (e.g. Generic Mapping Tools). | `#94c1bf` at 60 % opacity | 14.0 % |
| 42 | Indirect measurement | Digital bathymetric contours from charts: Depth value taken from a bathymetric contour data set. | `#e69800` | 0.037 % |
| 43 | Indirect measurement | Digital bathymetric contours from ENCs: Depth value taken from bathymetric contours from an Electronic Navigation Chart (ENC). | `#ff73df` | 0.008 % |
| 44 | Indirect measurement | Soundings in a gravity-guided grid: Depth value at this location is based on bathymetric depths from multiple sources including measured and derived data and included within a gridded data set where interpolation between sounding points is guided by satellite-derived gravity data. | `#55ff00` | 0.7 % |
| 45 | Indirect measurement | Predicted from helicopter or flight-derived gravity: Predicted based on helicopter/flight-derived gravity data. | `#ffcc1c` | 0.3 % |
| 46 | Indirect measurement | Grounded iceberg draft: Depth estimated by calculating the draft of a grounded iceberg using satellite-derived freeboard measurement. | `#c8d21c` | < 0.001 % |
| 47 | Indirect measurement | Grounded Argo float: Depth derived from grounded Argo float data. | `#d2831b` | < 0.001 % |
| 48 | Indirect measurement | Animal-borne data logger: Depth measured by animal-borne data loggers. | `#ccd21b` | 0.002 % |
| 70 | Unknown | Pre-generated grid: Depth value is taken from a pre-generated grid that is based on mixed source data types, e.g. single beam, multibeam, interpolation etc. | `#293c63` | 9.8 % |
| 71 | Unknown | Unknown source: Depth value from an unknown source. | `#00eb79` | < 0.001 % |
| 72 | Unknown | Steering points: Depth value used to constrain the grid in areas of poor data coverage. | `#a3ff8a` | 0.002 % |

## Quickstart: the source of a cell

```python
import rasterio
with rasterio.open("https://data.source.coop/portolan-mirrors/gebco/tid/gebco-2026/gebco_2026_tid.tif") as src:
    print(next(src.sample([(142.20625, 11.335417)]))[0])
```

<!-- output -->
```text
11
```

Code 11 is multibeam: the source type of the deepest cell of the [elevation grid](../elevation/README.md).

```sql
INSTALL httpfs; LOAD httpfs;
SELECT id, datetime, assets.data.href AS cog, assets.data."file:size" AS bytes
FROM read_parquet('https://data.source.coop/portolan-mirrors/gebco/tid/items.parquet')
ORDER BY datetime DESC;
```

## Use and limits

- **A source type, not an accuracy.** A code says what kind of data a cell is based on, not
  how good that data is. GEBCO publishes no per-cell uncertainty, and the TID grid does not
  say when or by whom a cell was surveyed.
- **Overviews take the majority.** The COG's internal overviews and the collection overview
  are mode-resampled, so sparse tracklines (10, 11) vanish at small scales and counts from a
  coarse level are biased. Read the full-resolution level to count cells.
- **Measured is a share of the ocean.** Land is code 0; divide by the non-land cells, as the
  agent guide's recipe does, for the measured share of the sea floor.
- **Not for navigation.** GEBCO's disclaimer: "The GEBCO Grid should NOT be used for navigation or for any other purpose involving safety at sea."

## License and citation

Public domain under GEBCO's [terms of use](https://www.gebco.net/data-products/gridded-bathymetry/terms-of-use), with attribution requested;
the [catalog README](../README.md#license-and-terms) quotes the terms and explains the STAC
`license` value. Cite ([the GEBCO_2026 Grid page](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2026-grid)):

> GEBCO Bathymetric Compilation Group 2026 (2026). The GEBCO_2026 Grid - a continuous terrain model for oceans and land at 15 arc-second intervals. NERC EDS British Oceanographic Data Centre NOC. doi:10.5285/4f68d5c7-45eb-f999-e063-7086abc036fa

## Related

- [Elevation](../elevation/README.md), on the same grid. The `relief` style draws these codes
  over its hill-shaded picture.
