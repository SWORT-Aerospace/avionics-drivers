<!-- SPDX-License-Identifier: Apache-2.0 -->
# Sample deliverable: before and after study

> **This is SWORT's own run, not customer work.** It shows the form a before
> and after study takes. Software in the loop only, ArduCopter 4.7.3 built from
> source. Not a certification and not a claim about real interference.

## The question

Does adding a second GPS receiver with EKF lane affinity change how the
vehicle holds position under GPS faults?

## The answer

**Yes when the fault reaches one receiver. No when it reaches both.**

| Configuration | Fault reaches | Grade | Points |
|---|---|---|---|
| Stock, one receiver | receiver 1 | D | 5 of 14 |
| Second receiver, lane affinity | receiver 1 only | **A** | 14 of 14 |
| Second receiver, lane affinity | both receivers | **D** | 5 of 14 |

A second receiver protects against a receiver that fails or is fed bad data on
its own. It does not protect against a jammer or spoofer near the aircraft,
which reaches both.

## The comparison report

<p align="center">
  <img src="../figures/sample-comparison.png" alt="Comparison report: grade D to grade A, with the limits of the reading stated at the top and each scenario listed before and after" width="88%">
</p>

The report is one self-contained file, produced by `srk compare`:

- [sample-comparison.html](sample-comparison.html): stock against two
  receivers, fault on one. Machine-readable form:
  [sample-comparison.json](sample-comparison.json).
- [sample-comparison-both-receivers.html](sample-comparison-both-receivers.html):
  stock against two receivers, fault on both. No scenario changes.

Download a file and open it in a browser; GitHub shows HTML as source.

## What the customer would receive

1. The two comparison reports above.
2. A scorecard for each configuration, with every flight record.
3. The suite hash and grading version, so the grades can be recomputed with
   the open tool.
4. This reading of the result, with the limits below.

## Limits of this study

- Simulation. The fault models are ArduPilot's own.
- Three flights per scenario. The grade A configuration was flown twice, a day
  apart, with the same verdict in every scenario both times.
- The only change was three parameters (`SIM_GPS2_ENABLE 1`, `GPS2_TYPE 1`,
  `EK3_AFFINITY 1`). A real second receiver has its own antenna placement,
  wiring and failure modes, none of which is modelled.
- One autopilot release.

Full experiment record: [DUAL-RECEIVER.md](../harness/DUAL-RECEIVER.md).
