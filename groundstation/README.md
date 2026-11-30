<!-- SPDX-License-Identifier: Apache-2.0 -->
# SWORT Ground Station

A self-contained web replay of a GNSS attack flight — SWORT's answer to a
vendor ground station, built around the one thing that matters for
resilience: **where the aircraft really is versus where its autopilot thinks
it is.**

Open [`index.html`](index.html) in any browser. No install, no server, no
network. It ships with the eight `standard-v1` flights already loaded; pick a
scenario, press play, and watch the attack move the real aircraft (blue)
while the estimate (red) stays near the target.

<p align="center">
  <img src="../docs/figures/groundstation.png" alt="SWORT Ground Station replaying a slow-drift spoof" width="92%">
</p>

## What it shows

- **Map** — true track vs. estimated track in metres from the hold point,
  with a live "it thinks it's here / it's actually here" connector.
- **Telemetry** — mode, fix, satellites, altitude, the EKF innovation ratio
  against ArduPilot's 0.80 alarm, live excursion and estimate error.
- **Timeline** — scrub through the flight; attack, failsafe and clear are
  marked.

## Replay your own flight

Drag any `srk` flight record (`.jsonl`, from `srk test`) onto the page and it
is parsed and replayed in the browser — nothing is uploaded.

## Regenerate the bundled flights

```sh
python harness/tools/export_groundstation.py runs/your-run --out groundstation/flights.js --one-per-scenario
```

## Publish it (optional)

Enable GitHub Pages (Settings → Pages → Source: GitHub Actions), then run the
**pages** workflow once. The station goes live at
`https://swort-aerospace.github.io/avionics-drivers/`.
