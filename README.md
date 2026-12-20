# Checked JSON for Rattle

Read and write JSON with explicit byte limits, look up a decoded member
without silently accepting duplicates, and convert JSON numbers to
checked integers.

The `json_checked` crate builds on
[Coilson](https://github.com/iluebbe/coilson), an Apache-2.0 JSON library
for Rattle. Coilson supplies the parser, serializer, JSON tree,
mathematical specifications and associated proofs.

This project adds application-facing contracts around those operations.

| Operation | Behavior |
|---|---|
| `read_at_most` | Reject an oversized input before parsing |
| `unique` | Distinguish missing, unique and duplicate decoded names |
| `as_u64` | Convert an unsigned decimal integer within the `u64` range |
| `as_i64` | Convert a signed decimal integer within the `i64` range |
| `write_at_most` | Validate an arbitrary JSON tree and emit Coilson's exact compact bytes when permitted |

The repository includes a checked stdin-to-stdout program and a separate
Bazel module that imports the library and its public round-trip theorem.

**Local verification passed.** All three test targets passed, the
Coilson differential comparison agreed on 71 of 71 cases, and all
14 deliberate proof mutations were rejected.

**Hosted CI passed.** [Run 50588785621](https://github.com/martinshane/rattle-json-library/actions/runs/50588785621) checked commit
`ed81564` on a GitHub-hosted `ubuntu-24.04` runner in 42 minutes:
all four build targets, all three test targets, 71 of 71 differential
cases, the linked process tests and the separate downstream module.
That run used the private-repository runner size (7.6 GiB of memory);
each check mode peaked at 7.32 GB of cgroup memory. The 14 mutation
results come from local runs, not from hosted CI.

## Example

The included `result_cli` program extracts the unique root member
named `result`.

Run the following command in a built Linux amd64 workspace.

    printf '%s' '{"result":{"count":1,"items":[true,null]}}' \
      | bazel-bin/examples/result_cli/result_cli

It writes exactly these bytes, without a trailing newline.

    {"count":1,"items":[true,null]}

A second spelling of the same decoded name is a duplicate.

    printf '%s' '{"result":1,"\u0072esult":2}' \
      | bazel-bin/examples/result_cli/result_cli

This input produces no output and exits with status 4.

The example uses separate 65,536-byte input and output budgets.
The library accepts caller-supplied budgets.

| Exit status | Meaning |
|---|---|
| 0 | The selected value was serialized and written |
| 1 | A read or write failed |
| 2 | Input exceeded the cap, parsing failed or the root was not an object |
| 3 | No root member named `result` |
| 4 | More than one root member named `result` |
| 5 | The bounded writer refused the selected value |

For ordinary byte streams such as files and pipes, the program reads
at most one additional byte to distinguish exact-cap EOF from overflow.
It can reject an oversized stream before EOF.

A failed write may already have transferred a prefix of the intended
output. The program makes no transactional delivery guarantee.

Status 5 is tested directly with a smaller output budget. Its
reachability from accepted input at the example's equal budgets has
not been established.

See the [complete checked program](examples/result_cli/src/main.rt).

## Pinned dependencies

| Component | Pin |
|---|---|
| Rattle revision | `3237c1496bb7566637d2bacf51c67d8c984d4e56` |
| Compiler SHA-256 | `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` |
| Bazel | `9.3.1` |
| Coilson revision | `2d7e38c153ea8cd4dddeb8e41cc216ddd5085c11` |
| Target | `x86_64-linux` |

The reference build uses this public toolchain image.

    ghcr.io/martinshane/rattle-toolchain@sha256:31c9d8ccd5b2340cdeeaab08a767a8aa426a063632bd0c123c2c7d358234e137

The complete pinned Coilson crate and its comparison program are
included under [coilson/](coilson/) and [cli/](cli/). Ordinary builds
require no separate Coilson checkout.

## Build and test

Use Docker with Linux amd64 support. The execution environment must
support the compiler's required CPU instructions, including AVX2.

A cold local recheck with four Bazel jobs took about 46 minutes on
Apple Silicon under Rosetta. The measured cgroup memory peak was
11.16 GB. Allow additional headroom for the container and host.

### Obtain a pinned checkout

Choose a full release commit SHA and record it in your dependency
lock or build configuration. Set `RATTLE_JSON_REV` to that SHA before
running these commands.

    test "${#RATTLE_JSON_REV}" -eq 40
    git clone https://github.com/martinshane/rattle-json-library.git site
    cd site
    git checkout --detach "$RATTLE_JSON_REV"
    test "$(git rev-parse HEAD)" = "$RATTLE_JSON_REV"

Set the toolchain image once.

    export IMAGE=ghcr.io/martinshane/rattle-toolchain@sha256:31c9d8ccd5b2340cdeeaab08a767a8aa426a063632bd0c123c2c7d358234e137
    docker pull --platform linux/amd64 "$IMAGE"

### Check the project

The following command builds the libraries and linked programs,
checks the verdicts, runs the executable tests and compares Coilson
with an independent Python implementation.

    git archive HEAD | docker run --rm --init -i \
      --platform linux/amd64 \
      -w /opt/site "$IMAGE" bash -euc \
      'tar -xf -; exec bash scripts/check.sh project'

### Check a downstream application

Run the consuming module in a separate container.

    git archive HEAD | docker run --rm --init -i \
      --platform linux/amd64 \
      -w /opt/site "$IMAGE" bash -euc \
      'tar -xf -; exec bash scripts/check.sh downstream'

This creates a separate Bazel root at `/opt/probe`, builds its
executable, checks the linked verdict and runs the executable.

The archive commands use the checked-out commit. Uncommitted changes
are excluded.

### Interactive development

For a persistent build, use a writable checkout at `/opt/site` inside
the image. Run these commands from that directory.

    bazel build --config=recheck --jobs=4 \
      //coilson:coilson \
      //json_checked:json_checked \
      //cli:coilson_cli \
      //examples/result_cli:result_cli

    bazel test --config=recheck --jobs=4 --nocache_test_results \
      //coilson:coilson_test \
      //json_checked:json_checked_test \
      //examples/result_cli:result_cli_test

The `recheck` configuration sets `--define=checked=off`. This disables
reuse of Rattle's released prechecked results. Bazel can still reuse
its ordinary action cache.

If a configured build cache leaves intermediate verdicts unavailable
on disk, set `build --remote_download_outputs=all` in the container's
Bazel configuration.

## Use from another Rattle project

Use one pinned checkout of this repository. The following directory
layout matches the downstream example.

    /opt/rattle/rattle/    pinned Rattle module
    /opt/site/             pinned JSON repository
    /opt/probe/            your project's Bazel module

Declare both dependencies and their overrides in your application's
`MODULE.bazel`.

    module(name = "my_application")

    bazel_dep(name = "rattle")
    bazel_dep(name = "rattle_json")

    local_path_override(
        module_name = "rattle",
        path = "../rattle/rattle",
    )

    local_path_override(
        module_name = "rattle_json",
        path = "../site",
    )

Adjust the relative paths for your own layout. Both overrides belong
to the consuming root module.

Add the JSON crates to your application's `BUILD.bazel`.

    load("@rattle//bazel:rules.bzl", "rattle_binary")

    rattle_binary(
        name = "my_application",
        deps = [
            "@rattle//library/std",
            "@rattle_json//coilson:coilson",
            "@rattle_json//json_checked:json_checked",
        ],
    )

Use the same `coilson` target throughout the dependency graph.
Rattle identifies crates by target name, so a second independent
crate named `coilson` creates a conflict.

Set `.bazelversion` to `9.3.1` and include this line in `.bazelrc`.

    build:recheck --define=checked=off

Build the application with its own contracts and proofs.

    bazel build --config=recheck --jobs=4 //:my_application

The complete working example is in
[tests/downstream](tests/downstream). Its `replay` function accepts
an arbitrary JSON tree and proves that a tree satisfying `Allowed`
at a four-byte budget survives bounded serialization and rereading.

The downstream proof imports the public `reread` theorem across the
Bazel repository boundary.

## Library usage

Import the tree and the checked operations.

    use coilson::Json;
    use json_checked::{
        Lookup, as_i64, as_u64, read_at_most, unique, write_at_most,
    };

The following fragments illustrate a function returning
`Result<Vec<u8>, u8>`.

Read a byte slice with an explicit input budget.

    let Some(tree) = read_at_most(raw, 65536) else {
        return Err(2);
    };

Obtain the member slice from a root object and select one decoded
name.

    let Json::Object(fields) = &tree else {
        return Err(2);
    };

    let value = match unique(fields.as_slice(), "result") {
        Lookup::Missing => return Err(3),
        Lookup::Duplicate => return Err(4),
        Lookup::Found(value) => value,
    };

Write the selected subtree with an independent output budget.

    let Some(bytes) = write_at_most(value, 65536) else {
        return Err(5);
    };

    Ok(bytes)

For a JSON number, match `Json::Number(n)` and call `as_u64(n)` or
`as_i64(n)` on the borrowed number. Both operations return `Option`
and leave the number's original spelling in the tree.

The [example implementation](examples/result_cli/src/main.rt)
shows the complete checked selection and output path, including its
contracts and error handling.

## JSON policy

### Duplicate keys

Coilson preserves object member order and every occurrence of every
name.

`unique` examines one requested name in one object. It compares the
complete decoded UTF-8 byte sequences.

| Object | Query | Result |
|---|---|---|
| `{}` | `a` | `Missing` |
| `{"a":null}` | `a` | `Found` containing JSON null |
| `{"a":1,"\u0061":2}` | `a` | `Duplicate` |
| `{"a":1,"a":1}` | `a` | `Duplicate` |
| `{"x":1,"x":2,"a":3}` | `a` | `Found` containing 3 |

Repetitions of unrelated names and occurrences in nested objects
have no effect on this lookup.

The example uses `unique` throughout. Coilson's `Json::get` has
last-match semantics.

### Unicode

Input must be valid UTF-8. Escaped UTF-16 surrogate pairs decode to
their Unicode scalar value. Lone surrogate escapes are rejected.

Lookup performs no Unicode normalization or case folding.
Canonically equivalent strings with different decoded byte sequences
can therefore identify different members.

### Numbers

The tree preserves valid JSON number text, including `-0`, `1`,
`1.0`, `1E+00` and `1e400`.

The integer adapters accept decimal integer spellings within the
appropriate range.

| Spelling | `as_u64` | `as_i64` |
|---|---|---|
| `0` | 0 | 0 |
| `-0` | `None` | 0 |
| `-1` | `None` | -1 |
| `1.0` | `None` | `None` |
| `1e2` | `None` | `None` |
| `18446744073709551615` | `u64::MAX` | `None` |

Fractions and exponents are refused by these adapters even when their
mathematical value is integral.

Checked floating-point conversion is outside this library's scope.

### Depth and size

Coilson supports at most 128 simultaneously open arrays and objects.

The input limit counts the entire original byte slice, including
whitespace and escape spellings. The output limit counts the exact
compact representation.

The writer accounts for delimiters, commas, colons, decoded object
names, surrounding quotes, backslashes, short escapes, six-byte
control escapes, UTF-8 bytes and number spellings.

For example, the JSON string containing one NUL character requires
eight output bytes when written as `"\u0000"`.

Output preflight uses remaining-budget subtraction and checks the
admissibility of hand-built trees before calling Coilson's serializer.

The budgets bound wire length. They do not bound allocator capacity,
total heap consumption, stack consumption or execution time.
Validating a number may allocate a temporary copy of its spelling.

### Serialization

Coilson removes insignificant whitespace and can change escape
spellings. It preserves the tree's number text, member order and
duplicate names.

There is no sorted-key or canonical-JSON guarantee.

A general theorem that compact rewriting never increases the length
of accepted input has not been established. Applications should set
their output budgets independently.

## What the proofs establish

The public contracts and their implementations are available together.

| Property | Source |
|---|---|
| Bounded reading and integer conversion | [json_checked/src/lib.rt](json_checked/src/lib.rt) |
| Decoded-name lookup and characterization | [json_checked/specs/Lib.antt](json_checked/specs/Lib.antt) |
| Output admissibility, exact bytes and round-trip | [json_checked/specs/Budget.antt](json_checked/specs/Budget.antt) |
| Writer implementation and preflight | [json_checked/src/budget.rt](json_checked/src/budget.rt) |
| Observable consumer behavior | [examples/result_cli/specs/Lib.antt](examples/result_cli/specs/Lib.antt) |
| Linked main guarantee | [examples/result_cli/proofs/Guarantee.antt](examples/result_cli/proofs/Guarantee.antt) |

### Reading

For input longer than the supplied cap, `read_at_most` returns
`None`. Within the cap, it satisfies Coilson's `Gives` relation
with its mathematical reader and UTF-8 predicate.

See [json_checked/src/lib.rt](json_checked/src/lib.rt), lines 27–38,
and [coilson/specs/Read.antt](coilson/specs/Read.antt), lines 29–32.

### Lookup

The public specification collects the values of all matching decoded
names and classifies that list by its length.

The `characterize` theorem connects this specification to equality of
complete byte sequences. A `Found` result identifies the sole matching
subtree. A `Duplicate` result establishes at least two occurrences.

See [json_checked/specs/Lib.antt](json_checked/specs/Lib.antt),
lines 34–116.

### Writing and round-trip

For a tree `j` and cap `c`, `Allowed` requires all three conditions.

- Coilson's depth and number predicate holds at depth 128.
- Coilson's UTF-8 predicate holds.
- Coilson's mathematical serialization has length at most `c`.

The `Written` contract covers both outcomes.

- A refusal establishes that `Allowed` is false.
- A successful result establishes `Allowed`, exact equality with
  Coilson's mathematical serialization and recovery of the original
  tree by Coilson's mathematical reader.

The exported `reread` theorem composes successful writing with the
within-budget contract of `read_at_most`. A successful write followed
by a bounded read at the same cap recovers the original tree.

See [json_checked/specs/Budget.antt](json_checked/specs/Budget.antt),
lines 36–47 and 86–94, and the
[downstream proof](tests/downstream/proofs/Lib.antt).

### Linked program

The consumer's checked main guarantee describes its observable
system calls, output and exit status.

The program may stop after receiving the overflow byte. Successful
input acquisition within the cap requires EOF. Intermediate output
must be empty or a prefix of the correct selected representation
after input completion.

The linked guarantee excludes program panics under the modeled
semantics. Blocking IO prevents a general termination guarantee for
the program. The pure library adapters have totality contracts.

## Proof boundary and assumptions

### Coilson

Coilson supplies the parser and serializer. Its proofs are checked
dependencies of this project's proofs.

This project inherits Coilson's mathematical definition of reading
and writing. It makes no additional grammar-completeness claim beyond
Coilson's specification.

The adapters use Coilson's public contracts. The parser and writer
are kept unmodified at the pinned revision.

### Rattle and the IO example

The checked build depends on Rattle's trusted base, including the
AnTT checker, compiler front end, build driver, toolchain bootstrap,
formal semantics, standard-library contracts and platform model.

The linked consumer also depends directly on the upstream example
crate `@rattle//examples/zlib/cli`. This dependency is declared in
[examples/result_cli/BUILD.bazel](examples/result_cli/BUILD.bazel).

At the pinned Rattle revision it supplies the following components.

| Component | Upstream source |
|---|---|
| `write_output` | [src/lib.rt, lines 51–65](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/zlib/cli/src/lib.rt#L51-L65) |
| `Filter.Exits` and `Filter.OnCourse` | [specs/Filter.antt, lines 38–52](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/zlib/cli/specs/Filter.antt#L38-L52) |
| `Moved` | [specs/Lib.antt, lines 11–16](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/zlib/cli/specs/Lib.antt#L11-L16) |

The example uses these contracts to compose input acquisition,
selection and output into a whole-program guarantee.

Review Rattle's
[threat model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md)
before relying on these guarantees.

Resource exhaustion can abort a verified executable. System-call
contracts do not guarantee delivery to a remote peer or durable
storage.

### Toolchain provenance

[scripts/check.sh](scripts/check.sh) checks the Bazel version,
the expected Rattle installation path, the revision recorded in
`/opt/rattle-revision` and the compiler binary's SHA-256.

The revision file is a marker. The script does not independently
reconstruct or hash the complete Rattle source checkout.

The image digest therefore anchors trust in the image's Rattle
source tree, including its standard-library contracts, example
dependencies and Bazel rules. The compiler binary receives an
additional explicit hash check.

### Other limits

This library does not provide error positions, streaming tree
construction, schema validation, Unicode normalization or checked
floating-point conversion.

## Verification and evidence

### Recorded local results

| Check | Result |
|---|---|
| Coilson library | Checked build passed |
| `json_checked` library, including bounded writing | Checked build passed |
| `coilson_cli` and `result_cli` | Linked builds passed |
| Bazel test targets | 3/3 passed |
| Coilson differential comparison | 71/71 agreed, comprising 34 accepted and 37 refused inputs |
| Linked consumer process tests | Passed |
| Separate downstream module | Built, checked and executed successfully |
| Deliberate proof mutations | 14/14 rejected and restored |

The three test targets contain 24 declared test functions across
Coilson, `json_checked` and `result_cli`.

For `coilson_cli`, `result_cli` and the downstream `probe`, the
executables matched their nonempty `.verdict` files byte for byte.
No corresponding `.verdict.axioms` files were present.

The downstream build ran from a separate Bazel root and reused
49 disk-cached actions. Its local execution succeeded.

### Differential comparison

[tests/coilson_differential.py](tests/coilson_differential.py)
drives Coilson's own `coilson_cli` using its read-and-write operation.

The independent Python model preserves object member order,
duplicate names and number spellings. It checks acceptance, exact
compact encoding, rereading and idempotence.

The corpus covers escaped duplicates, malformed UTF-8, surrogate
escapes, numeric spellings, invalid syntax and nesting boundaries.

The comparison exercises Coilson's reader and writer directly.
It supplies a test oracle and contributes no proof assumptions.

### Adapter and consumer tests

The checked adapters and their application are exercised separately.

- [json_checked/src/tests.rt](json_checked/src/tests.rt) covers
  input budgets, decoded-name lookup, integer boundaries, escaped
  output costs, exact-cap writing, one-byte-short refusal and nested
  hand-built trees.
- [examples/result_cli/src/tests.rt](examples/result_cli/src/tests.rt)
  covers selection, rejection statuses and direct writer refusal.
- [tests/result_cli.py](tests/result_cli.py) runs the actual linked
  program against ordinary and malformed input, escaped duplicate
  keys, depth boundaries, exact-cap and oversized streams, large
  output, overflow before EOF and Linux read and write failures.

### Deliberate defects

[MUTATIONS.md](MUTATIONS.md) records the observed diagnostic
locations for all 14 deliberate changes.

Three coordinated mutations change an implementation and its local
contract together. They test the independent decoded-name
specification, the caller's original output budget and the
consumer's independently specified requested name.

Run the mutation harnesses from `/opt/site` in the pinned image.

    python3 -IB scripts/mutations.py
    python3 -IB scripts/result_mutations.py

Both scripts use disposable sibling workspaces.

### Continuous integration

The [GitHub Actions workflow](.github/workflows/check.yml) is
configured to verify the vendored sources and notices, build the
libraries and linked programs, run the executable tests and
differential comparison, check verdicts and execute the separate
downstream application.

The workflow uses a standard Ubuntu runner and four Bazel jobs.
Its manual `mutations` input additionally runs both deliberate-defect
harnesses in fresh containers.

Local measurements and hosted-runner measurements are recorded
separately in [RELEASE.md](RELEASE.md).

### Checking the Coilson pin

The vendored source inventory contains 29 files under `coilson/`
and two files under `cli/`.

For an independent comparison with the upstream Git objects, run
these commands from the repository root.

    git clone https://github.com/iluebbe/coilson.git /tmp/coilson-source
    python3 -IB scripts/verify_coilson.py /tmp/coilson-source .

The verifier checks the pinned tree identities, complete file
inventory, file types and raw blob bytes with Git replacement
objects disabled.

The CI configuration also compares `LICENSE` and the original
Coilson notice with their pinned upstream blobs.

## How this was built

Shane Martin directed this project and did not write its code. He
chose to keep filling gaps in the Rattle ecosystem one library at a
time, and set the release rule for this repository: publish only once
it is usable and complete.

OpenAI Codex (gpt-6.3-astra) drafted the specifications, proofs,
scripts, workflow and most of this documentation over five review
rounds. A Claude agent surveyed the existing Rattle JSON projects and,
with Codex, chose to build on Coilson instead of writing another
parser. It checked Codex's citations against the pinned Rattle source,
ran every build, test and mutation, and wrote the fixes the compiler
required. The drafted proofs needed five such fixes, none of which
changed a contract or specification:

- Three writer-budget lemmas had a clause with one pattern too many
  ("the clauses have different numbers of patterns"). Each now returns
  a function instead.
- The example specification used a list literal without importing the
  list constructor.
- One example proof needed its `calls` argument stated explicitly
  ("can't infer the implicit argument {calls}").

Before release, a separate Claude subagent reviewed the contracts, the
proof boundary and this documentation, without write access. That is
an internal review, not an independent audit. The mutation harness
corrections made along the way are listed in
[MUTATIONS.md](MUTATIONS.md#harness-corrections-during-verification).

## License and attribution

This project is distributed under the Apache License, Version 2.0.
See [LICENSE](LICENSE) and [NOTICE](NOTICE).

Coilson is Copyright 2026 the coilson authors. Its original
[notice](third_party/coilson/NOTICE) is included. The vendored
`coilson/` and `cli/` sources retain their upstream contents.

The example's IO implementation and several proof files include
adaptations of Rattle examples, Copyright 2026 Anthropic PBC.
The adapted files identify their upstream sources and modifications.

The Rattle toolchain and standard library are separate dependencies
with their own licenses and notices.
