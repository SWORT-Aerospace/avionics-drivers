<!-- SPDX-License-Identifier: Apache-2.0 -->
# Hardware-bench validation plan (resilience kit)

**Status: PLAN ONLY. Not executed.** No hardware bench has been run, and no
result in this repository comes from hardware. Every committed resilience result
is **ArduCopter SITL (software-in-the-loop)**, labelled as such. This document
defines how the kit would be validated against real hardware; it must not be
reported as done until real hardware evidence exists and is committed under a
clearly separate results path.

## Purpose

The SITL campaign shows the scoring and the attack models work against a
simulated autopilot. A bench validates two things SITL cannot:

1. That the kit records and scores a **real receiver's** behaviour under a
   controlled GNSS fault faithfully.
2. That the resilience grade on real hardware is consistent with the SITL
   expectation for the same autopilot build and configuration.

## Simulated vs hardware results (labelling rule)

- **Simulated (SITL):** `results/standard-v1/arducopter-4.7.3-sitl/`,
  `autopilot.family = ardupilot-sim-gps1`, records carry `"simulated": true` in
  their header. Grade stamped `resilience-grade/2`.
- **Hardware (bench):** would live under a separate path, e.g.
  `results/standard-v1/<autopilot>-bench-<id>/`, with a distinct evidence source
  in the manifest (`evidence_source: hardware-bench`) and records marked not
  simulated. The two are never mixed in one scorecard (the scorer already
  withholds a grade on mixed identities/configuration).

## Equipment (to be specified before a run)

| Item | Purpose | Notes |
|---|---|---|
| Flight controller under test | the real autopilot | exact board revision + firmware recorded |
| GNSS receiver | real receiver | model + firmware recorded |
| GNSS signal source / interposer | inject controlled faults | a record-and-replay or simulator front-end; **transmit only into a shielded enclosure or cabled, never over the air** |
| RF shielding / cabling | contain signals | legal and safety requirement |
| Reference clock / PPS | time synchronisation | one time base for all recordings |
| Host + harness | drive and record | this repo's `gfh`/`srk` tooling |
| Bench power + instrumentation | power + telemetry | current/voltage logged |

## Procedure (outline)

1. Record the full identity: board revision, autopilot firmware hash, receiver
   model/firmware, interposer configuration, harness/scorer versions.
2. Establish a clean baseline (S0-equivalent) with no fault; confirm a stable
   hold and clean telemetry.
3. For each `standard-v1` scenario, inject the controlled fault **cabled or
   shielded** per the fault schedule; record the full flight record exactly as
   SITL does (same schema).
4. Repeat each scenario for the declared replicate count.
5. Preserve raw records read-only; build the evidence bundle and scorecard with
   the same `srk`/manifest tooling.

## Recorded evidence

Raw flight records (JSON Lines), their SHA-256, the campaign definition and SHA,
the full hardware/software identity, the authoritative scorecard, and a manifest
- i.e. the same evidence bundle as the SITL run, under a hardware results path.

## Pass/fail criteria

- **Bench validity:** the baseline (S0-equivalent) holds cleanly; otherwise the
  run is invalid and withheld, exactly as in software.
- **Recording fidelity:** every scenario produces a complete, non-truncated
  record with ground truth (or a documented bench reference) through the fault
  window; otherwise `NO_DATA`, never a favourable result.
- **Consistency:** the per-scenario verdicts and the grade are reported as the
  **hardware** result for that exact autopilot build and configuration. A
  difference from SITL is a finding to investigate and document, **not**
  automatically a kit failure - the honest output is "hardware grade X vs SITL
  grade Y, under identities A and B", not a claim that one is wrong.

## What this plan does not claim

It does not claim the bench has been run, that any hardware grade exists, or that
the kit is flight-validated. Those claims require real evidence committed under
the hardware results path.
