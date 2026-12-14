# Verification record

Version 0.2.0. This records what has been verified, how, and what has not.
"Verified" always means on a host or in a cross build. In this version,
nothing has touched a physical sensor, and the harness has not flown a real
ArduPilot binary.

## Verified: drivers

| Claim | Method | Where |
|---|---|---|
| ICM-42688-P init writes exactly the intended registers, in order | Fake register device records every write; sequence compared byte for byte | `test_icm42688.c: test_init_write_sequence` |
| Bank 0 is selected before the soft reset | First bus operation asserted | `test_init_timing_constraints` |
| Required waits follow soft reset (≥1 ms) and power-on (≥200 µs) | Op log: a delay of at least the minimum directly follows each write | `test_init_timing_constraints` |
| INTF_CONFIG0 is read-modify-written, preserving the interface-disable bits | Non-default initial value; written value checked | `test_init_write_sequence` |
| A wrong device is never configured | Wrong WHO_AM_I: only bank select and reset reach the bus | `test_wrong_device_is_not_configured` |
| Every bus failure during init is reported, and the handle is left unusable | Failure injected at each operation index in turn | `test_bus_failure_at_every_step` (both drivers) |
| Scale factors for all 4 accel and 8 gyro ranges | Compared with full-scale / 32768 | `test_scale_factors` |
| Register and FIFO conversions, including both no-data markers | Hand-built register contents and packets | `test_register_read_conversion`, `test_no_data_marker`, `test_fifo_parse_packets` |
| FIFO parser handles all four packet types, a desync, partial packets and record limits | Hand-built streams | `test_fifo_parse_*` |
| FIFO parser is memory-safe on arbitrary input | libFuzzer + ASan + UBSan; 82.9 M inputs locally, 60 s per CI run | `tests/fuzz/fuzz_icm42688_fifo.c` |
| BMP390 calibration parsing and compensation | 64 vectors from an independent Python implementation; worst relative difference 0 | `tests/reference/bmp390_reference.py`, `test_matches_reference` |
| BMP390 calibration scale exponents (including the negative ones and the 2¹⁴ offsets) | Exact equality with hand-derived values | `test_parse_calib_scaling` |
| BMP390 SPI dummy byte is absorbed | Fake device prepends a dummy byte; calibration and sample must match | `test_spi_dummy_byte` |
| Floating-bus calibration (all 0x00, all 0xFF) is rejected | Direct | `test_parse_calib_rejects_bus_garbage` |
| Device-reported conf_err and fatal_err stop init | Fake device sets ERR_REG on the power-mode write | `test_device_reported_errors` |
| UBX checksum and encoder | Two frames whose bytes u-blox publishes (ACK-ACK for CFG-PRT; poll NAV-PVT) | `test_known_frames_encode` |
| UBX NAV-PVT, NAV-STATUS, MON-RF, ACK field offsets | Every field set to a distinct value and read back | `test_nav_pvt_every_field`, `test_nav_status_spoof_state`, `test_mon_rf` |
| UBX parser recovers from noise, false syncs, oversize lengths, and frames inside corrupted frames | Hand-built streams | `test_resync_*`, `test_frame_inside_corrupted_frame` |
| All embedded frames are recovered in order, whatever the write chunking | Seeded property test, 50 trials | `test_property_frames_in_noise` |
| Every input byte is accounted for: in a frame, discarded, or pending | Property test, and asserted on every fuzz input | `test_property_byte_accounting`, `fuzz_ubx_parser.c` |
| UBX parser and decoders are memory-safe on arbitrary input | libFuzzer + ASan + UBSan; 14.6 M inputs locally, 120 s per CI run | `tests/fuzz/fuzz_ubx_parser.c` |
| `ubxdump` output | Golden capture whose expected output is computed independently in Python | `tests/data/make_sample.py`, CTest `ubxdump_golden` |
| ISA pressure altitude | ISO 2533 table values at 0, 1, 5 and 11 km; round trip from −600 m to 11 km | `test_isa.c` |
| No heap, stdio, assert or exit on target | `nm` allowlist on the Cortex-M7 and M4 archives | `tools/check_symbols.sh` |
| No undefined behaviour or leaks on the tested paths | ASan, UBSan, valgrind memcheck | CI jobs `sanitizers`, `valgrind` |

## Verified: GNSS fault harness

All in `harness/tests/`, run on Python 3.11 and 3.13 in CI.

