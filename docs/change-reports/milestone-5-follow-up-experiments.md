<!-- SPDX-License-Identifier: Apache-2.0 -->
# Change report: follow-up experiments

Branch `claude/dual-receiver-mitigation`, from `main` at `1a7d059`.
Simulation, replay and public data only. No flight, no hardware.

**End status: four experiments run and recorded, each with its limits. Nothing
here is bench ready or flight ready.**

## What was asked and what happened

| Item | Outcome |
|---|---|
| Test a real mitigation: second receiver with EKF lane affinity | Done. D to A when faults reach one receiver; D when they reach both |
| Grade a second autopilot | Partly. ArduCopter 4.6.3 graded F. It is a second release of the same autopilot. PX4 is not supported by the harness |
| Catch the constant-bias failure | Done in simulation, protocol version 2. Assumes surveyed control points |
| Fix the eager return rule | Done in simulation, protocol version 2. Recovers most of the loss, not all |
| Real point clouds through Terrain Watch | Done as a no-change test only. No repeat pair with real change was found |
| Demo clip | Done. Animated replay in the README |

## Results in one place

| Experiment | Headline | Record |
|---|---|---|
| Dual receiver | D (5 of 14) to A (14 of 14) with faults on one receiver; D with faults on both | `docs/harness/DUAL-RECEIVER.md` |
| ArduCopter 4.6.3 | F (4 of 14); spoofing matches 4.7.3; worst jamming drift 104.6 m against 64.1 m | `docs/harness/SECOND-BUILD.md` |
| Corroborated return | +3.2 verified tiles of 96 over the eager rule; still 1.2 behind adaptive-alone | adaptive-observatory `RESULTS.md` sections 9 to 13 |
| Ground-control check | wrong tiles under constant bias: 93 to 0 of 96 | same |
| Point-cloud no-change test | 116 false candidates; held-out exceedance 4.28% against 5% | Terrain Watch `VALIDATION.md` section 6 |

## Code changes

- Harness: `--fault-receivers {first,all}`; two-receiver vehicles recorded as
  such; a scope note on any grade earned with faults on one of two receivers;
  the older parameter family uses `SIM_GPS_JAM` when present; a relative
  `--sitl` path works.
- Adaptive observation: configurations I, J and K; `--protocol` option;
  protocol `adaptive-observation/2` frozen in commit `4b92015` before its
  evaluation seeds were run. Version 1 results are unchanged (96 missions
  re-run, 0 differ).
- Terrain Watch: tools to fetch public USGS lidar and prepare the no-change
  test; the project was declared in commit `01465b3` before the comparison ran.

## Things a reader should not take from this

- The grade A is not a claim of spoofing resistance. A spoofer or jammer near
  the aircraft reaches both receivers, and that case grades D.
- The 4.6.3 and 4.7.3 jamming difference is inside flight-to-flight spread.
- The ground-control check works because the simulation hands it surveyed
  points. Whether an operator has them is not known.
- The point-cloud test had no real change in it. It gives a false-candidate
  count for one best-case pair, not a detection rate.

## Disclosures

- ArduCopter 4.6.3: S0 to S6 were flown before the jamming fix and S7 after
  it, same binary, scored together.
- Point-cloud test: the stable-area file gained a required coordinate-system
  member after the declaration commit. No analysis parameter changed.
- An earlier idea, an overlap check for constant bias, was wrong (a constant
  bias cancels between passes) and is recorded as such in `PROTOCOL.md`.

## Not done

- GitHub Pages for the Ground Station: needs a repository setting.
- The Interceptor paper was not supplied, so nothing is attributed to it.
- No outreach was sent.
