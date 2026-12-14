# Changelog

## Commercial readiness (2026-12-14)

- **`srk compare`:** a before and after report for two recorded campaigns
  (HTML and JSON). It refuses to state a change when the suites or grading
  versions differ or a grade was withheld, and lists what limits the reading.
- **Sample deliverable:** `docs/commercial/SAMPLE-ASSESSMENT.md`, built from
  SWORT's own dual-receiver runs. Not customer work.
- **Commercial page rewritten:** each offer now states what is sent, what is
  returned and whether it can be delivered today. "Certified" wording removed:
  no certification is offered.
- **Issue forms, `SECURITY.md`, `SUPPORT.md`.**
- **Grade A record re-flown** with receiver fields recorded: A, 14 of 14 again,
  now carrying its scope note.

## Follow-up experiments (2026-12-13)

Simulation, replay and public data only. No flight, no hardware.

- **Resilience kit, dual receiver:** a second simulated receiver with
  `EK3_AFFINITY 1` takes stock ArduCopter 4.7.3 from grade D (5 of 14) to A
  (14 of 14) when faults reach one receiver. With the new
  `--fault-receivers all` control, where every fault reaches both receivers,
  the grade stays at D. See `docs/harness/DUAL-RECEIVER.md`.
- **Resilience kit, second build:** ArduCopter 4.6.3 grades F (4 of 14). Same
  spoofing failures; worse worst-case jamming drift, within flight-to-flight
  spread. See `docs/harness/SECOND-BUILD.md`.
- **Scope note on grades:** a grade earned with faults on one of two
  receivers now says so in `srk`, the HTML report and the scorecard
  (`scope_notes`). The letter and the grading version are unchanged.
- **Harness fixes:** a relative `--sitl` path now works; the older parameter
  family uses the jamming switch when the autopilot has one.
- **Adaptive observation, protocol version 2** (frozen before its evaluation
  seeds): a corroborated return rule recovers most of the coverage the eager
  rule lost (+3.2 of 96 tiles), and a ground-control check cuts wrongly
  accepted tiles under a constant height bias from 93 to 0 of 96. The
  integrated design still does not beat adaptive observation alone on
  verified coverage. See `RESULTS.md` sections 9 to 13.
- **Terrain Watch on real point clouds:** first run of the `m3c2` backend on
  real lidar (USGS 3DEP, public domain), as a no-change test. It raised 116
  false candidates; 4.28% of held-out stable cells exceeded a limit built for
  5%. No detection rate can be taken from a no-change test.
- **Ground Station:** animated replay clip in the README.

## Observation program: adaptive-observation demonstrator (2026-12-13)

Simulation and replay only. No flight, no hardware.

- **Adaptive-observation demonstrator** (`programs/aerial-observatory/adaptiveobs/`,
  command `adaptobs`): six typed interface records, a science-module emulator,
  a bounded planner, an independent constraint checker, and an evaluation
  harness that alone holds truth. Protocol `adaptive-observation/1` was frozen
  before evaluation.
- **Result:** on held-out seeds the integrated navigation-aware configuration
  verified fewer tiles than adaptive observation alone (-4.1 of 96) and
  accepted fewer wrong ones (-2.2). No configuration detected confidently
  wrong data. Recorded as a negative result.
- **Terrain Watch evidence roles:** runs now report calibration, validation
  and held-out evidence separately. A held-out check on the real example
  failed (17.7% to 19.5% of held-out stable cells over a limit set for 5%).
  Earlier "independent checkpoint" figures are relabelled as validation.
- **Resilience kit:** baseline reproduced live in SITL (grade D, 5 of 14);
  `FS_EKF_THRESH` 0.6 made no difference. Fixed: a relative `--out` path
  stopped SITL from starting.

## Observation program: Terrain Watch 0.1.0 (2026-12-01)

Separate from the resilience kit, whose behaviour and version are unchanged.

