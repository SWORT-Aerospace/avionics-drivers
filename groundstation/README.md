<!-- SPDX-License-Identifier: Apache-2.0 -->
# SWORT Ground Station

A self-contained web replay of a GNSS attack flight, SWORT's answer to a
vendor ground station, built around the one thing that matters for
resilience: **where the aircraft really is versus where its autopilot thinks
it is.**

Open [`index.html`](index.html) in any browser. No install, no server, no
network. It ships with the eight `standard-v1` flights already loaded; pick a
scenario, press play, and watch the attack move the real aircraft (white
track) while the estimate (amber track) stays near the target.

<p align="center">
  <img src="../docs/figures/groundstation.png" alt="SWORT Ground Station replaying a slow-drift spoof" width="92%">
</p>

## What it shows

- **Map**, true track vs. estimate track in metres from the hold point, with
  a live connector between where the aircraft is and where it believes it is.
  The legend is explicit that the true track is not known to the autopilot.
- **Assessment**, an evidence-backed status (for example NAV DISPLACED) that
  states only what the record supports: the measured displacement, that the
  autopilot still reports GUIDED with little estimate error, and the recorded
  EKF ratio against the 0.80 alarm. It does not infer a cause, and missing
  evidence reads as UNAVAILABLE, never as a favourable zero.
- **Recorded vehicle telemetry** (what the aircraft reported) and **Simulation
  reference** (what the test environment supplies) are read out in separate
  panels, so simulator-derived numbers are never shown as the aircraft's own.
- **Timeline**, scrub through the flight; attack, mode change and clear are
  marked.
- **Grade badge**, the letter grade from the authoritative Python scorecard
  exported with the run. The browser never computes a grade of its own; a
  withheld or absent grade reads `n/a`. A record you drag in is replayed but
  shown ungraded.
- **Header and footer** carry a simulation platform label, a build serial,
  accurate repository licensing language (Apache-2.0, public; no official
  distribution determination), and the per-record provenance of the replay.

## Replay your own flight

Drag any `srk` flight record (`.jsonl`, from `srk test`) onto the page and it
is parsed and replayed in the browser, nothing is uploaded.

## Regenerate the bundled flights

```sh
python harness/tools/export_groundstation.py runs/your-run --out groundstation/flights.js --one-per-scenario
```

## Publish it (optional)

Enable GitHub Pages (Settings → Pages → Source: GitHub Actions), then run the
**pages** workflow once. The station goes live at
`https://swort-aerospace.github.io/avionics-drivers/`.
