<!-- SPDX-License-Identifier: Apache-2.0 -->
# Evidence bundle (resilience kit)

An evidence bundle is everything another person needs to reproduce a resilience
result and to tell what changed between two reports. The committed example is
`results/standard-v1/arducopter-4.7.3-sitl/`.

## Contents

| Part | What | Where |
|---|---|---|
| Raw inputs | all raw flight records (JSON Lines), preserved read-only | `records.tar.gz` |
| Scenario definition | the frozen suite and its SHA | `standard-v1` (code), SHA in every record and the manifest |
| Configuration | the autopilot's recorded settings (failsafe/EKF), launch style | record headers, manifest `autopilot.settings_readback` |
| Software versions | harness version, and the scorer's `grading_version` | manifest `scorer` |
| Processing version | the grading version that produced the scorecard | `grading_version: resilience-grade/2` |
| Authoritative scorecard | the grade and per-scenario verdicts | `scorecard.json` / `.html` (prior version kept as `scorecard.v1.*`) |
| Manifest | per-record and tarball SHA-256, identities, grade, reproduce command | `MANIFEST.md` / `MANIFEST.json` |
| Known limitations | what the run does and does not show | `RESULTS.md` |

Regenerate it:

```sh
mkdir -p /tmp/run && tar xzf records.tar.gz -C /tmp/run
srk score /tmp/run --vehicle "ArduCopter 4.7.3 SITL (quad-X reference)"
python harness/tools/make_manifest.py /tmp/run --vehicle "ArduCopter 4.7.3 SITL (quad-X reference)" \
    --tarball records.tar.gz --out-md /tmp/MANIFEST.md --out-json /tmp/MANIFEST.json
```

## Checksums establish integrity, not truth

A SHA-256 in the manifest proves that **a file is the same bytes** it was when
hashed - it detects corruption or substitution. It does **not** prove the
measurement in the file is **correct**, that the run was done properly, or that
the grade is right. Integrity and validity are different claims:

- **Integrity (what the checksum gives you):** "this record is unaltered."
- **Validity (what the checksum does NOT give you):** "this record faithfully
  measures what it claims." Validity comes from the baseline control, the
  evidence gates (ground truth through the fault window, completion, freshness),
  identity compatibility, and - for hardware - the bench validation plan.

So a bundle with matching checksums can still carry an **invalid** run; the
scorer withholds a grade in that case and says why. A matching checksum on a
withheld-grade bundle means "the evidence of the problem is intact", not "the
problem went away".

## Simulated vs hardware

Every committed bundle today is **SITL (simulated)**, labelled
`"simulated": true` in the records and `ardupilot-sim-gps1` as the family. A
hardware bundle would live under a separate results path and be marked as a
hardware evidence source; the two are never combined in one scorecard. See
[HARDWARE-BENCH-VALIDATION.md](HARDWARE-BENCH-VALIDATION.md).