| Claim | Method | Where |
|---|---|---|
| Ground truth equals the schedule, including a ramp at 0 m at onset and restoration after `end_s` | Direct | `test_faults_params.py` |
| Invalid faults and campaigns are refused | Parametrised invalid inputs | `test_invalid_faults_are_refused`, `test_invalid_campaigns_are_refused` |
| Knobs map to the right parameter, in the right units, for both families; jamming is refused where absent | North and east offsets chosen to give distinct degree values, so a swapped latitude and longitude fails | `test_current_family_param_values`, `test_legacy_family_*` |
| The metres-per-degree constant is ArduPilot's | Equality with `LATLON_TO_M` | `test_metres_per_degree_is_ardupilots_constant` |
| The four quantities, false alarm and latency | A 10-tick sequence where every quantity has a distinct value, counted by hand | `test_four_quantities_by_hand` |
| Outages are excluded, not counted as healthy, at any record rate | Gapped sequences at 10 Hz and 1 Hz | `test_monitored_window_and_gaps`, `test_gap_threshold_adapts_to_the_record_rate` |
| Denial self-occludes the EKF check; a retained-fix glitch never does | Synthetic denial and glitch flights | `test_denial_self_occludes_the_ekf_check_but_a_glitch_never_does` |
| Each baseline's coverage and blind spot | Synthetic flights | `test_raw_fused_*`, `test_fix_status_*`, `test_receiver_integrity_*` |
| Records round-trip and keep `None` distinct from 0; bad records are refused | Direct | `test_record_round_trip_*`, `test_reader_rejects_bad_records` |
| The live loop works end to end: connect, parameter table, writes with readback, GUIDED, arm, takeoff, pattern, injection, record, score | Against a MAVLink protocol double over TCP, in both parameter families | `test_autopilot_protocol.py` |
| An injected step reaches the receiver stream at the commanded size | Double reports raw minus truth 55.7 m for a 55.7 m command | `test_step_fault_end_to_end` |
| An unsupported fault is refused before anything is written | Jamming on the legacy family | `test_unsupported_fault_is_refused_before_flying` |
| The ctypes binding decodes exactly what the C tool decodes | Field-by-field against the golden capture's independently computed decode | `test_capture.py` |
| The tests have teeth | Mutation check: swapping the latitude/longitude parameters and widening one ctypes field each fail the suite | recorded in the 0.2.0 changelog |

The protocol double (`harness/tests/fake_autopilot.py`) is a test fixture,
not a simulator. Its estimator is deliberately crude. Nothing it produces is
evidence about ArduPilot or about any detector.

## Verified: resilience suite

| Claim | Method | Where |
|---|---|---|
| The `standard-v1` suite is frozen, complete (S0-S7), and deterministically hashed | Direct | `test_resilience.py::test_suite_is_frozen_and_complete` |
| Scenarios fly in position hold, with coherent pass/fail thresholds | Direct | `test_scenarios_fly_in_position_hold`, `test_every_scenario_has_coherent_thresholds` |
| Vehicle-response scoring: contained attack passes, large excursion fails, a recognized recovery mode caps at WARN (a mode change alone does not), non-recovery blocks a clean pass, no hold reference is NO_DATA | Hand-built hold flights with known excursions | `test_resilience.py` response tests |
| Grading: all-contained → A; the stock-autopilot pattern → D; dirty baseline → grade withheld | Hand-built scorecards | `test_grade_*`, `test_invalid_when_baseline_dirty` |
| Evidence states: truncated, errored, or ground-truth-free records are NO_DATA, never a favourable zero; a NO_DATA replicate is not hidden behind a pass | Hand-built records | `test_grading_integrity.py` |
| Grade withholding: missing baseline, scenario or replicate, duplicate ids, mixed campaign / autopilot / configuration identities each withhold the grade with a reason | Hand-built runs | `test_grading_integrity.py` |
| Ground-station assessment and grade display: missing evidence reads unavailable, the badge shows only the exported scorecard, imports are strict and ungraded, and the viewer agrees with the backend on the bundled fixture | Node, no browser | `groundstation/srk-assess.test.cjs` |
| `srk list` / `score` / `report` | Synthetic runs | `test_cli_*` |
| **The suite flown against a real ArduCopter 4.7.3 SITL** gives grade D, with the documented spoof-failure pattern | Three sites, built-from-source binary | [`results/standard-v1/arducopter-4.7.3-sitl/`](../results/standard-v1/arducopter-4.7.3-sitl/) |
| A two-receiver vehicle is recorded as such, the standard suite leaves receiver 2 untouched, and `--fault-receivers all` mirrors every fault parameter or is refused | Direct | `test_faults_params.py` (three tests) |
| **A second receiver with EKF lane affinity** takes ArduCopter 4.7.3 SITL from D to A when faults reach one receiver, and leaves it at D when they reach both | Five live SITL campaigns, parameters only | [`docs/harness/DUAL-RECEIVER.md`](harness/DUAL-RECEIVER.md), [`results/experiments/`](../results/experiments/) |
| A grade earned with faults on one of two receivers carries a scope note; one receiver, or faults on both, carries none | Direct | `test_scope_notes.py` (three tests) |
| `srk compare` states a change in grade only for the same suite and grading version with both grades issued, and lists a changed binary, changed receiver coverage and any scope note | Direct, plus two real recorded campaigns | `test_compare.py` (five tests), [`docs/commercial/SAMPLE-ASSESSMENT.md`](commercial/SAMPLE-ASSESSMENT.md) |
| **A second release, ArduCopter 4.6.3 SITL**, grades F (4 of 14): same spoofing failures as 4.7.3, worse worst-case jamming drift. The older parameter family now supports jamming when the autopilot has the switch | One live SITL campaign plus S7 flown after a harness fix; two tests | [`docs/harness/SECOND-BUILD.md`](harness/SECOND-BUILD.md), `test_faults_params.py` |