- **Terrain Watch** (`programs/aerial-observatory/terrainwatch/`, command
  `terrain`): compares repeat terrain surveys a customer already holds. Two
  named backends (`m3c2` through py4dgeo for point clouds, `dod` for elevation
  grids), explicit stable areas with independent checkpoints, a detection limit
  from the data, candidates near assets, history across dates, a review page,
  and JSON, CSV and GeoJSON exports.
- **Real public example** (Svalbard elevation models, 1990 and 2009, CC BY
  4.0), downloaded by a pinned, checksummed script. No data is stored here.
- **Validation record** written before the results: 16 of 18 synthetic cases
  met, 2 misses recorded and pinned in tests. No field validation.
- **Commercial material**: decision record 0004, draft pilot statement of work,
  existing-data pilot finance scenario, outreach pack. Nothing was sent.
- Research register: new sources with their access status, and six corrected
  overstatements. Roadmap reordered. The scalar `obs` demo is now labelled a
  legacy example.
- Tests: 60 in the observation program (58 passed, 2 skipped in a clean
  install without the optional co-registration package or downloaded data).

## 0.5.1 (2026-12-01)

Follow-up to Milestone 1, hardening provenance and import trust.

- **Strict importer.** A dropped `.jsonl` with no `gfh.flight/1` header or fewer
  than five valid armed ticks is now rejected with a reason; a valid-but-
  imperfect file (malformed lines, out-of-order ticks, no declared timing) is
  replayed but marked incomplete and carries the list of problems. Timing is
  read from the record's own `fault` metadata; when absent it is shown unknown
  rather than assumed. Finite-number and coordinate-pair checks drop bad values
  instead of plotting them.
- **Honest provenance and identity.** The provenance footer now follows the
  loaded record (evidence source, reference source, run id, replicate id,
  autopilot family and short hash). An imported record does not inherit
  "simulator truth" or a Distribution Statement A, and the overall grade badge
  reads `n/a` while an imported record is selected rather than showing the
  bundled run's grade.
- **Configuration identity gate.** The scorer now also withholds a grade when
  flights were flown under different recorded autopilot settings (failsafe/EKF
  configuration), not only different campaigns or binaries.
- **Reproducible evidence bundle.** `harness/tools/make_manifest.py` emits a
  `MANIFEST.md`/`.json` with the SHA-256 of every record and the records
  tarball, the campaign and autopilot identity, the scorer version, the grade,
  and the one command that reproduces it. Committed for the ArduCopter run.
- Keyboard playback (space, arrows, Home/End) and a visible focus ring.
- Tests: configuration-identity gate (Python) and five strict-import cases
  (Node); 75 Python passed, 2 skipped; 18 Node.

## 0.5.0 (2026-12-01)

Milestone 1: evidence-backed replay assessments and trustworthy grading. The
focus is correctness of what the interface claims, not new features. Full
write-up in
[`docs/change-reports/milestone-1-trustworthy-grading.md`](docs/change-reports/milestone-1-trustworthy-grading.md).

- **Explicit evidence states.** A flight that is truncated, errored, has no
  stable hold, or has no ground truth through the fault window is scored
  `NO_DATA` with an `evidence` reason (`INCOMPLETE`, `NO_HOLD`,
  `NO_GROUND_TRUTH`, `STALE`). Missing evidence is never turned into a
  favourable zero. A `NO_DATA` replicate now surfaces instead of hiding behind
  a passing one.
- **Grade withholding.** `build_scorecard` withholds a complete grade, listing
  the specific reasons, unless the run has a clean baseline, every scenario and
  every declared replicate, no duplicate identities, compatible campaign and
  autopilot identities, and no unscored replicate. Grade `withheld` is distinct
  from `F`. Scorecards carry a `grading_version` (`resilience-grade/2`).
- **Mode change is not a failsafe.** The scorer records a mode change and
  whether it was a recognized recovery mode (`mode_changed`, `mode_after`,
  `entered_recovery`) as separate facts, and no longer softens an excessive
  excursion merely because the mode changed. Whether a change was a failsafe,
  and why, is left unknown. `failsafe_rate` is now `recovery_rate`.
