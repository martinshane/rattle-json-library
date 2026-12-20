# Release verification

A release candidate is identified by its complete Git commit SHA.

Record the evidence for the exact revision being published. A new
source, specification, proof, build-rule or dependency change requires
the affected checks to be repeated.

## Source and dependencies

- [ ] The checkout contains the complete pinned coilson/ and cli/ trees.
- [ ] The raw-object verifier accepts all 31 files.
- [ ] LICENSE matches the pinned Apache-2.0 license blob.
- [ ] third_party/coilson/NOTICE matches the pinned upstream notice.
- [ ] Modified upstream-derived files retain attribution and change notices.
- [ ] The release contains no collaboration logs, local credentials,
      scratch workspaces, private handoff notes or build outputs.
- [ ] The Rattle revision, compiler hash, Bazel version and image digest
      match the documented pins.

## Checked build

- [ ] Coilson library recheck passes.
- [ ] Coilson executable tests pass.
- [ ] json_checked recheck passes with the bounded writer included.
- [ ] json_checked executable tests pass.
- [ ] The linked result_cli proof checks its actual main guarantee.
- [ ] The result_cli executable tests pass.
- [ ] `result_cli`, `coilson_cli` and the downstream `probe` each match their nonempty `.verdict` byte for byte.
- [ ] None has a `.verdict.axioms` file or symlink.
- [ ] No unproved module, unchecked build, added axiom, proof hole,
      weakened contract or additional caller precondition was introduced.
- [ ] The separate downstream module builds and executes successfully.

## Independent executable evidence

- [ ] `tests/coilson_differential.py` agrees with `coilson_cli` on all 71 cases.
- [ ] `tests/result_cli.py` passes against the linked `result_cli`.
- [ ] Malformed UTF-8 and lone surrogate inputs are rejected.
- [ ] Escaped duplicate result names produce status 4.
- [ ] Depth 128 succeeds and depth 129 fails.
- [ ] Exact-cap output and one-byte-short refusal are exercised.
- [ ] Input overflow is rejected without waiting for EOF.
- [ ] Linux read and write failures produce status 1.
- [ ] Writer refusal is tested directly with an insufficient cap.

## Deliberate defects

- [ ] J1 through J14 each fail at the intended proof obligation.
- [ ] J7, J13 and J14 fail at the independent specification boundary.
- [ ] Every restored source builds successfully.
- [ ] The evidence identifies the exact source edits and diagnostics.
- [ ] No unrelated compiler, syntax, infrastructure or resource failure
      was counted as a rejected defect.

## Public readiness

- [ ] A standard GitHub-hosted runner completes the checked workflow.
- [ ] The recorded workflow conclusion is successful for this commit.
- [ ] Record measured runtime, available memory and peak memory where available.
- [ ] README installation steps work from a clean external checkout.
- [ ] README verification counts are measured and linked to evidence.
- [ ] README contains no unresolved editorial placeholders.
- [ ] The construction and authorship section accurately describes roles.
- [ ] An independent reviewer has examined the public contracts, implementation,
      proof boundary, mutation diagnostics and release instructions.
- [ ] Review findings are resolved or explicitly accepted and documented.

## Local verification before release

The local Linux amd64 recheck passed all four build targets and all three test targets. The Coilson comparison agreed on 71/71 cases. The linked process tests passed. A separate downstream root built and ran `probe` successfully with 49 Bazel disk-cache hits. All three binaries matched their nonempty verdicts and had no axioms sidecars.

[All 14 deliberate defects](MUTATIONS.md) were rejected and the restored builds passed. The cold local recheck took about 46 minutes under Rosetta on Apple Silicon. The measured cgroup peak was 11.16 GB. Hosted results are pending.

A separate Claude subagent performed a read-only internal review. No external audit is claimed.

## Evidence for the release commit

Complete the checklist and table for the exact revision being published. Keep the local measurements above separate from hosted results.

| Item | Recorded value |
|---|---|
| Release commit | Pending |
| Toolchain image digest | Pending |
| Compiler SHA-256 | Pending |
| CI run URL | Pending |
| Checked target results | Pending |
| Executable test counts | Pending |
| Differential comparison count | Pending |
| Mutation results and diagnostic archive | Pending |
| Consumer verdict SHA-256 | Pending |
| Downstream verdict SHA-256 | Pending |
| Runtime and memory measurements | Pending |
| Independent reviewer and review reference | Pending |

Publish only after the release evidence is complete.