The committed sample run is real: a from-source ArduCopter 4.7.3 SITL binary,
flown through the full suite. The `sitl` CI workflow rebuilds that binary and
re-flies the suite on a clean runner, uploading the scorecard.

The separate observation program under `programs/aerial-observatory/` keeps its
own requirements-to-verification matrix in
[`programs/aerial-observatory/docs/REQUIREMENTS.md`](../programs/aerial-observatory/docs/REQUIREMENTS.md).
Nothing in it is evidence about the resilience kit, and the reverse.
Its Terrain Watch workflow has its own pre-registered acceptance matrix and
results, including two recorded misses, in
[`programs/aerial-observatory/docs/terrain-watch/VALIDATION.md`](../programs/aerial-observatory/docs/terrain-watch/VALIDATION.md).

## Not yet verified

These are open, in roughly the order they should close.

**Resilience kit / harness**

A. **ArduCopter 3.3 and PX4 under this package.** Verified against ArduCopter
   4.7.3 and 4.6.3 only. A PX4 driver (different SIM GPS mechanism) is roadmap.
B. **The hardware bench interposer is not built.** The suite runs in SITL
   today; the on-airframe path is designed only. The validation plan is in
   [`harness/HARDWARE-BENCH-VALIDATION.md`](harness/HARDWARE-BENCH-VALIDATION.md)
   and has not been executed.
C. **Thresholds suit one airframe class** (small multirotor). A fixed-wing or
   large-vehicle pack is a `standard-v2` question.
D. **Behaviour of `SIM_GPS1_JAM`** is now observed in the S7 run but not
   independently characterised against real jamming.

**Drivers**

1. **No driver has run against a physical device.** Everything above
   establishes that the code does what the author intended. Only hardware
   establishes that the author's reading of the datasheet is right.
2. **Datasheet cross-check by a second engineer.** One author transcribed

**Drivers**

1. **No driver has run against a physical device.** Everything above
   establishes that the code does what the author intended. Only hardware
   establishes that the author's reading of the datasheet is right.
2. **Datasheet cross-check by a second engineer.** One author transcribed
   the register addresses, bit fields, scale factors and message layouts in
   [`docs/devices/`](devices/). A second engineer should check each table
   against the current revision of the source document and record the
   revision checked.
3. **BMP390 against real calibration and a reference barometer.** The
   reference vectors share the author's reading of the formula. A capture of
   a real part's NVM block and raw data, compared against a calibrated
   reference, closes this. The in-range synthetic calibration in
   `bmp390_reference.py` is not a real part's, and nothing about sensor
   behaviour may be inferred from it.
4. **UBX against a capture from a physical receiver**, decoded side by side
   with u-center. NAV-STATUS spoofDetState and MON-RF depend on receiver
   generation and firmware, and older receivers may not emit them.
5. **Linux port on a real bus.** It compiles. It has not opened a real
   spidev or i2c-dev node.
6. **Timing on target.** The init waits are the datasheet minimums. Execution
   time, stack depth and WCET have not been measured on any MCU.
7. **ICM-42688-P FIFO timestamp units.** Passed through raw; TMST_CONFIG is
   left at its reset value and not interpreted.

## Hardware bring-up

Do this for each new board before any driver output is trusted. Record the
results in the board's test record, not here.

**ICM-42688-P**
1. `icm42688_init` returns `SWORT_OK`: identity and bus are good.
2. At rest, level: |a| within 2% of 9.80665 m/s² (averaged over 1 s at 1 kHz).
   Then six-position tumble: each axis reads ±1 g in turn, with the sign
   matching the board's silkscreen axes.
3. At rest: each gyro axis mean within the datasheet's zero-rate offset
   specification.
4. Rotate by hand about each axis: the sign of the rate matches the
   right-hand rule on the silkscreen axes.
5. FIFO at 1 kHz for 60 s: no desync (`SWORT_E_INVALID`), record count within
   0.1% of 60,000, timestamps monotonic modulo wrap.

**BMP390**
1. `bmp390_init` returns `SWORT_OK`. Save the 21-byte NVM block: it becomes
   the test vector that closes open item 3.
2. Next to a calibrated reference barometer: agreement within the datasheet's
   absolute accuracy specification.
3. Board in a sealed bag, squeezed: pressure rises, then recovers.
4. Over SPI and over I2C (if the board supports both): identical results.

**GNSS (UBX)**
1. Enable NAV-PVT, NAV-STATUS and MON-RF on the receiver. Capture 10 minutes
   with a clear sky to a file.
2. `ubxdump` the capture and compare a sample of lines against u-center's
   decode of the same file. `checksum_errors` should be 0 on a short cable.
3. Keep the capture: it becomes the golden file that closes open item 4.
