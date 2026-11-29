# GNSS fault harness

`gnss_fault_harness` (CLI `gfh`) flies a real ArduPilot autopilot in SITL,
injects a scheduled GNSS fault, records every layer between the receiver and
the fused estimate with ground truth, and scores any detector against it.

## What is real and what is not

| Real | Not real |
|---|---|
| ArduPilot's autopilot code, its EKF, its GPS driver, its MAVLink stream | The vehicle, the receiver hardware, the RF environment |

Every SITL result is a measurement **under ArduPilot's simulated-GPS fault
models**, and every record says so (`"simulated": true`). Real degradation,
such as gradual carrier-to-noise decay or partial constellation loss with a
retained fix, is richer than any of these models. The harness is the tool
for measuring a detector's behaviour against the faults it can inject, not a
claim about the field.

## Pipeline

```
campaign.toml ─► gfh run ─► one fresh SITL process per (arm, flight)
                              │
                              ├─ probe: read the parameter table, pick the parameter family
                              ├─ harness settings (FS_THR_ENABLE=0, FS_GCS_ENABLE=0, FS_EKF_THRESH)
                              ├─ pilot: fix → GUIDED → arm → takeoff → pattern
                              ├─ every 0.2 s: knobs(t) → parameters (only changes are sent)
                              └─ every GLOBAL_POSITION_INT: one tick, written immediately
                                                 │
                         runs/<arm>/flight_<id>.jsonl   (header, ticks, summary)
                                                 │
                              gfh score ─► detectors ─► metrics per flight ─► per arm
```

### Time

Ticks are stamped on the autopilot's simulated clock (`time_boot_ms`), never
wall time, so results are independent of host speed and speedup. Every
message is stamped on arrival, and each layer's age comes from that stamp.
`GPS_RAW_INT.time_usec` is not used: in ArduCopter 3.3 it is the time of the
last fix, so it freezes exactly when a fault removes the fix. The CSIA
research found this the hard way.

### Parameters

A parameter write is fire-and-confirm. The write is sent, and its
`PARAM_VALUE` readback is matched when it arrives, so a readback never
blocks recording. The summary records every injection parameter sent next
to its readback.

The parameter family is probed, not assumed:

| Family | Present in | GPS off | Glitch (degrees) | Byte loss | Satellites | Jamming |
|---|---|---|---|---|---|---|
| `ardupilot-sim-gps1` | Copter-4.7.3 (read from `libraries/SITL/SIM_GPS.cpp`) | `SIM_GPS1_ENABLE=0` | `SIM_GPS1_GLTCH_X` (lat), `_Y` (lon) | `SIM_GPS1_BYTELOS` | `SIM_GPS1_NUMSATS` | `SIM_GPS1_JAM` |
| `ardupilot-legacy-sim-gps` | ArduCopter 3.3 | `SIM_GPS_DISABLE=1` | `SIM_GPS_GLITCH_X`, `_Y` | `SIM_GPS_BYTELOSS` | `SIM_GPS_NUMSATS` | none |

Metres are converted to degrees with ArduPilot's own constant
(`LATLON_TO_M`), so a commanded offset and the offset the autopilot reports
agree. A fault kind the build cannot simulate is refused before the flight.

### Did the injection reach the receiver?

A null result is only meaningful if the fault arrived. Every summary
therefore records:

- the median horizontal distance between the raw receiver position and
  simulator truth (`SIMSTATE`), before and during the fault;
- the commanded amplitude;
- every injection parameter's readback.

A 55.7 m step that shows 55 m during the fault reached the receiver. One that
shows 0 m did not, and the cell is not evidence about the detector.

## The record

One JSON Lines file per flight. Fields are `null` (omitted) when the source
did not provide them, never 0.

