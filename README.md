# GEBCO global bathymetry grids (Portolan mirror)

A git-backed [Portolan](https://www.portolan-sdi.org/) catalog of the
[GEBCO](https://www.gebco.net/) global grid: elevation of ocean and land and the
Type Identifier (TID) grid, at 15 arc-seconds, one item per yearly edition.

- Catalog: <https://data.source.coop/portolan-mirrors/gebco/catalog.json>
- Data browser: <https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/gebco/catalog.json>
- Hosting: <https://source.coop/portolan-mirrors/gebco>
- Tracking issue: [portolan-data#105](https://github.com/portolan-sdi/portolan-data/issues/105)
- Contact: nissim@radiant.earth

The GEBCO Grid is in the public domain; GEBCO asks for attribution. It
"should NOT be used for navigation or for any other purpose involving safety
at sea" ([terms](https://www.gebco.net/data-products/gridded-bathymetry/terms-of-use)).

The published README and agent guide are in [catalog/](catalog/README.md).
How the mirror is built, published and kept current is in [AGENTS.md](AGENTS.md).

## How this mirror stays current

A weekly GitHub Actions job (`.github/workflows/sync.yml`) compares CEDA's
listing of the GEBCO archive and the linked elevation COGs with the published
state, downloads nothing, and opens an issue when a new edition or a changed
file appears. The rebuild is documented in [AGENTS.md](AGENTS.md#rebuilding-a-new-edition).

The tooling in this repository is under the Apache License 2.0 (`LICENSE`).
