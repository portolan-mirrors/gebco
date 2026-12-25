# GEBCO global bathymetry and land elevation grids

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/gebco/catalog.json) · [Source repository](https://github.com/portolan-mirrors/gebco) · [Report a problem](https://github.com/portolan-mirrors/gebco/issues) · [Hosting repository](https://source.coop/portolan-mirrors/gebco)

The [General Bathymetric Chart of the Oceans](https://www.gebco.net/) (GEBCO), a joint project of the
International Hydrographic Organization and the Intergovernmental Oceanographic Commission
of UNESCO, publishes a global terrain model for ocean and land every year: elevation in metres
on a 15 arc-second grid, with a Type Identifier (TID) grid that records the source of each
cell. The Seabed 2030 Global Center at the British Oceanographic Data Centre compiles it and
archives it at CEDA as netCDF and GeoTIFF tiles, which are not cloud-optimized.

This catalog makes the grid readable over HTTP, one item per edition (now 2025, 2026):

| Collection | What | Docs |
|---|---|---|
| [Elevation](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/gebco/elevation/collection.json) | Int16 metres, linked COG checked against BODC's netCDF, plus a full-resolution picture | [README](elevation/README.md), [agent guide](elevation/AGENTS.md) |
| [TID](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/gebco/tid/collection.json) | Source-type codes, Byte COG with GEBCO's colours | [README](tid/README.md), [agent guide](tid/AGENTS.md) |

For land at 30 m, see the [Copernicus DEM GLO-30 catalog](https://data.source.coop/portolan-mirrors/copernicus-dem/catalog.json).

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

## How this mirror stays current

GEBCO releases a new global grid every year (the 2026 edition came out in
April 2026). A weekly GitHub Actions job in the [source repository](https://github.com/portolan-mirrors/gebco)
reads CEDA's JSON listing of `bodc/gebco/global/` and the size and MD5 of every file the
current edition uses, and the ETag of the linked elevation COG. Nothing is downloaded when
nothing changed. A new `gebco_<year>` folder, or a changed file, opens an issue that names the
change; the rebuild is the documented `tools/convert.py`, `tools/make_visuals.py`,
`tools/build_catalog.py` sequence (see the repository's AGENTS.md), and a new edition becomes
a new item beside the old ones.
