#!/usr/bin/env python3
"""The generated tree is complete and agrees with the state.

Run after tools/build_catalog.py (CI builds the tree from the published state
first). Fails when a collection that has items has no items.parquet, when the
parquet lacks a stac-geoparquet column or a row per item, when an item's
hosted assets differ from the state's sizes and MD5s, when a raster without a
palette has no render, when the TID classes or colours do not cover the code
table, or when state_problems() accepts a broken state. A collection whose
data sits at collection level, with no items (PORTO-CORE-017, rashid
PTL-COL-001), needs no index; this catalog has none, but the test allows it.
"""
import copy
import json
import sys
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from build_catalog import CATALOG, CONFIG, PUBLIC, STATE_FILE, state_problems  # noqa: E402

REQUIRED = {"id", "stac_version", "assets", "bbox", "geometry", "collection", "links"}
CODES = sorted(c["value"] for c in CONFIG["tid_classes"])
failures = []
state = json.loads(STATE_FILE.read_text())
root = json.loads((CATALOG / "catalog.json").read_text())
children = [link["href"] for link in root["links"] if link["rel"] == "child"]
if sorted(children) != ["./elevation/collection.json", "./tid/collection.json"]:
    failures.append(f"the root's children are {children}")


def expected_hosted(coll: str) -> dict:
    out = {}
    for year, ed in state["editions"].items():
        if coll == "tid":
            out[f"{PUBLIC}/{ed['tid']['path']}"] = (ed["tid"]["size"], "d50110" + ed["tid"]["md5"])
        else:
            v = ed["visuals"]["elevation_visual"]
            out[f"{PUBLIC}/{v['path']}"] = (v["size"], "d50110" + v["md5"])
            e = ed["elevation"]
            href = f"{PUBLIC}/{e['path']}" if e["hosted"] else e["href"]
            out[href] = (e["size"], "d50110" + e["md5"])
    return out


for href in children:
    cpath = (CATALOG / href).resolve()
    cdir = cpath.parent
    coll = json.loads(cpath.read_text())
    cid = coll["id"]
    item_files = sorted(p for p in cdir.glob("*/*.json") if p.stem == p.parent.name)
    linked = [(cdir / link["href"]).resolve() for link in coll["links"] if link["rel"] == "item"]
    if not item_files:
        if (cdir / "items.parquet").exists():
            failures.append(f"{cid}: items.parquet without items")
        print(f"ok  {cid}: collection-level data, no items, no index needed")
        continue
    parquet = cdir / "items.parquet"
    if not parquet.exists():
        failures.append(f"{cid}: items.parquet is missing")
        continue
    if coll["assets"].get("items", {}).get("roles") != ["collection-mirror"]:
        failures.append(f"{cid}: no collection-mirror asset for items.parquet")
    table = pq.read_table(parquet)
    missing = REQUIRED - set(table.column_names)
    if missing:
        failures.append(f"{cid}: items.parquet lacks {sorted(missing)}")
    ids = table.column("id").to_pylist()
    if sorted(ids) != sorted(p.stem for p in item_files):
        failures.append(f"{cid}: parquet rows and item files differ")
    if sorted(ids) != sorted(f"gebco-{y}" for y in state["editions"]):
        failures.append(f"{cid}: items {ids} are not one per edition in the state")
    if sorted(linked) != sorted(p.resolve() for p in item_files):
        failures.append(f"{cid}: the item links do not resolve to exactly the item files")
    expected = expected_hosted(cid)
    found = {}
    for p in item_files:
        item = json.loads(p.read_text())
        if item["id"] != p.stem or item.get("collection") != cid:
            failures.append(f"{cid}: {p.name} holds the item {item['id']}")
        renders = item["properties"].get("renders") or {}
        for key, a in item["assets"].items():
            if "overview" in a.get("roles", []):
                failures.append(f"{cid}: item asset {key} has the overview role")
            if a["href"] in expected:
                found[a["href"]] = (a.get("file:size"), a.get("file:checksum"))
            if not a.get("file:size") or not a.get("file:checksum"):
                failures.append(f"{cid}: {item['id']} asset {key} lacks file:size or file:checksum")
        if cid == "elevation":
            r = renders.get("hypsometric") or {}
            if r.get("assets") != ["visual"] or r.get("bidx") != [1, 2, 3]:
                failures.append(f"{cid}: no RGB render of the visual asset")
            if item["assets"]["data"]["roles"] != ["data"] or "visual" in item["assets"]["data"]["roles"]:
                failures.append(f"{cid}: the int16 data asset must carry only the data role")
        else:
            a = item["assets"]["data"]
            values = sorted(c["value"] for c in a.get("classification:classes", []))
            if values != CODES:
                failures.append(f"{cid}: classes {values}, expected {CODES}")
            r = renders.get("tid") or {}
            if sorted(int(v) for v in r.get("colormap", {})) != CODES or r.get("nodata") != 127:
                failures.append(f"{cid}: the render does not colour every TID code")
    if found != expected:
        failures.append(f"{cid}: hosted assets differ from the state: "
                        f"{sorted(set(found) ^ set(expected))[:3]}")
    for links in table.column("links").to_pylist():
        if any("://" not in link["href"] for link in links):
            failures.append(f"{cid}: items.parquet holds a relative link")
            break
    print(f"ok  {cid}: {len(ids)} item(s), {len(expected)} hosted or linked data files")

