#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Populate a release checkout from an existing Coilson Git object store.

Run from a checkout containing the original verification script.

    python3 -IB scripts/vendor_coilson.py /tmp/coilson-source

This is a maintainer operation. Consumers receive the committed sources.
Existing differing files are never overwritten.
"""

import base64
import os
from pathlib import Path
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
V = runpy.run_path(str(ROOT / "scripts/verify_coilson.py"))


def install(repo):
    blobs = {k: base64.b64decode(v, validate=True)
             for k, v in V["manifest"](repo).items()}

    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_NO_LAZY_FETCH"] = "1"

    for name, dest in (("LICENSE", "LICENSE"),
                       ("NOTICE", "third_party/coilson/NOTICE")):
        blobs[dest] = subprocess.check_output(
            ["git", "--no-replace-objects", "-C", repo, "cat-file", "blob",
             V["REV"] + ":" + name],
            env=env,
        )

    # Check all destinations before writing any source.
    for name, raw in blobs.items():
        p = ROOT / name
        if p.is_symlink() or any(q.is_symlink() for q in p.parents if q != ROOT):
            raise SystemExit(f"refusing symlink at {name}")
        if p.exists() and (not p.is_file() or p.read_bytes() != raw):
            raise SystemExit(f"refusing to overwrite {name}")

    for name, raw in blobs.items():
        p = ROOT / name
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("xb") as f:
                f.write(raw)

    V["main"](repo, [str(ROOT)])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: vendor_coilson.py COILSON_GIT_DIRECTORY")
    install(sys.argv[1])