- **Browser displays the authoritative scorecard.** The ground station no
  longer computes its own grade; the exporter ships the Python scorecard and
  the page displays it. A dragged-in record is replayed but shown ungraded.
  Assessment logic moved into a testable module (`groundstation/srk-assess.js`)
  with Node regression tests; missing evidence reads UNAVAILABLE, the EKF ratio
  is shown as a recorded metric (no rejection claim), recorded telemetry and
  simulator reference are in separate panels, the fabricated per-scenario tail
  number is gone, imported text is escaped, and the last-sample lookup is
  fixed.
- **Historical result preserved.** The committed ArduCopter run still grades
  **D** (5/14) when rescored; the original scorecard is kept as
  `scorecard.v1.{json,html}` and the new one is stamped `resilience-grade/2`.
  The frozen `standard-v1` suite SHA is unchanged.

## 0.4.2 (2026-11-30)

- Restyled the ground station to the SWORT brand: black and gray, the real
  hexagon emblem, monospace labels, a platform tail number, a build serial,
  and a Distribution Statement A header and footer.
- Made it more useful, drawing on the CSIA assurance approach: an
  evidence-backed Assessment panel (what is happening and the likely cause,
  not a single score), Vehicle health and Navigation integrity read out
  separately, a provenance line, and a map legend that states the true track
  is not known to the autopilot. True track is now white, estimate amber.
- New README banner: the real SWORT emblem with a catalog-style spec row.

## 0.4.1 (2026-11-30)

- Rewrote the README to be short and precise, with clear Installation, Usage
  and "how the grade works" (the math) sections, plus a plain comparison to
  related GNSS-security work and the CSIA methods the scoring descends from.
- Verified the math: the committed grade recomputes to D (5 of 14), the
  headline excursion is the true maximum, and the metres-per-degree geometry
  reproduces 111.32 m north and 55.66 m east at 60 degrees latitude.
- Removed every em and en dash from the repository's text.
- Wired the GitHub Pages URL into the README and the ground-station readme.

## 0.4.0 (2026-11-30)

Adds the **SWORT Ground Station**, a self-contained web replay of a GNSS
attack flight, SWORT's answer to a vendor ground station (compare AheadX
SPACE UAV), built around the one view that matters for resilience: the true
aircraft position versus what its autopilot believes.

- `groundstation/index.html`: a single-file browser app (no install, no
  network) with a true-vs-estimated track map, live telemetry (mode, fix,
  satellites, altitude, EKF innovation vs the 0.80 alarm, excursion, estimate
  error), a scrub timeline marking attack/failsafe/clear, and per-moment
  narration. Drag any `srk` record onto it to replay your own flight.
- `harness/tools/export_groundstation.py`: turns flight records into the
  compact `flights.js` the app reads, with positions resolved to metres from
  the hold point. Ships all eight `standard-v1` flights pre-loaded.
- A `pages` workflow to publish the station to GitHub Pages on demand.
- Exporter test; README and `groundstation/README.md`.

## 0.3.0 (2026-11-30)

Turns the fault engine into a product: the **SWORT GNSS Resilience Kit**, a
GPS crash-test bench that grades an aircraft's autopilot, not a monitor. This
is the deliberate split from CSIA, a tester, not a watcher.

- `srk` CLI: `list`, `test`, `score`, `report`.
- `standard-v1` frozen scenario suite (S0-S7): GPS loss, link degradation,
  constellation starvation, position jump, slow/fast drift spoof, jamming.
  All fly in position hold, where a GPS attack actually moves the aircraft.
- Vehicle-response scoring from the simulator's ground truth: physical
  excursion, estimate error, EKF innovation peak, failsafe mode and latency,
  recovery. A/B/C/D/F grade over the seven threat scenarios.
- Self-contained HTML scorecard with grade badge, per-scenario explanations,
  logo and embedded figures; reproducible figure generator.
- **Real result committed.** The full suite was flown against ArduCopter
  4.7.3 SITL (built from source): grade **D**, spoof scenarios fly the stock
  autopilot 50-120 m off with no failsafe. Records, scorecard and figures in
  `results/standard-v1/arducopter-4.7.3-sitl/`.
