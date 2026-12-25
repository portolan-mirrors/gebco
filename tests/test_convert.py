#!/usr/bin/env python3
"""tools/convert.py reuse logic, offline: the .inputs sidecars and download().

download() is given a local file:// URL so nothing touches CEDA.
"""
import hashlib
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import convert as cv  # noqa: E402

failures = []


def check(ok, what):
    print(("ok  " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


base = ROOT / "work" if (ROOT / "work").exists() else None
with tempfile.TemporaryDirectory(dir=base) as d:
    d = Path(d)
    out = d / "x.tif"
    key = cv.inputs_key(a="1")
    check(not cv.fresh(out, key, False), "a missing file is not fresh")
    out.write_bytes(b"x")
    check(not cv.fresh(out, key, False), "a file without a sidecar is not fresh")
    cv.mark(out, key)
    check(cv.fresh(out, key, False), "a file with a matching sidecar is fresh")
    check(not cv.fresh(out, cv.inputs_key(a="2"), False), "another input makes it stale")
    check(not cv.fresh(out, key, True), "--rebuild makes it stale")

    new = b"new upstream file, longer than the old one" * 100
    src = d / "upstream.bin"
    src.write_bytes(new)
    md5 = hashlib.md5(new).hexdigest()
    dest = d / "dl" / "file.zip"
    dest.parent.mkdir()
    dest.write_bytes(b"old complete file")             # smaller, another MD5
    # download() appends ?download=1; curl ignores a query on a file:// URL.
    cv.download(src.as_uri(), dest, len(new), md5)
    check(dest.read_bytes() == new, "an old, smaller file is replaced, not resumed")
    check(not list(dest.parent.glob("*.part")), "no partial file is left")

    dest.unlink()
    part = dest.with_name(f"{dest.name}.{md5}.part")
    part.write_bytes(new[:100])                         # an interrupted download
    cv.download(src.as_uri(), dest, len(new), md5)
    check(dest.read_bytes() == new, "an interrupted download of the same file resumes")

    cv.download(src.as_uri(), dest, len(new), md5)      # already there
    check(dest.read_bytes() == new, "a matching file is kept")

if failures:
    sys.exit(1)
print("convert reuse ok")
