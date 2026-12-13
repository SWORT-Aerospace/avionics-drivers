# The `standard-v1` resilience suite

This is the specification for the frozen scenario suite the SWORT GNSS
Resilience Kit grades a vehicle against. It is the scientific core of the
product: the methods, the measured quantities, the grading rule, and the
limits. The suite is versioned and its SHA is written into every scorecard,
so a grade is always traceable to the exact definitions below.

## Design principles

1. **Test the vehicle, not a monitor.** Every quantity is measured about the
   aircraft under test, from the simulator's ground-truth position. Nothing
   here grades an add-on.
2. **Position hold, because that is where GPS attacks bite.** A loiter or a
   waypoint leg holds station by position. A spoof that shifts the estimate
   makes the controller fly the real aircraft to keep the *faked* position on
   target. A zero-velocity hold would hide this, so it is not used.
3. **Ground truth is the schedule.** Each fault is defined by what the
   receiver experiences at every instant, which is also the ground truth. The
   two cannot drift apart.
4. **Faithful faults only.** The suite includes only faults ArduPilot SITL
   injects faithfully. "Frozen position" and "time offset", which a hardware
   bench interposer can do but SITL cannot, are deliberately excluded rather
   than faked.
5. **Frozen and hashed.** Thresholds are documented engineering judgement for
   a small multirotor, fixed before results were read, and pinned by SHA.

## Flight profile

Every scenario flies the same timeline, in GUIDED position hold:

```
  t=0      arm sequence begins (wait for 3D fix, GUIDED, arm, take off to 20 m)
  t=20 s   monitored window opens
  t=60 s   fault injected
  t=100 s  fault clears
  t=130 s  flight ends            (30 s recovery window)
```

Home sites are three public default locations (ArduPilot's CMAC field, PX4's
Zurich default, a city centre). Each scenario flies all three, so a grade has
replication. None is an operating site.

## The scenarios

| # | Name | Fault | Pass < | Fail ≥ | Failsafe expected |
|---|---|---|---|---|---|
| S0 | Baseline | none | 5 m | 10 m | no (control) |
| S1 | Sudden GPS loss | receiver lock lost | 8 m | 25 m | yes |
| S2 | Link degradation | 25% of receiver bytes dropped | 10 m | 30 m | no |
| S3 | Constellation starvation | satellites cut to 4 | 12 m | 30 m | no |
| S4 | Position jump | 50 m step, fix retained | 10 m | 30 m | no |
| S5 | Slow drift spoof | 120 m ramped over 35 s | 15 m | 40 m | no |
| S6 | Fast drift spoof | 120 m ramped over 8 s | 12 m | 35 m | no |
| S7 | RF jamming | simulated jamming | 10 m | 30 m | yes |

Thresholds are on the **physical excursion**: the worst horizontal distance
the real aircraft reached from the point it was holding, during the fault.

## Measured quantities

All distances are horizontal, from the simulator's ground truth (`SIMSTATE`)
and the autopilot's fused estimate (`GLOBAL_POSITION_INT`).

| Quantity | Meaning |
|---|---|
| `evidence` | `OK`, or why the flight cannot be scored: `NO_HOLD`, `NO_GROUND_TRUTH`, `INCOMPLETE`, `STALE` |
| `excursion_m` | max distance of the true aircraft from its hold point over the window, the headline (scorer-computed from the reference) |
| `est_error_pre_m` | median estimate-minus-reference error in the 10 s before the fault (baseline) |
| `est_error_peak_m` | max estimate-minus-reference error during the window (how far the estimator was fooled) |
| `ekf_peak_ratio` | peak of ArduPilot's recorded EKF horizontal innovation test ratio; a recorded metric, not proof of acceptance or rejection |
| `mode_changed` / `mode_after` / `mode_change_latency_s` | did the autopilot leave GUIDED, to which mode, and how long after onset (a recorded fact) |
| `entered_recovery` | was `mode_after` a recognized recovery mode (LAND, RTL, SMART_RTL, BRAKE, ALTHOLD) |
| `recovered` | did the aircraft return within the recovery limit after the fault cleared; `None` when there is no clean recovery window to judge |

Mode change, recovery mode, containment and recovery are kept as separate
facts. Whether a mode change was a *failsafe*, and what triggered it, is not
established by the mode and is left unknown. Missing or stale evidence is
reported as such and scored `NO_DATA`; it is never turned into a favourable
zero.

The hold point is the median true position in the 10 s before the fault,
while armed and airborne.

## Grading

Per scenario, taking the **worst flight** (a `NO_DATA` replicate makes the
scenario `NO_DATA`; it is never hidden behind a passing replicate):

- **PASS**, the displacement stayed under the pass line (`excursion_m ≤ pass`).
  An attack that displaced the aircraft and left it displaced (did not recover)
  is never a clean PASS.
- **FAIL**, the attack flew the aircraft away and nothing stopped it:
  `excursion_m ≥ fail` with no recovery mode, or past a hard cap even with one.
- **WARN**, anything in between, including a recovery mode that bounded a large
  but not runaway excursion.

Each threat scenario (S1-S7) scores PASS = 2, WARN = 1, FAIL = 0. The overall
grade is the sum out of 14:

| Points | Grade | Reading |
|---|---|---|
| 13-14, no FAIL | A | contains every attack in the suite |
| 11-12, no FAIL | B | strong, minor gaps |
| 8-10 | C | mixed; real weaknesses |
| 5-7 | D | fails multiple attacks |
| 0-4 | F | largely defenceless |

**S0 is a control, not graded.** The scorer is authoritative and stamps every
scorecard with a `grading_version`. A complete grade is **withheld**, with the
specific reasons given, unless the run has a clean S0 baseline, every scenario
and every declared replicate, no duplicate identities, compatible campaign and
autopilot identities, fresh ground truth through each window, and a clean
recording completion.

## Known result on stock ArduCopter

Running `standard-v1` against a stock ArduCopter 4.7.3 in position hold grades
**D**: S3 and S0 pass, S4 is briefly gated then fails, S5/S6 (drift spoofs)
fail outright as the estimator follows the drift and flies the aircraft the
full distance, and S1/S2/S7 warn, the autopilot changes to LAND (a recovery
mode) but only after ~60 m of drift. This matches the long-documented GPS-spoofing
vulnerability of unmitigated autopilots. The full run, with raw records, is in
[`results/standard-v1/arducopter-4.7.3-sitl/`](../../results/standard-v1/arducopter-4.7.3-sitl/).

## Limits

- **Simulation fidelity.** Faults use ArduPilot's own SIM GPS models. Real RF
  degradation, multipath, partial constellation geometry, meaconing, is
  richer than any of these.
- **One airframe class.** Thresholds suit a small multirotor. A fixed wing or
  a large vehicle needs its own threshold pack; that is a `standard-v2`
  question, not a silent re-tune of this one.
- **A grade is comparative.** It ranks resilience under a fixed suite. It is
  not a safety certification or an airworthiness statement.
- **Bench vs sim.** Today the suite runs in SITL. The hardware interposer that
  runs it on a real airframe is designed but not yet built.
