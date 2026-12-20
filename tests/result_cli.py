#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Linux process checks for the linked result_cli."""

import os
import subprocess
import sys

CAP = 65536


def main(exe):
    def check(name, raw, code, out=b""):
        p = subprocess.run([exe], input=raw, capture_output=True, timeout=30)
        if (p.returncode, p.stdout) != (code, out):
            raise SystemExit(
                f"{name}: status {p.returncode}, stdout {p.stdout[:80]!r}, "
                f"stderr {p.stderr[:160]!r}"
            )
        print("PASS", name)

    check("result", b'{"result":7,"reason":8}', 0, b"7")
    check("null", b'{"result":null}', 0, b"null")
    check("escaped", br'{"\u0072esult":"\u0000"}', 0, br'"\u0000"')
    check("duplicate", br'{"result":0,"\u0072esult":0}', 4)
    check("other duplicates", b'{"x":1,"x":2,"result":-0}', 0, b"-0")
    check("nested duplicates", b'{"result":{"x":1, "x":1e400}}',
          0, b'{"x":1,"x":1e400}')
    check("missing", b'{"x":{"result":7}}', 3)
    check("case", b'{"Result":1}', 3)
    check("array", b"[]", 2)
    check("empty", b"", 2)
    check("trailing", b'{"result":1}x', 2)
    check("bad UTF-8", b'{"result":"\xed\xa0\x80"}', 2)
    check("surrogate", br'{"result":"\ud800"}', 2)

    for d in (127, 128):
        value = b"[" * d + b"0" + b"]" * d
        check(f"depth {d + 1}", b'{"result":' + value + b"}",
              0 if d == 127 else 2, value if d == 127 else b"")

    exact = b'{"result":0}'.ljust(CAP, b" ")
    check("cap-1", exact[:-1], 0, b"0")
    check("cap", exact, 0, b"0")
    check("cap+1", exact + b" ", 2)
    value = b'"' + b"x" * (CAP - len(b'{"result":""}')) + b'"'
    check("large stdout", b'{"result":' + value + b"}", 0, value)

    # Keep another writer open. A consumer waiting for EOF times out.
    with subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as p:
        keep = os.dup(p.stdin.fileno())
        try:
            out, _ = p.communicate(exact + b" ", timeout=30)
            if (p.returncode, out) != (2, b""):
                raise SystemExit("overflow before EOF failed")
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            raise SystemExit("waited for EOF after overflow")
        finally:
            os.close(keep)
    print("PASS overflow before EOF")

    # Linux rejects read on a directory.
    fd = os.open(".", os.O_RDONLY | os.O_DIRECTORY)
    try:
        p = subprocess.run([exe], stdin=fd, capture_output=True, timeout=30)
    finally:
        os.close(fd)
    if (p.returncode, p.stdout) != (1, b""):
        raise SystemExit("read error status")

    # Linux /dev/full returns ENOSPC on write.
    with open("/dev/full", "wb", buffering=0) as full:
        p = subprocess.run([exe], input=exact, stdout=full, timeout=30)
    if p.returncode != 1:
        raise SystemExit("write error status")
    print("PASS read and write failures")


if __name__ == "__main__":
    main(sys.argv[1])