- Logo and banner assets; `CITATION.cff`; `SCENARIOS.md` (suite spec) and
  `COMMERCIAL.md` (offering). README re-led around the product.
- 15 resilience tests (suite definition, response scoring by hand, grading,
  CLI); the `sitl` CI workflow now flies the suite and uploads the scorecard.
- The position hold was changed from a zero-velocity command to a true
  position target after a review found the velocity hold hid the danger of
  position spoofing, the exact weakness the kit exists to expose.

## 0.2.0 (2026-11-29)

Adds the GNSS fault harness and releases the repository under Apache-2.0.

- `harness/`: the `gnss_fault_harness` package and the `gfh` CLI.
  - Fault schedules that define their own ground truth: denial, link loss,
    step, ramp, constellation and jamming.
  - A parameter map probed on the running autopilot: the ArduPilot 4.7.3
    `SIM_GPS1_*` family and the ArduCopter 3.3 `SIM_GPS_*` family.
  - A SITL launcher and MAVLink driver with fire-and-confirm parameter
    writes, ticks on the simulated clock, and an injection-reached-receiver
    check in every summary.
  - JSON Lines flight records, offline scoring, and a pluggable detector
    interface that separates verdict from applicability.
  - Four open baselines: `fix_status`, `ekf_innovation`, `raw_fused` and
    `receiver_integrity`.
  - Metrics: T_NA, T_UH, T_FH and T_SOFH, false-alarm time and latency,
    with bootstrap and Wilson intervals over flights.
  - TOML campaigns hashed into every record. `coverage_map.toml` holds
    9 arms × 4 flights.
  - `gfh capture` scores real u-blox logs through the C UBX parser, loaded
    with ctypes.
- Drivers: `ubx_parser_stats()`, `ubx_parser_pending()` and
  `ubx_parser_sizeof()` for foreign-function use, and the
  `libswort_avionics.so` shared-library target.
- Licensing: Apache-2.0 `LICENSE` and `NOTICE`, and an SPDX header on every
  source file (CI-checked).
- CI: harness tests on Python 3.11 and 3.13 against the freshly built
  shared library, a header check, and a manual `sitl` workflow that builds
  ArduCopter 4.7.3 SITL and runs the real-autopilot test.
- Found while checking the CLI on the golden capture: a fixed 0.5 s
  outage threshold treated every 1 Hz receiver capture as one long outage.
  The threshold now adapts to the record (2.5 times the median interval,
  never under 0.5 s), the score table shows `gap_s`, and a regression test
  covers 1 Hz data. The CLI also now exits quietly when its output pipe
  closes.
- Mutation check before release:
  - Swapping the latitude and longitude glitch parameters failed the
    end-to-end test, but not the parameter-mapping unit test, whose two
    offsets happened to convert to the same number of degrees. That test
    now uses distinct values and fails on the swap too.
  - Widening one ctypes field failed the binding tests.

## 0.1.0 (2026-11-29)

First release. Host-verified; not yet run on hardware.

- `swort_regbus_t` register-bus contract and `swort_status_t` error model.
- ICM-42688-P: init with identity check, range and rate configuration,
  register sampling, FIFO drain and parse (packets 1-3; packet 4 skipped).
- BMP390 and BMP388: init with identity, error-register and calibration
  checks, normal mode, floating-point compensation, SPI dummy-byte handling,
  range plausibility.
- UBX: streaming parser with resync and link statistics, encoder, decoders
  for NAV-PVT, NAV-STATUS, MON-RF, ACK.
- ISA pressure-altitude helper.
- `ubxdump` capture decoder (JSON Lines).
- Linux spidev and i2c-dev port (compiled, not exercised on a bus).
- CI: gcc and clang, ASan and UBSan, valgrind, two libFuzzer targets,
  cppcheck, Cortex-M7 and M4 cross builds with a symbol gate, and
  generated-file determinism.
