<!-- SPDX-License-Identifier: Apache-2.0 -->
# Flight-resilience baseline and how it connects to this demonstrator

## 1. What was run live

On 2026-12-13 the GNSS resilience kit's `standard-v1` suite (8 scenarios, 3
flights each) was flown in software in the loop against ArduCopter 4.7.3,
built from source in the session's container. This is live SITL: a real
autopilot binary flying a simulated vehicle. It is not hardware in the loop
and not flight.

| | Published record | Reproduced here |
|---|---|---|
| Grade | D, 5 of 14 | **D, 5 of 14** |
| Grading | `resilience-grade/2` | `resilience-grade/2`, unchanged |
| Valid, errors | valid | valid, 0 flight errors |
| Autopilot binary SHA-256 | `0b498e31...` | `8b4eb8d0...` (a fresh build; not byte-identical) |
| Per scenario | S0 PASS, S1 WARN, S2 WARN, S3 PASS, S4 FAIL, S5 FAIL, S6 FAIL, S7 WARN | the same |

Worst excursions reproduced: 62.5 m (sudden loss, LAND after about 8.1 s),
50.8 m (position jump, no reaction), 120.9 m (both drift scenarios, no
reaction), 64.1 m (jamming, LAND after about 4.7 s). Summary frozen in
[`results/resilience_live_sitl.json`](results/resilience_live_sitl.json).

The grade describes this ArduCopter version, with this suite's parameters, in
this simulator. It says nothing general about ArduCopter installations or
about any real aircraft.

### A defect found while reproducing

Every flight first failed with "no heartbeat". The simulator exited with
"Failed to load defaults" when `--out` was a relative path, because the
defaults path was resolved after the working directory changed. Fixed in
commit `8fe8893` by resolving the paths once; the harness tests pass (78
passed, 1 skipped). Grading code was not touched.

## 2. One bounded change, and its result

**Change:** `FS_EKF_THRESH` from the suite's 0.8 to 0.6, the stricter value in
ArduPilot's documented range, with everything else identical. Chosen because
the three failing scenarios show estimator innovation ratios far above either
value (13 to 32) with no failsafe action, so the obvious first question is
whether the threshold is the reason.

**Result: no change.** Grade D, 5 of 14; every scenario verdict identical; the
spoofing scenarios still show no mode change with peak ratios of 13.4 and
32.0.

| Measure | 0.8 | 0.6 |
|---|---|---|
| Score | 5 of 14 | 5 of 14 |
| Unnecessary interventions in no-fault and starvation flights (S0, S3) | 0 of 6 | 0 of 6 |
| Flights with a failsafe action in S4, S5, S6 | 0 of 9 | 0 of 9 |
| Reaction time, sudden loss | 8.1 to 8.3 s | 8.3 s |
| Reaction time, jamming | 4.7 s | 4.5 to 4.7 s |

**Reading.** The threshold is not what prevents a reaction. In the ArduCopter
source the EKF failsafe requires more than one variance to be over the
threshold (position together with velocity or compass). A consistent false
position raises the position innovation while velocity and compass stay
coherent, so the condition is not met at any threshold value. This is a
reading of the code that fits the result; it was not confirmed by
instrumenting the autopilot.

**Residual failures, unchanged:** position jump and both drift scenarios. A
parameter change does not address them. What would need testing next is a
second, independent position reference (for example a second receiver with
`EK3_AFFINITY`, or a non-GNSS source), which changes the simulated vehicle
and therefore needs its own suite definition.

**Follow-up, done on the same day:** that test was flown. A second receiver
with lane affinity takes the grade to A when the fault reaches one receiver,
and leaves it at D when the fault reaches both. See
[`docs/harness/DUAL-RECEIVER.md`](../../../../docs/harness/DUAL-RECEIVER.md).

**Not done:** an evaluation on unseen seeds. The suite's scenarios are fixed,
without a seed parameter, so there is no held-out set to run without editing
the suite, and the suite was deliberately not edited. With a null result there
is no improvement whose generality needs checking.

Reproduce (needs an ArduPilot SITL build):

```sh
srk run --binary <arducopter> --defaults <copter.parm> --out runs/baseline
printf 'FS_EKF_THRESH 0.6\n' >> copter_ekf06.parm     # a copy of copter.parm plus one line
srk run --binary <arducopter> --defaults copter_ekf06.parm --out runs/ekf06
```

## 3. How navigation evidence reaches the demonstrator

The demonstrator consumes a `NavigationQuality` record: accuracy estimates,
estimator consistency, fix state, source, timestamps, validity flags. Two
sources exist.

- **Synthetic** (families F1 to F9): a model in the evaluation harness.
- **Replay** (families R1, R4, R5, R6): the resilience kit's published flight
  records (`results/standard-v1/arducopter-4.7.3-sitl/records.tar.gz`) for
  sudden loss, position jump, slow drift and fast drift. The reported channel
  (receiver accuracy, estimator variance, fix type, satellites) goes to the
  interface. The difference between the estimator's position and the
  simulator's reference position stays on the evaluation side as true error.

The adapter reads files. It does not import the kit, the kit does not know it
exists, and neither side's logic can see the other's truth.

### Limits of the replay

1. The recorded vehicle is a multicopter holding position for 130 s. About
   70 s around the fault is laid onto a survey mission's clock. That replays
   how the estimator reported; it is not a flight of the survey.
2. These records are the ones the public scorecard was built from. For the
   observation experiment they are inputs, not tuning data, but they are not
   new flights.
3. Three records per scenario. The evaluation seeds vary where the fault lands
   in the mission, not the flight behaviour.
4. When the recorded autopilot landed, the mission ends for every
   configuration. That is the recorded behaviour, applied uniformly.

## 4. What "integrated" does not mean here

The demonstrator sends no command to an autopilot. `request_contingency` is a
request to a simulated flight controller, and the simulated response is "end
the mission". No resilience mechanism of the kit, and no change to
ArduCopter, is part of the integrated configuration.
