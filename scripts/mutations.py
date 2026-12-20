#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the adapter proof mutations inside the pinned Linux container.

Run from /opt/site after verifying the vendored files.

    python3 -IB scripts/mutations.py
    python3 -IB scripts/mutations.py J1 J7 J11

A temporary sibling workspace preserves the relative Rattle override.
Only that disposable workspace is mutated. A fresh workspace can incur
another cold build. The mutations share it.

Save stdout and stderr for the evidence record.

Check new diagnostic patterns against the pinned compiler.
An unmatched diagnostic fails the harness, even when Bazel exits nonzero.
"""

from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


BOUND = "if text.len() > max_bytes {"
FOUND = "Lookup::Found(_) => return Lookup::Duplicate,"
TEST = "if !(item.0.as_str() == name) {"
SHORT = "if !(item.0.len() == name.len()) {"
PARSE = "text.parse::<u64>().ok()"

# J7 changes the local operational contract and its implementation in
# exactly one contiguous replacement. The public lookup specification,
# characterization, invariant and bridge proof remain byte-identical.

SITE = """(text_eq item.now.0 name.now) item.now.1 (specs.observe state)
    }
{
    """ + TEST

LENGTH_SITE = """(eqb (length item.now.0) (length name.now)) item.now.1 (specs.observe state)
    }
{
    """ + SHORT


WRITER = {"J8", "J9", "J10", "J13"}
ROOT = """ensures { b.Measured 128 json.now cap result }
{
    measure(json, 128, cap)
}"""
RESERVED = """ensures { b.Measured 128 json.now (cap - 1) result }
{
    measure(json, 128, cap.saturating_sub(1))
}"""
DISPATCH = "    match preflight(json, max_bytes) {"

# Each record contains the old text, new text, expected function,
# expected goal pattern and a concrete distinguishing witness.

CASES = {
    "J1": (
        BOUND,
        "if text.len() >= max_bytes {",
        "read_at_most",
        r"returns\S*-clause-within",
        "0 at cap 1 must succeed",
    ),
    "J2": (
        BOUND,
        "if text.len() > max_bytes.saturating_add(1) {",
        "read_at_most",
        r"returns\S*-clause-over",
        "0 at cap 0 must fail",
    ),
    "J3": (
        FOUND,
        "Lookup::Found(old) => return Lookup::Found(old),",
        "visit",
        r"returns-in-Found",
        'a in {"a":1,"a":2} must be Duplicate',
    ),
    "J4": (
        FOUND,
        "Lookup::Found(_) => return Lookup::Found(&item.1),",
        "visit",
        r"returns-in-Found",
        r'a in {"a":1,"\u0061":2} must be Duplicate',
    ),
    "J5": (
        "Lookup::Duplicate => return Lookup::Duplicate,",
        "Lookup::Duplicate => return Lookup::Found(&item.1),",
        "visit",
        r"returns-in-Duplicate",
        'a in {"a":1,"a":2,"a":3} must be Duplicate',
    ),
    "J6": (
        TEST,
        SHORT,
        "visit",
        r"returns-in-(?:Missing|Found)",
        'a in {"b":0} must be Missing',
    ),
    "J7": (
        SITE,
        LENGTH_SITE,
        "unique",
        r"loop-item-preserved",
        'a in {"a":1,"b":2} must be Found(1)',
    ),
    "J8": (
        "if cap < cost {",
        "if cap <= cost {",
        "budget-charge",
        r"returns-then-cap-cost",
        "null at cap 4 must succeed",
    ),
    "J9": (
        "\n    6\n}",
        "\n    2\n}",
        "budget-width",
        r"returns",
        r'"\u0000" needs 8 bytes and must fail at cap 4',
    ),
    "J10": (
        DISPATCH,
        "    if max_bytes == max_bytes { return None; }\n" + DISPATCH,
        "budget-write_at_most",
        r"returns-then-max_bytes-max_bytes",
        "null at cap 4 must succeed",
    ),
    "J13": (
        ROOT,
        RESERVED,
        "budget-write_at_most",
        r"returns-in-None",
        "null at cap 4 must succeed even without a spare byte",
    ),
    "J11": (
        PARSE,
        'if text == "-1" { return Some(0); }\n    ' + PARSE,
        "as_u64",
        r"returns-then-\S+",
        "-1 must give None",
    ),
}


def build(root, test=False):
    args = [
        "bazel",
        "test" if test else "build",
        "--config=recheck",
        "--jobs=4",
        "--color=no",
        "--noshow_progress",
        "--verbose_failures",
    ]

    if test:
        args += ["--nocache_test_results", "//json_checked:json_checked_test"]
    else:
        args += ["//json_checked:json_checked"]

    proc = subprocess.run(
        args,
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    print(proc.stdout, flush=True)
    return proc


def green(root, test=False):
    proc = build(root, test)
    if proc.returncode != 0:
        raise SystemExit("clean verification failed")


def expected(root, mid, function, goal, log):
    # Upstream diagnostic generation:
    # rattle/compiler/cli/rattle/src/sources.rt:299-312
    # rattle/compiler/proving/proof-terms/src/terms/text.rt:166-173
    # rattle/compiler/proving/prover/src/generated/answers.rt:411-427
    #
    # Do not count infrastructure, elaboration or resource failures.

    unrelated = (
        r"compiler bug|ResourceLimit|step limit|out of memory|"
        r"no proof can be generated|timed out|killed process|"
        r"out of disk space|no space left on device|"
        r"unknown identifier|not in scope|parse error|syntax error"
    )
    if re.search(unrelated, log, re.I):
        return False

    if mid == "J13":
        # An explicit answer, like J7. Require the actual bound proof.
        file = "proofs/RoundTrip.antt"
        proof = (root / "json_checked" / file).read_text(encoding="utf-8")
        lines = [
            i for i, line in enumerate(proof.splitlines(), 1)
            if line.strip() == "no (allowed.0, allowed.1, grind only allowed.2)"
        ]
        if len(lines) != 1 or f"{function}-{goal} k allowed =" not in proof:
            raise SystemExit("missing writer refusal proof anchor")
        return (
            f"{file}:{lines[0]}:" in log
            and ("does not follow" in log or "found no proof" in log or "finds no proof" in log)
            and "has goals that its tactic doesn't prove" not in log
            and "has goals that proofs/ doesn't answer" not in log
        )

    if mid == "J7":
        # Require the failure at the independent lookup bridge.
        # Changing the comparison and local contract together should
        # leave visit provable. Reject a failure inside that helper.
        #
        # Explicit AnTT proof failures may omit the declaration name
        # from the diagnostic, so locate the unique marked proof term.

        proof = (root / "json_checked/proofs/Lib.antt").read_text(
            encoding="utf-8"
        )
        lines = [
            i for i, line in enumerate(proof.splitlines(), 1)
            if line.strip() == "grind_qf (moved)"
        ]
        if len(lines) != 1:
            raise SystemExit("missing unique-loop-item-preserved anchor")

        location = f"proofs/Lib.antt:{lines[0]}:"
        rejection = (
            "does not follow" in log
            or "found no proof" in log or "finds no proof" in log
        )
        return (
            location in log
            and rejection
            and "has goals that its tactic doesn't prove" not in log
        )

    marker = f"`{function}` has goals that its tactic doesn't prove"
    if marker not in log:
        return False

    # Restrict the goal match to this function's diagnostic.
    section = log.split(marker, 1)[1]
    section = re.split(
        r"\n(?:error:|ERROR:|[^\n]*has goals that its tactic doesn't prove)",
        section,
        maxsplit=1,
    )[0]

    return re.search(
        r"\bgoal\s+" + goal + r"(?=[\s:,])",
        section,
    ) is not None


def main(ids):
    source = Path.cwd()

    if len(set(ids)) != len(ids) or not set(ids) <= CASES.keys():
        raise SystemExit(__doc__)

    if not (source / "json_checked/src/lib.rt").is_file():
        raise SystemExit("run from the project workspace root")

    with tempfile.TemporaryDirectory(
        prefix="json-faults-",
        dir=source.parent,
    ) as tmp:
        root = Path(tmp)

        for name in (
            "MODULE.bazel",
            "MODULE.bazel.lock",
            ".bazelrc",
            ".bazelversion",
        ):
            if name != "MODULE.bazel.lock" or (source / name).exists():
                shutil.copyfile(source / name, root / name)

        for name in ("coilson", "json_checked"):
            shutil.copytree(source / name, root / name)

        targets = {
            mid: root / "json_checked/src" / (
                "budget.rt" if mid in WRITER else "lib.rt"
            )
            for mid in ids
        }
        originals = {p: p.read_bytes() for p in set(targets.values())}

        # Validate every source anchor before the first expensive build.
        for mid in ids:
            before, after, _, _, _ = CASES[mid]
            clean = originals[targets[mid]]
            if clean.count(before.encode()) != 1 or before == after:
                raise SystemExit(f"{mid} needs exactly one clean edit site")

        try:
            print("Checking unmodified baseline", flush=True)
            green(root)
            green(root, True)

            for mid in ids:
                before, after, function, goal, witness = CASES[mid]
                target = targets[mid]
                clean = originals[target]
                if target.read_bytes() != clean:
                    raise SystemExit(f"{mid} source restoration mismatch")

                print(f"{mid} {function}-{goal} | {witness}", flush=True)

                changed = clean.replace(before.encode(), after.encode(), 1)
                caught = False

                try:
                    target.write_bytes(changed)
                    if target.read_bytes() != changed:
                        raise SystemExit(f"{mid} mutation write mismatch")

                    proc = build(root)

                    # A generic nonzero exit is insufficient.
                    caught = (
                        proc.returncode == 1
                        and expected(root, mid, function, goal, proc.stdout)
                    )
                finally:
                    target.write_bytes(clean)
                    if target.read_bytes() != clean:
                        raise SystemExit(f"{mid} restore failed")

                    print(f"{mid} checking restored source", flush=True)
                    green(root)

                if not caught:
                    raise SystemExit(
                        f"{mid} passed or lacked the required proof diagnostic"
                    )

                print(f"{mid} rejected and restored", flush=True)

            green(root, True)
            print(
                f"{len(ids)}/{len(ids)} proof mutations rejected and restored",
                flush=True,
            )
        finally:
            subprocess.run(["bazel", "shutdown"], cwd=root, check=False)


if __name__ == "__main__":
    main(sys.argv[1:] or list(CASES))
