# Proof mutation results

**14 of 14 deliberate defects were rejected at the intended proof
obligations.** All restored builds passed.

These experiments test whether the checked contracts distinguish
selected incorrect implementations from the intended behavior.
Three experiments also change a local contract to agree with an
incorrect implementation, leaving an independently specified
requirement intact.

## Environment

| Component | Value |
|---|---|
| Rattle revision | `3237c1496bb7566637d2bacf51c67d8c984d4e56` |
| Compiler SHA-256 | `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` |
| Toolchain image SHA-256 | `31c9d8ccd5b2340cdeeaab08a767a8aa426a063632bd0c123c2c7d358234e137` |
| Coilson revision | `2d7e38c153ea8cd4dddeb8e41cc216ddd5085c11` |
| Target | Linux amd64 |
| Bazel | `9.3.1` |
| Configuration | `--config=recheck --jobs=4` |

The recorded runs used local Apple Silicon hardware with Linux amd64
execution through Rosetta.

The tables report observed compiler diagnostics. For generated goals,
the first location identifies the function declaration and the second
identifies the goal's source line. Explicit AnTT proof failures include
the compiler's line and column.

The witnesses describe concrete inputs that distinguish the intended
behavior from the edited source. The compiler rejected the mutated
builds before they could produce checked executables.

## Reading and lookup

The executable replacements are defined in
[scripts/mutations.py](scripts/mutations.py). Each changes one
contiguous span of `json_checked/src/lib.rt`.

| ID | Defect | Witness and required behavior | Result |
|---|---|---|---|
| J1 | Reject input exactly at the cap | `0`, cap 1, must succeed | Rejected at `src/lib.rt:28`, `returns-then-len-max_bytes-clause-within`, line 36 |
| J2 | Permit one byte beyond the cap | `0`, cap 0, must fail | Rejected at `src/lib.rt:28`, `returns-clause-over`, line 38 |
| J3 | Keep the first matching member | `{"a":1,"a":2}`, query `a`, must be `Duplicate` | Rejected at `src/lib.rt:58`, `returns-in-Found`, line 73 |
| J4 | Keep the last matching member | `{"a":1,"\u0061":2}`, query `a`, must be `Duplicate` | Rejected at `src/lib.rt:58`, `returns-in-Found`, line 73 |
| J5 | Restore `Found` on a third match | `{"a":1,"a":2,"a":3}`, query `a`, must be `Duplicate` | Rejected at `src/lib.rt:58`, `returns-in-Duplicate`, line 74 |
| J6 | Compare only name lengths | `{"b":0}`, query `a`, must be `Missing` | Rejected at `src/lib.rt:58`, `returns-then-not-len-len`, line 69, `returns-in-Missing`, line 72, and `returns-in-Found`, line 73 |
| J7 | Change both the comparison and its local contract to length equality | `{"a":1,"b":2}`, query `a`, must be `Found(1)` | Rejected at `proofs/Lib.antt:53:5`, `unique-loop-item-preserved` |
| J11 | Convert `-1` to unsigned zero | `-1` must give `None` | Rejected at `src/lib.rt:104`, `returns-then-eq`, line 111 |

All paths in this table are relative to `json_checked/`.

### Independent lookup specification

J7 changes the executable comparison and the corresponding comparison
in `visit`'s local postcondition together.

The public `hits` function still compares complete decoded names.
The `exact-hits` theorem characterizes its result using equality of
complete byte lists.

See [json_checked/specs/Lib.antt](json_checked/specs/Lib.antt),
lines 34–46 and 56–116.

The local transition can no longer establish the unchanged loop
invariant. The compiler reported the failure at the final
`grind_qf (moved)` in
[json_checked/proofs/Lib.antt](json_checked/proofs/Lib.antt),
line 53.

The diagnostic said that `grind_qf` finds no proof, but the goal
may hold. This is a recorded proof-checking failure. The concrete
witness explains the semantic defect independently.

## Writer

These replacements are defined in
[scripts/mutations.py](scripts/mutations.py) and change
`json_checked/src/budget.rt`.

| ID | Defect | Witness and required behavior | Result |
|---|---|---|---|
| J8 | Reject an exact payment in `charge` | `null`, cap 4, must succeed | Rejected at `src/budget.rt:11`, `returns-then-cap-cost`, line 15 |
| J9 | Charge two bytes for a six-byte control escape | `"\u0000"` needs eight bytes including quotes and must fail at cap 4 | Rejected at `src/budget.rt:22`, `returns`, line 34 |
| J10 | Return `None` for every write | `null`, cap 4, must succeed | Rejected at `src/budget.rt:179`, `returns-then-max_bytes-max_bytes`, line 182 |
| J13 | Reserve one byte in both preflight and its local contract | `null`, cap 4, must succeed without a spare byte | Rejected at `proofs/RoundTrip.antt:22:31`, `budget-write_at_most-returns-in-None` |

All paths in this table are relative to `json_checked/`.

### Refusal must be justified