| Line | Schema | Content |
|---|---|---|
| 1 | `gfh.flight/1` | campaign name, SHA-256 and timing; arm; fault; flight spec; autopilot identity (binary SHA-256, parameter family, harness-setting readbacks) |
| 2…n−1 | `gfh.tick/1` | `t_s`; vehicle (`armed`, `mode`); receiver (`fix_type`, `num_sv`, `rx_*`, `rx_age_s`); estimator (`est_*`, `ekf_pos_horiz_variance`, `ekf_flags`, ages); truth (`truth_*`); ground truth (`fault_active`, `cmd_offset_*`); receiver integrity (`spoof_state`, `jam_state`; captures only) |
| n | `gfh.summary/1` | error, if any; pilot timeline; injection verification |

`fault_active` is `false` for "no fault", and absent for "no ground truth"
(field data). The metrics keep those two cases apart.

## Metrics

See the [README](../../README.md#metrics) for the table. Details:

- **Monitored window.** Armed (or unknown, for field data) and
  `t ≥ timing.arm_time_s`. This is fixed in the campaign before flying.
- **Durations.** Each tick holds until the next. An interval over 2.5 times
  the record's median tick interval (never under 0.5 s) is an outage. It is
  excluded from every quantity and reported as `gap_s`. A 1 Hz receiver
  capture is therefore not mistaken for one long outage.
- **Ground truth is the schedule.** A ramp is present from its onset, while
  still far below any detectable size. Healthy time during an undetectable
  early ramp counts as false healthy, because that is the exposure.
- **Latency** runs from the first monitored tick with `F = 1` to the first
  FAULT verdict while `F = 1`.
- **Aggregation.** The flight is the unit; ticks are autocorrelated. Means
  carry a percentile bootstrap interval over flights, and detection rates a
  Wilson interval.

## Detectors

```python
class Detector(Protocol):
    name: str
    def reset(self) -> None: ...
    def update(self, tick: Tick) -> Assessment: ...   # Assessment(verdict, applicable, detail)
```

`applicable` is the detector's own statement that its test had evidence at
this tick. It must be honest even when the verdict is not: the gap between
the two is what `T_UH` and `T_SOFH` measure.

Plug in by import path: `gfh score DIR --detector package.module:Class@arg=value`.

### Adapting the CSIA trust layer

CSIA is proprietary and stays in its own repository. An adapter there would
map each tick to CSIA's inputs and its `TrustState` to an assessment.
Illustrative only; it is not part of this repository:

```python
class CsiaDetector:
    name = "csia"
    def reset(self):
        self.layer = OnlineTrustLayer(field_mode=True)
    def update(self, tick):
        state = self.layer.ingest_tick(tick)          # adapter-specific
        support = gps_support_available(state)        # is any GPS evidence ungated?
        healthy = state.top_cause() == "nominal" and state.level == "NORMAL"
        verdict = Verdict.HEALTHY if healthy else Verdict.FAULT
        return Assessment(verdict, applicable=support)
```

## Adding a fault kind

1. Add the kind to `faults.py`, with its `knobs()` and validation.
2. Map its knob to each parameter family in `params.py`, citing the
   ArduPilot source file. If a family cannot express it, make
   `supports()` refuse it.
3. Add a unit test for the schedule and the mapping, and a protocol-double
   case if it changes the receiver stream.
4. Add a row to the fault table in the README and in this guide.

## Provenance

The fault classes, the pilot sequencing, the injection-reached-receiver
check, the timing quirk and the four metrics come from the CSIA research
scripts (`research/wp_c6` to `research/wp_c8` in `csia-trust-layer`), where
they ran against ArduCopter 3.3 SITL. This package is a rewrite, not a copy:

- the copied flight loop each script carried becomes one driver;
- the monitor sits behind an interface, instead of being imported;
- detection is scored offline, instead of being wired into the flight;
- parameter names are probed on the running autopilot;
- every function is unit-tested.

As a result, the research's numbers are not this package's numbers. This
package has its own open item to fly a real binary
([verification](../VERIFICATION.md#not-yet-verified)).
