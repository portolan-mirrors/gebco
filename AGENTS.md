<!-- ops-sync:begin — synced from portolan-sdi/portolan-ops. Edit there, not here. -->
# Portolan agent norms

All agents MUST read this document before starting work, with no exceptions, ever. (Claude Code does not read `AGENTS.md` but imports this file via a one-line `CLAUDE.md`.) Most of this content is synced downstream from `portolan-ops`. Put repo-specific instructions in `AGENTS.md`, never in `CLAUDE.md`, which the sync overwrites.

## Ground rules

Before you start work, read [norms/repos.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/repos.md). Also read each norm the task touches: [norms/ci.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/ci.md) for a workflow or CI change, [norms/prose.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/prose.md) for prose you publish, and [norms/docs.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/docs.md) for docs. The [policies](https://github.com/portolan-sdi/portolan-ops/blob/main/policies/) cover contribution, conduct, AI use, and security. Read the policy a task touches. Report a vulnerability as [SECURITY.md](https://github.com/portolan-sdi/portolan-ops/blob/main/policies/SECURITY.md) says.

The [portolan-spec](https://github.com/portolan-sdi/portolan-spec) repo is the absolute ground truth for the Portolan spec. All other tools are downstream of it.

Before documenting any command, flag, or API, verify that it exists.

Use conventional commits always.

All tickets and PRs MUST follow the [templates](https://github.com/portolan-sdi/portolan-ops/blob/main/templates/).

GitHub applies issue forms only in the web UI. With `gh issue create`, write each form field as a `### <field label>` heading, in the form's order. Include each field the selected form requires. When the form has a Priority field, give one of `P0` to `P3` from the [priority rubric](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/repos.md#priority). Pass the form's type label with `--label`, and pass the body with `--body-file`.

## Org-wide facts

The canonical homepage is <https://www.portolan-sdi.org/>.

Community discussion happens in the [Portolan Google Group](https://groups.google.com/g/portolan) and the [Portolan channel](https://cloudnativegeo.slack.com/archives/C0A1JBH9529) in Cloud-Native Geo Slack. Planning happens in [org-level GitHub projects](https://github.com/orgs/portolan-sdi/projects/1).

Files between `ops-sync` markers are synced from [portolan-ops](https://github.com/portolan-sdi/portolan-ops). They are overwritten on every sync run. To change one, edit it in portolan-ops.

One canonical home per fact. If a value like a color, URL, or policy line exists in portolan-ops, link to it rather than copying it.
<!-- ops-sync:end -->

# GEBCO global bathymetry grids: git-backed Portolan mirror

The tools and the tracked metadata of a Portolan catalog of the GEBCO global
grid (elevation of ocean and land, and the Type Identifier grid), one item per
yearly edition, published to Source Cooperative at
`s3://portolan-mirrors/gebco` and served at
<https://data.source.coop/portolan-mirrors/gebco/catalog.json>.
Tracking issue: [portolan-data#105](https://github.com/portolan-sdi/portolan-data/issues/105).
Contact: nissim@radiant.earth.

BODC publishes each edition in the CEDA archive as netCDF and uncompressed
GeoTIFF tiles, not COGs. This mirror:

- links the elevation COG the Australian Antarctic Division already publishes
  on Source Cooperative (`ausantarctic/gebco/GEBCO_<year>.tif`, CORS and range
  requests work), after comparing every cell with BODC's netCDF;
- hosts a Byte TID COG with GEBCO's colours as its palette, a full-resolution
  RGB picture of the elevation, two 1/16 overviews and the indexes.

### Edit the generator, not its output

`tools/build_catalog.py` (STAC objects, styles) and `tools/docs.py` (READMEs,
agent guides) write everything under `catalog/`. The editions, CEDA paths,
MD5s, TID codes and colours, and the elevation colour stops are in
`tools/gebco.json`. Item JSON and `items.parquet` are git-ignored: built and
published, never committed. The two `thumbnail.png` files are committed
(written by `tools/make_visuals.py`).

### State

`work/state/state.json` records, per edition, the CEDA sources it was built
from (size and MD5; the weekly check compares CEDA's listing with these), the
TID COG (size, MD5, header,
the cell count of every code), the linked elevation COG (size, MD5, ETag,
header, statistics, the cell comparison) and the pictures. It is published at
`sync/state.json`. `tools/build_catalog.py --from-published` rebuilds the tree
from it, so CI needs no data. Never hand-edit the state.

### Publishing

Metadata: `.github/workflows/publish.yml` publishes every push to main (while
it is the tip) with the org's OIDC role; it uploads the catalog only. Data
(TID COGs, pictures) and the state are uploaded from the VM:

```bash
.venv/bin/python tools/upload_data.py --via-proxy --confirm \
  && .venv/bin/python tools/publish.py --via-proxy --confirm \
  && .venv/bin/python tools/publish_state.py --via-proxy --confirm
```

`--via-proxy` writes through the data.source.coop gateway with the AWS
profile `source-coop-proxy` (`credential_process = source-coop creds`). Do not
export `source-coop creds` into the shell: exported keys override the
profile. Order matters: data, then catalog, then state.

### Rebuilding (a new edition)

`.github/workflows/sync.yml` reads CEDA's listing weekly and opens the issue
"GEBCO changed upstream: manual rebuild needed". Rebuild on a machine with
GDAL, about 30 GB of disk and 60 GB of memory:

1. Add the edition to `tools/gebco.json`: title, DOI and citation from its
   gebco.net page, `nominal_datetime` (the netCDF's `date_created`), the CEDA
   folder and each file's path, size and MD5 from CEDA's JSON listing
   (`https://data.ceda.ac.uk/bodc/gebco/global/gebco_<year>/<folder>?json`),
   and `elevation_copy`: the Australian Antarctic Division's
   `GEBCO_<year>.tif` if it exists (check CORS with a ranged GET), else empty,
   and the mirror hosts its own COG. New TID codes go into `tid_classes`, with
   their colour from the `GEBCO_LATEST_TID_2` WMS layer.
2. `python tools/convert.py --year <year>`: downloads from CEDA one file at a
   time (MD5 checked), builds the TID COG and compares it with the tiles, and
   compares the elevation COG with the netCDF, cell by cell, and measures the
   numbers the docs print (`samples`). CEDA is a shared archive: never
   parallelize the downloads. Each derived file has an `<file>.inputs` sidecar
   naming what it was made from (source MD5, palette, the linked copy's ETag),
   so a replaced source rebuilds what depends on it; `--rebuild` forces it.
   The same applies to `tools/make_visuals.py`.
3. `python tools/make_visuals.py --year <year>` (about 5 minutes on 10 cores;
   run it under `systemd-run --user -p MemoryMax=60G`).
4. `python tools/build_catalog.py`, then `python tests/run_all.py`.
5. Measure the upload (`tools/upload_data.py` dry run), publish as above,
   commit the tracked files, and run `tests/test_doc_queries.py`.

### Validation

`python3 tests/run_all.py` after a build (links, publish contract, upload
change detection, the generated tree, the sync detection, STAC validation and
rashid). `tests/test_doc_queries.py` runs every documented query against the
published files.

### Upstream facts that are easy to get wrong

- The elevation netCDF and the AAD COG put the origin at 89.99999999999999,
  not 90 (a float artefact of the netCDF); the TID GeoTIFFs at 90. Same grid.
- TID tiles are Int8 with nodata 127 and hold no nodata cell.
- GEBCO's WMS draws TID 40 and 41 at 60 % opacity.
- The CEDA readme names OGL v3; GEBCO's terms page says public domain. The
  catalog follows GEBCO.
- The 2026 documentation PDF is named `GEBCO_Grid_docmentation.pdf` (sic).
