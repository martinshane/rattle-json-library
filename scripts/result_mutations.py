#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Run J12 and J14 from /opt/site in the pinned Linux image."""

from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
EXPECTED = runpy.run_path(str(SOURCE / "scripts/mutations.py"))["expected"]
TARGET = "//examples/result_cli:result_cli"

CALL = 'unique(fields, "result")'
OTHER = 'unique(fields, "reason")'

SITE = """ensures { observe result ≡ classify (hits [ 114, 101, 115, 117, 108, 116 ] fields.now) }
{
    """ + CALL

CHANGED = """ensures { observe result ≡ classify (hits [ 114, 101, 97, 115, 111, 110 ] fields.now) }
{
    """ + OTHER

CASES = {"J12": (CALL, OTHER), "J14": (SITE, CHANGED)}
WITNESS = b'{"result":7,"reason":8}'


def build(root):
    p = subprocess.run(
        ["bazel", "build", "--config=recheck", "--jobs=4", "--color=no",
         "--noshow_progress", "--verbose_failures", TARGET],
        cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    )
    print(p.stdout, flush=True)
    return p


def green(root):
    if build(root).returncode:
        raise SystemExit("clean consumer build failed")

    exe = root / "bazel-bin/examples/result_cli/result_cli"
    verdict = Path(str(exe) + ".verdict")
    axioms = Path(str(verdict) + ".axioms")

    if (not verdict.stat().st_size or exe.read_bytes() != verdict.read_bytes()
            or axioms.exists() or axioms.is_symlink()):
        raise SystemExit("bad linked verdict")

    p = subprocess.run([str(exe)], input=WITNESS, capture_output=True, timeout=30)
    if (p.returncode, p.stdout) != (0, b"7"):
        raise SystemExit(f"clean witness failed: {p!r}")


def rejected(root, mid, log):
    if mid == "J12":
        return EXPECTED(root, mid, "find", "returns", log)

    # J14 must escape the local find contract and fail at the independent
    # requested-name equation in project-returns.
    proof = root / "examples/result_cli/proofs/Lib.antt"
    anchor = "grind_qf only k.find-chosen.ensures.value in"
    lines = [i for i, line in enumerate(proof.read_text().splitlines(), 1)
             if line.strip() == anchor]

    if len(lines) != 1:
        raise SystemExit("missing project-returns proof anchor")

    where = f"proofs/Lib.antt:{lines[0]}:"
    return (
        where in log
        and ("does not follow" in log or "found no proof" in log or "finds no proof" in log)
        and not any(bad in log.lower() for bad in (
            "has goals that", "unknown identifier", "not in scope",
            "parse error", "syntax error", "compiler bug", "resourcelimit",
            "step limit", "out of memory", "no proof can be generated",
            "timed out", "killed process", "out of disk space",
            "no space left on device",
        ))
    )


def main():
    with tempfile.TemporaryDirectory(dir=SOURCE.parent, prefix="result-faults-") as tmp:
        root = Path(tmp)

        for name in ("MODULE.bazel", ".bazelrc", ".bazelversion", "MODULE.bazel.lock"):
            if name != "MODULE.bazel.lock" or (SOURCE / name).is_file():
                shutil.copyfile(SOURCE / name, root / name)

        for name in ("coilson", "json_checked", "examples/result_cli"):
            shutil.copytree(SOURCE / name, root / name)

        src = root / "examples/result_cli/src/main.rt"
        clean = src.read_bytes()

        for mid, (before, after) in CASES.items():
            if clean.count(before.encode()) != 1 or before == after:
                raise SystemExit(f"{mid} needs one edit site")

        try:
            green(root)

            for mid, (before, after) in CASES.items():
                print(mid, WITNESS, "expected 7, mutant selects 8", flush=True)
                changed = clean.replace(before.encode(), after.encode(), 1)

                if src.read_bytes() != clean:
                    raise SystemExit("restoration mismatch")

                try:
                    src.write_bytes(changed)
                    if src.read_bytes() != changed:
                        raise SystemExit("mutation write mismatch")

                    p = build(root)
                    caught = p.returncode == 1 and rejected(root, mid, p.stdout)
                finally:
                    src.write_bytes(clean)
                    if src.read_bytes() != clean:
                        raise SystemExit("restore failed")
                    green(root)

                if not caught:
                    raise SystemExit(f"{mid} lacked the required proof diagnostic")

                print(mid, "rejected and restored", flush=True)
        finally:
            subprocess.run(["bazel", "shutdown"], cwd=root, check=False)


if __name__ == "__main__":
    main()