# The state gate: the current state passes, and broken ones fail.
if state_problems(state):
    failures.append(f"the state has problems: {state_problems(state)[:3]}")
year = max(state["editions"])
broken = copy.deepcopy(state)
broken["editions"][year]["tid"]["value_counts"]["99"] = 1
if not any("outside the class table" in p for p in state_problems(broken)):
    failures.append("state_problems accepts a TID code outside the table")
broken = copy.deepcopy(state)
broken["editions"][year]["elevation"]["cells"] = 1
if not any("whole grid" in p for p in state_problems(broken)):
    failures.append("state_problems accepts an elevation compared over part of the grid")
broken = copy.deepcopy(state)
del broken["editions"][year]["visuals"]
if not any("visuals" in p for p in state_problems(broken)):
    failures.append("state_problems accepts an edition without pictures")
broken = copy.deepcopy(state)
broken["editions"]["1999"] = broken["editions"][year]
if not any("1999" in p for p in state_problems(broken)):
    failures.append("state_problems accepts an edition missing from tools/gebco.json")

broken = copy.deepcopy(state)
broken["editions"][year]["visuals"]["elevation_visual"]["source_md5"] = "0" * 32
if not any("drawn from other data" in p for p in state_problems(broken)):
    failures.append("state_problems accepts a picture drawn from other data")
broken = copy.deepcopy(state)
broken["editions"][year]["sources"]["tid_zip"]["md5"] = "0" * 32
if not any("differ from the ones built" in p for p in state_problems(broken)):
    failures.append("state_problems accepts sources other than tools/gebco.json's")

# Styles: one default per collection, and the TID relief style over the visual.
for cid, want in (("elevation", {"style-default"}), ("tid", {"style-default", "style-relief"})):
    coll = json.loads((CATALOG / cid / "collection.json").read_text())
    styles = {k: a for k, a in coll["assets"].items() if "style" in a.get("roles", [])}
    if set(styles) != want:
        failures.append(f"{cid}: styles {sorted(styles)}, expected {sorted(want)}")
    if [k for k, a in styles.items() if "default" in a["roles"]] != ["style-default"]:
        failures.append(f"{cid}: not exactly one default style")
    for k, a in styles.items():
        if not (CATALOG / cid / a["href"]).exists():
            failures.append(f"{cid}: {k} -> {a['href']} does not exist")

# The documented outputs are the measured samples of the newest edition.
s = state["editions"][year]["samples"]
readme = (CATALOG / "elevation" / "README.md").read_text()
agents = (CATALOG / "elevation" / "AGENTS.md").read_text()
tid_agents = (CATALOG / "tid" / "AGENTS.md").read_text()
if f"```text\n{s['deepest']['value']}\n```" not in readme:
    failures.append("the elevation README does not print the measured deepest value")
t = s["tokyo"]
if f"({t['shape'][0]}, {t['shape'][1]}) {t['min']} {t['max']}" not in agents:
    failures.append("the elevation agent guide does not print the measured window")
if f"```text\n{s['gulf_measured_pct']['value']}\n```" not in tid_agents:
    failures.append("the TID agent guide does not print the measured share")

if failures:
    print("\n".join(f"FAIL {f}" for f in failures))
    sys.exit(1)
print("generated tree complete")
