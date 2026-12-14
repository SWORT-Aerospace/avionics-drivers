<!-- SPDX-License-Identifier: Apache-2.0 -->
# Experiment: does a second GNSS receiver change the grade?

> Software in the loop only. ArduCopter 4.7.3 built from source, flown in a
> cloud container on 2026-12-13. Not hardware in the loop, not flight, and not
> a statement about any real aircraft or any real jammer or spoofer.

## The short answer

<p align="center">
  <img src="../figures/dual_receiver.png" alt="Worst displacement per scenario for one receiver, two receivers with the fault on one, and two receivers with the fault on both" width="92%">
</p>

| Vehicle configuration | Fault reaches | Grade | Points |
|---|---|---|---|
| Stock, one receiver | receiver 1 | D | 5 of 14 |
| Second receiver | receiver 1 only | C | 8 of 14 |
| Second receiver, EKF lane affinity | receiver 1 only | **A** | **14 of 14** |
| Second receiver | **both receivers** | D | 5 of 14 |
| Second receiver, EKF lane affinity | **both receivers** | D | 5 of 14 |

**A second receiver with lane affinity removes every failure in the suite when
the fault reaches only one receiver, and removes none of them when the fault
reaches both.** The A is real for what it tests and must not be quoted without
the last two rows.

Grading is `resilience-grade/2`, unchanged. The suite definition is unchanged
(same hash in every scorecard). All five runs are valid with zero flight
errors. Frozen summary:
[`results/experiments/dual-receiver-2026-12-13.json`](../../results/experiments/dual-receiver-2026-12-13.json).

## Why this was the next thing to try

The stock grade fails three scenarios (position jump, slow drift, fast drift)
with no reaction from the autopilot, and an earlier experiment showed that
tightening `FS_EKF_THRESH` from 0.8 to 0.6 changes nothing. The reading was
that the estimator has no second opinion: with one receiver, a consistent
false position is simply believed. So the question became whether an
independent position source helps.

## What was changed

Only parameters, appended to ArduPilot's own `copter.parm`:

| Variant | Added parameters |
|---|---|
| Second receiver | `SIM_GPS2_ENABLE 1`, `GPS2_TYPE 1` |
| Second receiver with lane affinity | the same, plus `EK3_AFFINITY 1` |

`EK3_AFFINITY 1` ties each EKF3 lane to its own receiver, so one lane keeps
navigating on receiver 2 while the other follows receiver 1. Without it both
lanes use whichever receiver the driver currently prefers.

## Per scenario

Worst true displacement from the hold point, metres, over three flights.

| Scenario | Stock | Second receiver | With affinity | Both attacked (either variant) |
|---|---|---|---|---|
| S0 no fault | 0.04 PASS | 0.03 PASS | 0.03 PASS | 0.03 PASS |
| S1 sudden loss | 62.5 WARN, lands | 0.04 PASS | 0.04 PASS | 62.5 WARN, lands |
| S2 link degradation | 62.5 WARN, lands | 0.33 PASS | 0.33 PASS | 62.4 WARN, lands |
| S3 constellation starvation | 0.07 PASS | 0.04 PASS | 0.07 PASS | 0.07 PASS |
| S4 position jump, 50 m | 50.8 FAIL | 50.8 FAIL | **0.04 PASS** | 50.8 FAIL |
| S5 slow drift, 120 m | 120.9 FAIL | 120.8 FAIL | **0.29 PASS** | 120.8 FAIL |
| S6 fast drift, 120 m | 120.9 FAIL | 120.9 FAIL | **0.04 PASS** | 120.9 FAIL |
| S7 jamming | 64.1 WARN, lands | 5.0 PASS | 0.04 PASS | 54.9 to 59.5 WARN, lands |

Unnecessary interventions in the no-fault and starvation flights: 0 of 6 in
every run.

## What each row means