The independent public definition in
[json_checked/specs/Budget.antt](json_checked/specs/Budget.antt),
lines 36–47, requires a refusal to establish that `Allowed` is false.

J10 demonstrates why this direction matters. An implementation that
always refuses cannot satisfy the contract.

J13 changes the local `Measured` postcondition from `cap` to `cap - 1`
and changes the executable call to use `cap.saturating_sub(1)`.

The public `Written` specification continues to use the caller's
original cap. A tree that fits exactly may therefore be refused by
the mutated preflight while remaining admissible under `Allowed`.

The compiler rejected the proof at the transfer of the byte bound in
[json_checked/proofs/RoundTrip.antt](json_checked/proofs/RoundTrip.antt),
line 22. The reported unsolved obligation required the serialized
length to be at most `max_bytes - 1`.

## Linked example

The executable replacements are defined in
[scripts/result_mutations.py](scripts/result_mutations.py).
Both change one contiguous span of `examples/result_cli/src/main.rt`.

The witness for both experiments is `{"result":7,"reason":8}`.
The clean executable returned status 0 and wrote exactly `7`.
The changed selection would choose `8`.

| ID | Defect | Result |
|---|---|---|
| J12 | Change the lookup call from `result` to `reason` while retaining the original local contract | Rejected at `src/main.rt:60`, `find` goal `returns`, line 63 |
| J14 | Change both the lookup call and its local contract to `reason` | Rejected at `proofs/Lib.antt:64:7`, `project-returns` |

Paths in this table are relative to `examples/result_cli/`.

### Independent requested name

J12 leaves `find`'s contract unchanged. The generated return goal
still requires the classification of all decoded `result` members.

J14 changes both `find`'s contract and its implementation. The
independent `wanted` definition continues to specify `result` in
[examples/result_cli/specs/Lib.antt](examples/result_cli/specs/Lib.antt),
lines 40–48.

The rejection occurred at the requested-name equation in
[examples/result_cli/proofs/Lib.antt](examples/result_cli/proofs/Lib.antt),
line 64. Under the restricted facts available to `grind_qf`, the
diagnostic exhibited an observed `Missing` result and a required
`Found` result.

That diagnostic and the concrete 7-versus-8 witness illustrate
different consequences of selecting the wrong field.

For both experiments the harness restored the original source,
rebuilt the linked consumer, compared the executable byte for byte
with its nonempty verdict, checked the absence of a verdict axioms
sidecar and reran the clean witness successfully.

## Reproducing the experiments

Use the pinned Linux amd64 image and source layout described in
[README.md](README.md). Run from `/opt/site` with the vendored sources
present.

    python3 -IB scripts/mutations.py
    python3 -IB scripts/result_mutations.py

The first command covers J1–J11 and J13. Individual adapter mutations
can also be selected.

    python3 -IB scripts/mutations.py J1 J7 J11
    python3 -IB scripts/mutations.py J8 J9 J10 J13

The second command covers J12 and J14.

Each script creates a temporary sibling workspace so the relative
Rattle dependency continues to resolve. A fresh workspace may require
another cold proof build.

The harnesses check the following conditions.

1. The unmodified baseline builds successfully.
2. Each mutation has exactly one matching source location.
3. The changed bytes are the intended replacement.
4. The compiler rejects the changed build at the required obligation.
5. The exact original source bytes are restored.
6. The restored build succeeds.

The adapter harness also runs the executable tests before and after
the mutation sequence. The consumer harness checks the linked verdict
and executes the clean selection witness.

Preserve stdout and stderr when collecting release evidence.

An unmatched diagnostic fails the experiment. Syntax errors, missing
imports, compiler faults, unrelated proof failures and infrastructure
or resource failures do not count as successful rejections.

## Harness corrections during verification

Four issues were identified while collecting the results.

- **Generated goal punctuation.** The diagnostic matcher now accepts
  the comma in the pinned compiler's `goal NAME, line N` format.
- **Explicit proof failure wording.** An early run stopped at J7 even
  though the compiler rejected the intended proof line. The diagnostic
  matcher for J7, J13 and J14 now recognizes `finds no proof` in
  addition to the previously recognized wording. The proof-location
  requirements were retained.
- **Bazel shutdown.** A defunct JVM under the container's PID 1 caused
  a final `bazel shutdown` to return 36. Shutdown is now best-effort.
  Baseline, rejection, restoration and rebuild checks remain mandatory.
- **Verdict materialization.** The first consumer experiment stopped
  before applying a mutation because a disk-cache hit left the
  intermediate verdict unavailable on disk. The container's Bazel
  configuration was changed to `build --remote_download_outputs=all`.
  The consumer verdict checks were retained.

The reported totals come from completed runs after these corrections.
Aborted runs contributed no rejection counts.

## Scope

The successful experiments show that the pinned checker rejected these
14 deliberate changes at the recorded obligations.

Mutation testing supplements the checked proofs. It cannot establish
that every possible defect would be detected, that every specification
captures its intended meaning, or that the trusted toolchain is sound.

The general claim that compact rewriting never increases the length of
an accepted input remains unproved.
