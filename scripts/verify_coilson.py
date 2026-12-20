#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify the complete vendored Coilson crate and CLI against pinned Git blobs.

Run from the workspace with Python 3.10+ and a local Coilson clone.

    python3 -IB scripts/verify_coilson.py /tmp/coilson-source .
    python3 -IB scripts/verify_coilson.py /tmp/coilson-source docker exec -i BOX

The Docker form checks the container's working directory, normally /opt/site.
Neither form installs files or changes the checkout.

Both modes compare the complete paths and bytes of 29 crate files and two
CLI files against raw Git objects with replacement refs disabled.
"""

import base64
import json
import os
from pathlib import Path
import re
import subprocess
import sys

REV = "2d7e38c153ea8cd4dddeb8e41cc216ddd5085c11"

# Pinned by git --no-replace-objects ls-tree REV.
# The counts are regular files, excluding tree entries.
TREES = {
    "coilson": ("2b2afae30ff3b8b5a1f395ad30e4a5d7aa98dca0", 29),
    "cli": ("32f664c06c072cdd1e1e095b90c83f909fb22d06", 2),
}


def manifest(repo):
    """Read raw objects, bypassing checkout filters and replacement refs."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    env["GIT_NO_LAZY_FETCH"] = "1"

    def git(*args):
        return subprocess.check_output(
            ["git", "--no-replace-objects", "-C", repo, *args],
            env=env,
        )

    result = {}
    for name, (tree, count) in TREES.items():
        actual = git("rev-parse", "--verify", f"{REV}:{name}")
        if actual != (tree + "\n").encode():
            raise SystemExit(f"unexpected pinned tree for {name}")

        records = git("ls-tree", "-rz", "--full-tree", tree).split(b"\0")
        if records.pop() or len(records) != count:
            raise SystemExit(f"incomplete tree for {name}")

        for record in records:
            header, path = record.split(b"\t", 1)
            mode, kind, oid = header.split()
            parts = path.decode("ascii").split("/")

            if (mode, kind) != (b"100644", b"blob") or any(
                part in ("", ".", "..") for part in parts
            ):
                raise SystemExit(f"unexpected entry {record!r}")

            key = name + "/" + "/".join(parts)
            if key in result:
                raise SystemExit(f"duplicate entry {key}")

            raw = git("cat-file", "blob", oid.decode("ascii"))
            result[key] = base64.b64encode(raw).decode("ascii")

    return result


# The identical isolated inspector runs locally and inside the container.
# Only the expected file data is transmitted through stdin.
#
# lstat is used before traversing or reading each entry. An extra empty
# directory, symlink, special file or executable bit is also a mismatch.

CHECK = r"""
import base64
import json
import stat
import sys
from pathlib import Path

root = Path(sys.argv[1])
expected = {
    Path(k): base64.b64decode(v, validate=True)
    for k, v in json.load(sys.stdin).items()
}
dirs = {p for f in expected for p in f.parents if p != Path(".")}
seen = set()


def check(p):
    item = root / p
    mode = item.lstat().st_mode

    if p in dirs and stat.S_ISDIR(mode):
        for child in item.iterdir():
            check(p / child.name)
    elif p in expected and stat.S_ISREG(mode) and not (mode & 0o111):
        if item.read_bytes() != expected[p]:
            raise SystemExit(f"changed bytes in {p}")
        seen.add(p)
    else:
        raise SystemExit(f"unexpected name, type or executable bit at {p}")


for name in ("coilson", "cli"):
    check(Path(name))

missing = expected.keys() - seen
if missing:
    raise SystemExit(f"missing files {sorted(map(str, missing))}")

print(f"verified {len(seen)} pinned files in {root.resolve()}")
"""


def main(repo, target):
    if len(target) == 1:
        root = Path(target[0]).resolve(strict=True)
        command = [sys.executable, "-IB", "-c", CHECK, str(root)]
    elif (
        len(target) == 4
        and target[:3] == ["docker", "exec", "-i"]
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", target[3])
    ):
        command = [*target, "python3", "-IB", "-c", CHECK, "."]
    else:
        raise SystemExit(__doc__)

    data = json.dumps(manifest(repo)).encode()
    subprocess.run(command, input=data, check=True)
    print(f"Coilson {REV}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2:])
