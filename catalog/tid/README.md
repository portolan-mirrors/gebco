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

Code 11 is multibeam: the Challenger Deep cell rests on a multibeam survey.

```sql
INSTALL httpfs; LOAD httpfs;
SELECT id, datetime, assets.data.href AS cog, assets.data."file:size" AS bytes
FROM read_parquet('https://data.source.coop/portolan-mirrors/gebco/tid/items.parquet')
ORDER BY datetime DESC;
```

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

- [Elevation](../elevation/README.md), on the same grid.

## How this mirror stays current

GEBCO releases a new global grid every year (the 2026 edition came out in
April 2026). A weekly GitHub Actions job in the [source repository](https://github.com/portolan-mirrors/gebco)
reads CEDA's JSON listing of `bodc/gebco/global/` and the size and MD5 of every file the
current edition uses, and the ETag of the linked elevation COG. Nothing is downloaded when
nothing changed. A new `gebco_<year>` folder, or a changed file, opens an issue that names the
change; the rebuild is the documented `tools/convert.py`, `tools/make_visuals.py`,
`tools/build_catalog.py` sequence (see the repository's AGENTS.md), and a new edition becomes
a new item beside the old ones.
