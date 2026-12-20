# Release verification

A release candidate is identified by its complete Git commit SHA.

Record the evidence for the exact revision being published. A new
source, specification, proof, build-rule or dependency change requires
the affected checks to be repeated.

## Source and dependencies

- [x] The checkout contains the complete pinned coilson/ and cli/ trees.
- [x] The raw-object verifier accepts all 31 files.
- [x] LICENSE matches the pinned Apache-2.0 license blob.
- [x] third_party/coilson/NOTICE matches the pinned upstream notice.
- [x] Modified upstream-derived files retain attribution and change notices.
- [x] The release contains no collaboration logs, local credentials,
      scratch workspaces, private handoff notes or build outputs.
- [x] The Rattle revision, compiler hash, Bazel version and image digest
      match the documented pins.

## Checked build

- [x] Coilson library recheck passes.
- [x] Coilson executable tests pass.
- [x] json_checked recheck passes with the bounded writer included.
- [x] json_checked executable tests pass.
- [x] The linked result_cli proof checks its actual main guarantee.
- [x] The result_cli executable tests pass.
- [x] `result_cli`, `coilson_cli` and the downstream `probe` each match their nonempty `.verdict` byte for byte.
- [x] None has a `.verdict.axioms` file or symlink.
- [x] No unproved module, unchecked build, added axiom, proof hole,
      weakened contract or additional caller precondition was introduced.
- [x] The separate downstream module builds and executes successfully.

## Independent executable evidence

- [x] `tests/coilson_differential.py` agrees with `coilson_cli` on all 71 cases.
- [x] `tests/result_cli.py` passes against the linked `result_cli`.
- [x] Malformed UTF-8 and lone surrogate inputs are rejected.
- [x] Escaped duplicate result names produce status 4.
- [x] Depth 128 succeeds and depth 129 fails.
- [x] Exact-cap output and one-byte-short refusal are exercised.
- [x] Input overflow is rejected without waiting for EOF.
- [x] Linux read and write failures produce status 1.
- [x] Writer refusal is tested directly with an insufficient cap.

## Deliberate defects

- [x] J1 through J14 each fail at the intended proof obligation.
- [x] J7, J13 and J14 fail at the independent specification boundary.
- [x] Every restored source builds successfully.
- [x] The evidence identifies the exact source edits and diagnostics.
- [x] No unrelated compiler, syntax, infrastructure or resource failure
      was counted as a rejected defect.

## Public readiness

- [x] A standard GitHub-hosted runner completes the checked workflow.
- [x] The recorded workflow conclusion is successful for this commit.
- [x] Record measured runtime, available memory and peak memory where available.
- [x] README installation steps work from a clean external checkout.
- [x] README verification counts are measured and linked to evidence.
- [x] README contains no unresolved editorial placeholders.
- [x] The construction and authorship section accurately describes roles.
- [x] A reviewer separate from the drafting model (a Claude subagent; internal,
      not an audit) has examined the public contracts, implementation,
      proof boundary, mutation diagnostics and release instructions.
- [x] Review findings are resolved or explicitly accepted and documented.

## Local verification before release

The local Linux amd64 recheck passed all four build targets and all three test targets. The Coilson comparison agreed on 71/71 cases. The linked process tests passed. A separate downstream root built and ran `probe` successfully with 49 Bazel disk-cache hits. All three binaries matched their nonempty verdicts and had no axioms sidecars.

[All 14 deliberate defects](MUTATIONS.md) were rejected and the restored builds passed. The cold local recheck took about 46 minutes under Rosetta on Apple Silicon. The measured cgroup peak was 11.16 GB.

## Hosted verification

[Run 50588785621](https://github.com/martinshane/rattle-json-library/actions/runs/50588785621) passed on commit `ed81564e205b394964bf20f397018da84b48c400` (GitHub-hosted `ubuntu-24.04`, private-repository runner, MemTotal 7962880 kB). The job took 42 minutes 15 seconds; the project check took about 21 minutes and the downstream check about 19 minutes. Peak cgroup memory was 7,318,634,496 bytes (project) and 7,310,376,960 bytes (downstream). Freeing preinstalled runner software raised free disk from 16 GB to 38 GB; the first run, without that step, ran out of disk while checking the standard library. The manual `mutations` input was not used; the mutation results above are local.

A separate Claude subagent performed a read-only internal review. No external audit is claimed.

## Evidence for the release commit

Complete the checklist and table for the exact revision being published. Keep the local measurements above separate from hosted results.

| Item | Recorded value |
|---|---|
| Release commit | `ed81564e205b394964bf20f397018da84b48c400` (checked tree). Later commits change only README.md and RELEASE.md. |
| Toolchain image digest | `ghcr.io/martinshane/rattle-toolchain@sha256:31c9d8ccd5b2340cdeeaab08a767a8aa426a063632bd0c123c2c7d358234e137` |
| Compiler SHA-256 | `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` |
| CI run URL | https://github.com/martinshane/rattle-json-library/actions/runs/50588785621 |
| Checked target results | 4 of 4 build targets passed `--config=recheck` (`checked=off`) locally and in CI |
| Executable test counts | 3 of 3 Bazel test targets passed; `tests/result_cli.py` 21 of 21 cases passed |
| Differential comparison count | 71 of 71 cases agree |
| Mutation results and diagnostic archive | 14 of 14 rejected at the recorded locations; diagnostics quoted per row in [MUTATIONS.md](MUTATIONS.md); raw logs kept by the maintainer |
| Consumer verdict SHA-256 | `result_cli` `bd4271b295d1ca2220cbc378716704871efd6af8f3ff1888f4597f6f3e2a4c64` (equal to the executable; no axioms sidecar) |
| Downstream verdict SHA-256 | `probe` `cc5db66f3ec4328456d662ae82f941a2638e8b5efba0e588176f080fe3c7bfea` (equal to the executable; no axioms sidecar) |
| Runtime and memory measurements | Local: about 46 minutes cold under Rosetta, 11.16 GB peak. Hosted: 42 minutes, 7.32 GB peak on a 7.6 GiB runner |
| Independent reviewer and review reference | A separate Claude subagent (not Codex, which drafted the candidate) reviewed read-only before release; its findings were resolved. This is an internal review, not an independent audit |

Publish only after the release evidence is complete.
