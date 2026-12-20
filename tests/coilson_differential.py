#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare Coilson's reader and writer with an independent Python model.

Talks to Coilson's own `cli` program (operation 0 = write(read(text)), length-prefixed frames).
The model uses Python's json with strict UTF-8 decoding, number text kept, duplicate members kept in order,
NaN/Infinity refused, lone surrogate escapes refused, and nesting depth counted separately.

Run with coilson_differential.py PROGRAM [--json OUT]
"""

import json
import struct
import subprocess
import sys

MAX_DEPTH = 128


class Digits(str):
    pass


class Members(list):
    pass


def refuse(constant):
    raise ValueError(constant)


def depth(text):
    """Deepest array/object nesting outside strings."""
    best = level = 0
    in_string = escape = False
    for ch in text:
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch in "[{":
            level += 1
            best = max(best, level)
        elif ch in "]}":
            level -= 1
    return best


def has_lone_surrogate(tree):
    if isinstance(tree, Members):
        return any(has_lone_surrogate(k) or has_lone_surrogate(v) for k, v in tree)
    if isinstance(tree, list):
        return any(map(has_lone_surrogate, tree))
    if isinstance(tree, str) and not isinstance(tree, Digits):
        return any(0xD800 <= ord(c) <= 0xDFFF for c in tree)
    return False


def model(data):
    """(tree,) if the independent model accepts the text, else None."""
    try:
        text = data.decode("utf-8")  # strict: overlong, surrogate bytes, truncation refused
    except UnicodeDecodeError:
        return None
    if depth(text) > MAX_DEPTH:
        return None
    try:
        tree = json.loads(text, object_pairs_hook=Members, parse_int=Digits,
                          parse_float=Digits, parse_constant=refuse)
    except (ValueError, RecursionError):
        return None
    if has_lone_surrogate(tree):
        return None
    return (tree,)


def run(program, texts):
    sent = b"".join(struct.pack("<BI", 0, len(t)) + t for t in texts)
    out = subprocess.run([program], input=sent, stdout=subprocess.PIPE, check=True, timeout=120).stdout
    found, at = [], 0
    # cli/src/main.rs:3-4,45-51. Reject malformed replies even with python -O.
    for i in range(len(texts)):
        if at >= len(out) or out[at] not in (0, 1):
            raise ValueError(f"missing or invalid tag at frame {i}")
        if out[at] == 0:
            found.append(None)
            at += 1
            continue
        if at + 5 > len(out):
            raise ValueError(f"short header at frame {i}")
        (n,) = struct.unpack_from("<I", out, at + 1)
        end = at + 5 + n
        if end > len(out):
            raise ValueError(f"short payload at frame {i}")
        found.append(out[at + 5:end])
        at = end
    if at != len(out):
        raise ValueError("trailing output")
    return found


def nest(n, inner=b"0"):
    return b"[" * n + inner + b"]" * n


CASES = [
    # (id, text, note)
    ("dup-plain", b'{"a":1,"a":2}', "duplicate names kept in order"),
    ("dup-escaped", b'{"a":1,"\\u0061":2}', "escaped duplicate decodes to the same name"),
    ("dup-escaped-solidus", b'{"/":1,"\\/":2}', "escaped solidus duplicate"),
    ("utf8-overlong", b'["\xc0\xaf"]', "overlong encoding"),
    ("utf8-surrogate-bytes", b'["\xed\xa0\x80"]', "UTF-8 encoded surrogate"),
    ("utf8-truncated", b'["\xe2\x82"]', "truncated sequence"),
    ("utf8-above-max", b'["\xf4\x90\x80\x80"]', "above U+10FFFF"),
    ("utf8-continuation", b'["\x80"]', "bare continuation byte"),
    ("utf8-outside-string", b'[1]\xff', "invalid byte after value"),
    ("utf8-bom", b'\xef\xbb\xbf[1]', "byte order mark"),
    ("utf8-valid-4byte", '["\U0001D11E"]'.encode(), "valid 4-byte character"),
    ("esc-lone-high", b'["\\ud834"]', "lone high surrogate escape"),
    ("esc-lone-low", b'["\\udd1e"]', "lone low surrogate escape"),
    ("esc-reversed-pair", b'["\\udd1e\\ud834"]', "reversed pair"),
    ("esc-pair", b'["\\ud834\\udd1e"]', "valid pair"),
    ("esc-controls", b'["\\u0000\\u001f\\b\\f\\n\\r\\t"]', "control escapes"),
    ("esc-quote-backslash", b'["\\"\\\\\\/"]', "quote, backslash, solidus"),
    ("esc-del-2028", b'["\\u007f\\u2028\\u2029"]', "DEL and line separators"),
    ("raw-control", b'["\x01"]', "unescaped control character"),
    ("depth-128", nest(128), "nesting at the limit"),
    ("depth-129", nest(129), "one past the limit"),
    ("depth-128-objects", b'{"a":' * 127 + b'[0]' + b'}' * 127, "objects at the limit"),
    ("depth-129-objects", b'{"a":' * 128 + b'[0]' + b'}' * 128, "objects past the limit"),
    ("num-neg-zero", b'-0', "negative zero kept"),
    ("num-1.0", b'[1.0,1,1E+2,1e-2]', "number text kept"),
    ("num-huge", b'1e400', "out of double range, text kept"),
    ("num-long", b'123456789012345678901234567890', "beyond u64"),
    ("num-leading-zero", b'01', "leading zero refused"),
    ("num-trailing-dot", b'1.', "trailing dot refused"),
    ("num-leading-dot", b'.5', "leading dot refused"),
    ("num-plus", b'+1', "plus sign refused"),
    ("num-nan", b'NaN', "NaN refused"),
    ("num-inf", b'[Infinity]', "Infinity refused"),
    ("ws-around", b' \t\r\n{ "a" : [ 1 , 2 ] } \n', "whitespace dropped on write"),
    ("empty", b'', "empty text"),
    ("trailing-comma", b'[1,]', "trailing comma"),
    ("two-values", b'1 2', "two values"),
    ("big-string", b'"' + b'a' * 1_000_000 + b'"', "1 MB string: no size cap in read"),
    ("dup-reverse", br'{"\u0061":2,"a":1}', "escaped name first"),
    ("dup-null", br'{"a":null,"\u0061":null}', "two identical null values"),
    ("dup-three", br'{"a":1,"b":2,"\u0061":false,"a":"1"}', "three matches"),
    ("dup-other", br'{"x":1,"x":2,"a":{"a":0,"a":1}}', "distinct scopes"),
    ("dup-pair", '{"𝄞":1,"\\ud834\\udd1e":2}'.encode(), "raw and surrogate pair keys"),
    ("dup-accent", '{"é":1,"\\u00e9":2,"e\\u0301":3}'.encode(), "no normalization"),
    ("dup-nul", br'{"\u0000":0,"":1,"\u0000":2}', "NUL distinct from empty"),
    ("types", b'[1,"1",null,"null",true,false,{},[]]', "distinct JSON types"),
    ("esc-key", br'{"\\\"\u001F\n\/":"\u000B"}', "control escapes in both roles"),
    ("esc-half-key", br'{"\ud800":0}', "unpaired surrogate in key"),
    ("esc-bad-hex", br'"\u00gg"', "invalid hexadecimal"),
    ("esc-bad-key", br'{"\x41":0}', "invalid escape in key"),
    ("esc-unpaired", br'"\ud800\u0000"', "high plus non-low surrogate"),
    ("depth-127", nest(127), "array just below limit"),
    ("depth-hostile", nest(100_000), "deep hostile array"),
    ("depth-string", nest(128, br'"\"[{}]\\"'), "quoted brackets do not count"),
    ("num-bounds", b'[-9223372036854775809,-9223372036854775808,9223372036854775807,'
                   b'9223372036854775808,18446744073709551615,18446744073709551616]',
     "integer boundaries"),
    ("num-lexemes", b'[0,1E+00,-0.00e-000,1.2300]', "exact numeric spelling"),
    ("num-mantissa", b'9' * 5000 + b'.00E-7', "long mantissa"),
    ("num-exp", b'1e', "missing exponent"),
    ("num-exp-plus", b'1E+', "missing digits after plus"),
    ("num-exp-minus", b'1e-', "missing digits after minus"),
]
for label, raw in (("overlong", b"\xc0\xaf"), ("surrogate", b"\xed\xa0\x80"),
                   ("truncated", b"\xe2\x82"), ("above", b"\xf4\x90\x80\x80"),
                   ("continuation", b"\x80")):
    CASES.append(("key-" + label, b'{"' + raw + b'":0}', "invalid UTF-8 key"))

for n in (127, 128, 129):
    CASES.append((f"objects-{n}", b'{"a":' * n + b'0' + b'}' * n, "object depth"))
    mixed = nest(n // 2, b'{"x":' * (n - n // 2) + b'0' + b'}' * (n - n // 2))
    CASES.append((f"mixed-{n}", mixed, "combined depth"))


def compact(x):
    # Injective for this model. Digits("1") == "1" and Members() == [] in Python.
    # Policy from coilson/specs/Write.antt:17-61.
    if isinstance(x, Digits):
        return str(x)
    if isinstance(x, Members):
        return "{" + ",".join(compact(k) + ":" + compact(v) for k, v in x) + "}"
    if isinstance(x, list):
        return "[" + ",".join(map(compact, x)) + "]"
    return json.dumps(x, ensure_ascii=False, allow_nan=False)


def main():
    program = sys.argv[1]
    texts = [t for _, t, _ in CASES]
    got = run(program, texts)
    again = iter(run(program, [out for out in got if out is not None]))
    rows, bad = [], 0
    for (cid, text, note), out in zip(CASES, got, strict=True):
        expect = model(text)
        second = None if out is None else next(again)
        detail = ""
        if (out is None) != (expect is None):
            detail = "acceptance mismatch"
        elif out is not None and expect is not None:
            expected = compact(expect[0])
            reread = model(out)
            if reread is None or compact(reread[0]) != expected:
                detail = "changed typed tree"
            elif out != expected.encode("utf-8"):
                detail = "unexpected compact encoding"
            elif second != out:
                detail = "write is not idempotent"
        ok = not detail
        bad += not ok
        shown = None if out is None else (out[:80].decode("utf-8", "backslashreplace") + ("…" if len(out) > 80 else ""))
        rows.append({"id": cid, "note": note, "model": expect is not None, "coilson": out is not None,
                     "written": shown, "ok": ok, "detail": detail})
        print(f"{'PASS' if ok else 'FAIL'} {cid:24} model={'accept' if expect else 'refuse':6} "
              f"coilson={'accept' if out is not None else 'refuse':6} {shown!r} {detail}")
    print(f"{len(CASES) - bad}/{len(CASES)} agree")
    if "--json" in sys.argv:
        json.dump(rows, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1, ensure_ascii=False)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