1. **A second receiver alone fixes loss, not deception.** When receiver 1
   stops or degrades, the driver switches to receiver 2 and the aircraft does
   not move. When receiver 1 keeps a good-looking fix and reports a wrong
   position, the driver has no reason to switch and the aircraft is walked off
   exactly as before.
2. **Lane affinity fixes deception of one receiver.** With each lane on its
   own receiver, the estimate the vehicle flew on stayed within 0.3 m in all
   nine spoofing flights. This is consistent with EKF lane switching doing
   what it is designed to do. Which lane was active was not recorded, so that
   mechanism is inferred from the outcome, not observed.
3. **Neither helps when both receivers see the same fault.** Two receivers on
   one airframe, on the same band, near each other, will usually both be hit
   by a jammer or a spoofer. In that case the grade is the stock D, flight for
   flight.

## What this does and does not support

It supports:

- redundancy with lane affinity as a real mitigation for **faults of one
  receiver**: a failed unit, a bad cable or antenna, a corrupted link,
  interference confined to one antenna;
- the statement that redundancy of the **same kind** of sensor is not a
  mitigation for a common-mode attack.

It does not support:

- "ArduCopter with two receivers is A-grade against spoofing". The jamming and
  spoofing rows only pass because the simulated attacker ignored the second
  receiver;
- anything about real receivers, antenna separation, or multi-band behaviour;
- anything about a non-GNSS position source. That is the configuration that
  could plausibly survive the both-receivers control, and it was not tested.

## The harness change that made the control possible

The standard suite applies faults to receiver 1 only, and before this
experiment there was no way to say otherwise, so a two-receiver vehicle would
have been graded A with no warning. Now:

- `srk test --fault-receivers all` applies every fault to receiver 2 as well.
  It is refused unless the autopilot exposes an enabled second receiver.
- When a second receiver is enabled, every flight record states so and states
  which receivers the faults reached (`second_receiver`, `fault_receivers` in
  the header). Records of single-receiver vehicles are unchanged.
- The no-affinity run (row 2) was flown before this change and does not carry
  those header fields; the summary file marks that. The grade A run (row 3)
  was flown again on 2026-12-14 with the fields recorded: grade A, 14 of 14,
  the same verdict in every scenario as the first flight.

**The scorecard now says so.** A scorecard for a two-receiver vehicle flown
under the standard suite carries a scope note beside the grade: "faults
reached receiver 1 of 2: this grade covers a faulty receiver, not interference
that reaches both receivers". The note is printed by `srk`, shown in the HTML
report and stored in the scorecard as `scope_notes`. It never changes the
letter, so the grading version is unchanged. Three tests cover it. The stored
grade A record carries the note.

Still open: whether such a grade should be withheld until the both-receivers
control has been flown. That would be a grading-version change and deserves
its own review.

## Reproduce

Needs an ArduCopter 4.7.3 SITL build (see the top-level README).

```sh
P=ardupilot/Tools/autotest/default_params/copter.parm
{ cat $P; printf 'SIM_GPS2_ENABLE 1\nGPS2_TYPE 1\n'; } > gps2.parm
{ cat $P; printf 'SIM_GPS2_ENABLE 1\nGPS2_TYPE 1\nEK3_AFFINITY 1\n'; } > gps2_affinity.parm
B=ardupilot/build/sitl/bin/arducopter
srk test --sitl $B --defaults gps2.parm          --out runs/gps2
srk test --sitl $B --defaults gps2_affinity.parm --out runs/gps2_affinity
srk test --sitl $B --defaults gps2.parm          --fault-receivers all --out runs/gps2_all
srk test --sitl $B --defaults gps2_affinity.parm --fault-receivers all --out runs/gps2_affinity_all
```

Each campaign takes about five minutes.

## Next

A position source that does not share the attack: for example a simulated
optical-flow or visual-odometry input as a second EKF source, flown under
`--fault-receivers all`. That needs a new vehicle definition and should be
written down with its expected result before it is flown.
