"""Detect a new GEBCO edition, or a changed file, against the build state.

The change signal is a handful of small JSON and HEAD requests, one at a time:

* CEDA's JSON listing of ``bodc/gebco/global/``: a ``gebco_<year>`` folder
  newer than every mirrored edition is a ``newer`` edition;
* CEDA's listing of each folder that holds a file an edition uses (the
  netCDF, the TID zip, the PDFs, the contributor CSV): a size or MD5 that
  differs from the one the edition was built from (the state's ``sources``)
  is ``changed``, a file gone is ``missing``;
* a HEAD of each linked elevation COG: a different size or ETag is
  ``changed``. For a newer edition, it also reports whether the Australian
  Antarctic Division has published its COG yet (``GEBCO_<year>.tif``).

The state is the one the published catalog was built from (``sync/state.json``
in the bucket, or ``work/state/state.json`` with ``--local``). Nothing is
downloaded. A rebuild needs about 30 GB of disk and 50 GB of memory, more than
a GitHub-hosted runner has, so this only reports: it writes
``work/sync/report.json`` and ``work/sync/report.md`` (the issue body), and,
in GitHub Actions, the ``changed`` output.

    python tools/check_upstream.py            # against the published state
    python tools/check_upstream.py --local    # against work/state/state.json
    python tools/check_upstream.py --publish  # also write sync/check.json to the bucket
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

PUBLIC = "https://data.source.coop/portolan-mirrors/gebco"
LOCAL_STATE = ROOT / "work" / "state" / "state.json"
CONFIG = json.loads((ROOT / "tools" / "gebco.json").read_text())
OUT = ROOT / "work" / "sync"
USER_AGENT = "portolan-mirrors-gebco/1.0 (+https://github.com/portolan-mirrors/gebco)"
EDITION_DIR = re.compile(r"^gebco_(\d{4})$")
# CEDA is a shared archive: one request at a time, with a pause between them.
PAUSE = 1.0


def _open(req, timeout=120):
    time.sleep(PAUSE)
    return urllib.request.urlopen(req, timeout=timeout)


def get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with _open(req) as resp:
        return json.loads(resp.read())


def head(url: str) -> dict | None:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
    try:
        with _open(req) as resp:
            return {"size": int(resp.headers.get("Content-Length", -1)),
                    "etag": (resp.headers.get("ETag") or "").strip('"')}
    except urllib.error.HTTPError as exc:
        if exc.code in (403, 404):
            return None
        raise


def listing(path: str, fetch=get_json) -> dict[str, dict]:
    """{name: {size, md5}} for one CEDA folder."""
    doc = fetch(f"{CONFIG['ceda_listing']}/{path.strip('/')}?json")
    return {i["name"]: {"size": i.get("size"), "md5": i.get("md5"), "type": i.get("type")}
            for i in doc.get("items", [])}


def load_state(local: bool) -> dict:
    if local:
        return json.loads(LOCAL_STATE.read_text())
    req = urllib.request.Request(f"{PUBLIC}/sync/state.json", headers={"User-Agent": USER_AGENT})
    with _open(req) as resp:
        return json.loads(resp.read())


def compare(state: dict, fetch=get_json, head_fn=head) -> dict:
    report = {"newer": [], "changed": [], "missing": [], "files_checked": 0}
    years = sorted(state["editions"])
    root = listing("bodc/gebco/global", fetch)
    upstream = sorted(m.group(1) for name in root if (m := EDITION_DIR.match(name)))
    for year in upstream:
        if year > years[-1]:
            copy = CONFIG["editions"].get(years[-1], {}).get("elevation_copy", "")
            candidate = re.sub(r"GEBCO_\d{4}\.tif$", f"GEBCO_{year}.tif", copy) if copy else ""
            found = head_fn(candidate) if candidate else None
            report["newer"].append({"edition": year,
                                    "listing": f"{CONFIG['ceda_listing']}/bodc/gebco/global/gebco_{year}",
                                    "elevation_copy": candidate if found else None})
    for year in years:
        edition = CONFIG["editions"].get(year)
        if edition is None:
            report["changed"].append({"file": f"edition {year}",
                                      "diffs": {"config": ["present", "absent"]}})
            continue
        folders: dict[str, dict[str, dict]] = {}
        built = state["editions"][year].get("sources", {})
        for key, source in edition["sources"].items():
            # Compare with the size and MD5 the edition was built from (the
            # state), not with tools/gebco.json, which may be edited first.
            want = built.get(key, {"size": None, "md5": None})
            rel = PurePosixPath(source["path"])
            folder = f"{edition['ceda_dir']}/{rel.parent}".rstrip("/.")
            if folder not in folders:
                folders[folder] = listing(folder, fetch)
            got = folders[folder].get(rel.name)
            report["files_checked"] += 1
            name = f"{edition['ceda_dir']}/{rel}"
            if got is None:
                report["missing"].append({"file": name})
                continue
            diffs = {k: [want[k], got.get(k)] for k in ("size", "md5") if want[k] != got.get(k)}
            if diffs:
                report["changed"].append({"file": name, "diffs": diffs})
        elev = state["editions"][year].get("elevation", {})
        if not elev.get("hosted") and elev.get("href"):
            report["files_checked"] += 1
            got = head_fn(elev["href"])
            if got is None:
                report["missing"].append({"file": elev["href"]})
            else:
                diffs = {k: [elev.get(k), got[k]] for k in ("size", "etag")
                         if elev.get(k) is not None and elev.get(k) != got[k]}
                if diffs:
                    report["changed"].append({"file": elev["href"], "diffs": diffs})
    return report


def markdown(report: dict) -> str:
    lines = ["The weekly check of GEBCO's CEDA archive found a change. GitHub Actions cannot "
             "rebuild the mirror: an edition's netCDF is 7.5 GB and the pictures need about "
             "50 GB of memory. Rebuild on the maintainer's machine as the repository AGENTS.md "
             "says (Rebuilding).", ""]
    if report["newer"]:
        lines += ["### New edition", ""]
        for r in report["newer"]:
            copy = (f"the Australian Antarctic Division's COG is at {r['elevation_copy']}"
                    if r["elevation_copy"] else
                    "no Australian Antarctic Division COG yet: link it when it appears, or set "
                    "`elevation_copy` empty to host this mirror's own")
            lines.append(f"- GEBCO_{r['edition']}: {r['listing']}; {copy}")
        lines.append("")
    if report["changed"]:
        lines += ["### Changed", ""]
        for r in report["changed"]:
            d = "; ".join(f"{k} {v[0]} -> {v[1]}" for k, v in r["diffs"].items())
            lines.append(f"- `{r['file']}`: {d}")
        lines.append("")
    if report["missing"]:
        lines += ["### Gone", ""]
        lines += [f"- `{r['file']}`" for r in report["missing"]]
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--local", action="store_true", help="compare with work/state/state.json")
    ap.add_argument("--publish", action="store_true",
                    help="upload the result to sync/check.json (needs AWS credentials)")
    ap.add_argument("--via-proxy", action="store_true",
                    help="with --publish, write through data.source.coop")
    args = ap.parse_args()
    state = load_state(args.local)
    report = compare(state)
    changed = any(report[k] for k in ("newer", "changed", "missing"))
    report.update({"checked": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "editions": sorted(state["editions"])})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "report.json").write_text(json.dumps(report, indent=1) + "\n")
    (OUT / "report.md").write_text(markdown(report) if changed else "No change.\n")
    print(f"newer {len(report['newer'])}, changed {len(report['changed'])}, "
          f"missing {len(report['missing'])} of {report['files_checked']} files")
    if args.publish:
        import publish
        config = publish.load_config()
        if args.via_proxy:
            config = publish.via_proxy(config)
        bucket, prefix = publish.split_s3_uri(config["write_prefix"])
        client = publish.s3_client(publish.aws_session(config), config)
        client.upload_file(str(OUT / "report.json"), bucket, f"{prefix}/sync/check.json",
                           ExtraArgs={"ContentType": "application/json"})
        print(f"wrote s3://{bucket}/{prefix}/sync/check.json")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.write(f"changed={'true' if changed else 'false'}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
