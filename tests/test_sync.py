#!/usr/bin/env python3
"""Change detection, offline: tools/check_upstream.compare against fake CEDA
listings and HEAD answers built from tools/gebco.json."""
import copy
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import check_upstream as cu  # noqa: E402

failures = []


def check(ok, what):
    print(("ok  " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


years = sorted(cu.CONFIG["editions"])
STATE = {"editions": {y: {"elevation": {"hosted": False,
                                        "href": cu.CONFIG["editions"][y]["elevation_copy"],
                                        "size": 100, "etag": f"etag-{y}"},
                          "sources": {k: {"size": v["size"], "md5": v["md5"]}
                                      for k, v in cu.CONFIG["editions"][y]["sources"].items()}}
                     for y in years}}


def fake_listings(config, extra_years=(), drop=None, change=None):
    docs = {"bodc/gebco/global": [{"name": f"gebco_{y}", "type": "dir"}
                                  for y in list(years) + list(extra_years)]
            + [{"name": "gebco_one_minute_2008", "type": "dir"}]}
    for y in years:
        ed = config["editions"][y]
        for key, s in ed["sources"].items():
            rel = PurePosixPath(s["path"])
            folder = f"{ed['ceda_dir']}/{rel.parent}".rstrip("/.")
            entry = {"name": rel.name, "size": s["size"], "md5": s["md5"], "type": "file"}
            if drop == (y, key):
                continue
            if change == (y, key):
                entry = dict(entry, md5="f" * 32)
            docs.setdefault(folder, []).append(entry)

    def fetch(url):
        path = url.removeprefix(config["ceda_listing"] + "/").removesuffix("?json")
        return {"items": docs.get(path, [])}
    return fetch


def heads(changed=None, new=None):
    def head(url):
        for y in years:
            if url == cu.CONFIG["editions"][y]["elevation_copy"]:
                return {"size": 100, "etag": "other" if changed == y else f"etag-{y}"}
        if new and url.endswith(f"GEBCO_{new}.tif"):
            return {"size": 1, "etag": "x"}
        return None
    return head


r = cu.compare(STATE, fake_listings(cu.CONFIG), heads())
check(not r["newer"] and not r["changed"] and not r["missing"], "no change when nothing changed")
n = sum(len(cu.CONFIG["editions"][y]["sources"]) + 1 for y in years)
check(r["files_checked"] == n, f"every source file and linked COG checked ({r['files_checked']} of {n})")

nxt = str(int(years[-1]) + 1)
r = cu.compare(STATE, fake_listings(cu.CONFIG, extra_years=[nxt]), heads(new=nxt))
check([e["edition"] for e in r["newer"]] == [nxt], "a new gebco_<year> folder is a newer edition")
check(r["newer"][0]["elevation_copy"].endswith(f"GEBCO_{nxt}.tif"), "the AAD copy of it is found")
r = cu.compare(STATE, fake_listings(cu.CONFIG, extra_years=[nxt]), heads())
check(r["newer"][0]["elevation_copy"] is None, "a missing AAD copy is reported as missing")
old = str(int(years[0]) - 5)
r = cu.compare(STATE, fake_listings(cu.CONFIG, extra_years=[old]), heads())
check(not r["newer"], "an older folder is not a newer edition")

r = cu.compare(STATE, fake_listings(cu.CONFIG, change=(years[-1], "tid_zip")), heads())
check(len(r["changed"]) == 1 and r["changed"][0]["file"].endswith("tid_geotiff.zip")
      and "md5" in r["changed"][0]["diffs"], "a changed MD5 is reported")
r = cu.compare(STATE, fake_listings(cu.CONFIG, drop=(years[-1], "elevation_nc")), heads())
check(len(r["missing"]) == 1 and r["missing"][0]["file"].endswith(".nc"), "a removed file is reported")
r = cu.compare(STATE, fake_listings(cu.CONFIG), heads(changed=years[-1]))
check(len(r["changed"]) == 1 and "etag" in r["changed"][0]["diffs"], "a replaced linked COG is reported")
# tools/gebco.json edited before the rebuild: the listing still differs from
# what the published state was built from.
edited = copy.deepcopy(cu.CONFIG)
edited["editions"][years[-1]]["sources"]["tid_zip"]["md5"] = "f" * 32
saved = cu.CONFIG
cu.CONFIG = edited
r = cu.compare(STATE, fake_listings(edited, change=(years[-1], "tid_zip")), heads())
cu.CONFIG = saved
check(len(r["changed"]) == 1 and r["changed"][0]["file"].endswith("tid_geotiff.zip"),
      "a config edited ahead of the rebuild does not hide the change")
gone = copy.deepcopy(STATE)
r = cu.compare(gone, fake_listings(cu.CONFIG), lambda url: None)
check(len(r["missing"]) == len(years), "a linked COG that answers 404 is reported")
md = cu.markdown(r)
check("Gone" in md and "AGENTS.md" in md, "the issue body names the gone file and the runbook")

if failures:
    sys.exit(1)
print("change detection ok")
