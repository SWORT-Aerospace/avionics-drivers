<!-- SPDX-License-Identifier: Apache-2.0 -->
<p align="center">
  <img src="assets/banner.png" alt="SWORT GNSS Resilience Kit" width="100%">
</p>

<p align="center">
  <a href="https://github.com/SWORT-Aerospace/avionics-drivers/actions/workflows/ci.yml"><img src="https://github.com/SWORT-Aerospace/avionics-drivers/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="Apache-2.0">
  <img src="https://img.shields.io/badge/C-C11-00599c" alt="C11">
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776ab" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/autopilot-ArduPilot%20SITL-cf5500" alt="ArduPilot">
  <img src="https://img.shields.io/badge/no%20RF-sim%20%26%20bench%20only-1a7f37" alt="No RF">
</p>

# SWORT GNSS Resilience Kit

Point this at a drone's autopilot and it attacks the GPS the way a real
spoofer or jammer would, in simulation, then measures how far the attack
actually pushes the aircraft and gives it a grade from A to F. You get a
one-page report and a browser replay of the flight. Nothing is added to the
vehicle, and no radio is transmitted.

It tests the autopilot a club, a lab or an operator already flies. Where
[CSIA](https://github.com/SWORT-Aerospace/csia-trust-layer) rides on a vehicle
and watches its sensors, this stays on the bench and asks the other half of
the question: when the GPS is attacked, what does the aircraft do?

## Find your way

| You want to | Go to | Time |
|---|---|---|
| Grade an autopilot against GPS attacks | [Install](#install), then [Use it](#use-it) | about 10 minutes, plus one SITL build |
| Watch a recorded attack without installing anything | [`groundstation/index.html`](groundstation/) | 1 minute |
| Compare two terrain surveys you already hold | [Terrain Watch](programs/aerial-observatory/docs/terrain-watch/README.md) | 5 minutes on the example |
| Rerun the adaptive-observation experiment | [Adaptive observation](#the-adaptive-observation-experiment) | 3 minutes |
| See what is proven and what is not | [Status and honesty](#status-and-honesty), [docs/VERIFICATION.md](docs/VERIFICATION.md) | |

## What is in this repository

| Program | What | Status | Where |
|---|---|---|---|
| **GNSS Resilience Kit** (primary) | bench/SITL navigation-resilience testing and grading | real SITL result committed; evidence-backed grading | this repo root, `harness/`, `groundstation/`, `results/` |
| **SWORT Aerial Observatory** *(provisional)* | a separate observation program. Its first offer, **SWORT Terrain Watch** *(provisional)*, compares repeat terrain surveys a customer already holds and reports reviewed changes with their measurement limits | **demonstration on real public data**; validated on synthetic tests with two recorded misses; no aircraft, no flight result, no customer, no paid pilot | [`programs/aerial-observatory/`](programs/aerial-observatory/), [Terrain Watch](programs/aerial-observatory/docs/terrain-watch/README.md), [adaptive-observation demonstrator](programs/aerial-observatory/docs/adaptive-observatory/README.md) (simulation only; primary hypothesis not supported) |

The two are kept separate on disk and do not depend on each other. **CSIA** is a
distinct assurance concept in [its own repository](https://github.com/SWORT-Aerospace/csia-trust-layer)
and is **not** a dependency of either. The observation program is self-contained
and extractable to its own repository later; nothing here claims flight
readiness, certification, customer demand or any government affiliation.

## The result

Here is the kit's own grade for a stock ArduCopter 4.7.3 holding position,
flown three times against each attack in this repository's CI-buildable SITL:

<p align="center">
  <img src="docs/figures/scorecard_excursions.png" alt="Worst excursion per attack" width="86%">
</p>

**Grade D, 5 out of 14.** The autopilot shrugs off a thin satellite count and
resists a sudden jump for a few seconds, then a steady spoof walks it 50 to
120 metres off with no alarm at all, and a full GPS loss or a jamming burst
makes it land only after about 60 metres of drift. This is the known
GPS-spoofing weakness of an unmitigated autopilot, now measured and
reproducible. The full report is in
[`results/standard-v1/arducopter-4.7.3-sitl/`](results/standard-v1/arducopter-4.7.3-sitl/).

### Two follow-up experiments (simulation only)

<p align="center">
  <img src="docs/figures/dual_receiver.png" alt="Worst displacement per scenario for one receiver, two receivers with the fault on one, and two receivers with the fault on both" width="86%">
</p>

| Question | Answer | Record |
|---|---|---|
| Does a second GPS receiver help? | With EKF lane affinity the grade goes from **D to A** when the fault reaches one receiver, and stays at **D** when it reaches both. A second receiver helps against a faulty receiver, not against a jammer or spoofer that covers the whole aircraft | [`docs/harness/DUAL-RECEIVER.md`](docs/harness/DUAL-RECEIVER.md) |
| Does an older release grade the same? | ArduCopter 4.6.3 grades **F**, 4 of 14. Spoofing results match 4.7.3 to within a metre. Its worst jamming flight drifted further, but flights vary too much to call the releases different | [`docs/harness/SECOND-BUILD.md`](docs/harness/SECOND-BUILD.md) |

## The adaptive-observation experiment

A separate, simulation-only study in the observation program. Question: if a
survey aircraft's science module could judge its own data in flight and ask
for a repeat pass, should it also take navigation quality into account?

<p align="center">
  <img src="programs/aerial-observatory/docs/adaptive-observatory/figures/evaluation_synthetic.png" alt="Verified and wrongly accepted tiles per mission for four collection strategies, simulation only" width="86%">
</p>

**The combined design did not win.** On 540 held-out simulated missions it
verified about 4 fewer tiles of 96 than adapting alone, and accepted about 2
fewer wrong ones. With a constant instrument bias, every strategy accepted
about half the site wrongly. The protocol was frozen before the evaluation
ran, and the negative result is published as it came out. No flight, no
hardware.

```sh
pip install -e "programs/aerial-observatory[adaptive]"
adaptobs run --family F4 --seed 2000 --config D --out /tmp/adaptobs-demo   # then open console.html
adaptobs matrix --split evaluation --out /tmp/eval.json                    # the full comparison, about 2 minutes
```

Details: [README](programs/aerial-observatory/docs/adaptive-observatory/README.md),
[results](programs/aerial-observatory/docs/adaptive-observatory/RESULTS.md),
[protocol](programs/aerial-observatory/docs/adaptive-observatory/PROTOCOL.md).

## Install

The scoring tools are pure Python. Flying the suite also needs an ArduPilot
SITL binary, which you build yourself (it is GPLv3 and is never shipped here).

```sh
git clone https://github.com/SWORT-Aerospace/avionics-drivers
cd avionics-drivers
python3 -m venv .venv && . .venv/bin/activate
pip install -e "harness[sitl]"          # the srk tool + MAVLink
```

To fly, build ArduCopter SITL once (about 2 minutes after the first checkout):

```sh
git clone --depth 1 --branch Copter-4.7.3 https://github.com/ArduPilot/ardupilot
cd ardupilot && git submodule update --init --recursive --depth 1
./waf configure --board sitl && ./waf copter && cd ..
```

The C sensor drivers and the shared library the kit reads receiver logs with
build with CMake:

```sh
cmake -S . -B build -G Ninja && cmake --build build && ctest --test-dir build
```

## Use it

```sh
srk list                                 # the 7 standard attacks

srk test --sitl ardupilot/build/sitl/bin/arducopter \
         --defaults ardupilot/Tools/autotest/default_params/copter.parm \
         --vehicle "My F450" --out runs/f450      # fly the suite, grade it, write the report
```

That writes `runs/f450/scorecard.html` (open it in a browser),
`scorecard.json`, and the raw flight records. Re-grade the records at any time
with no autopilot present:

```sh
srk score runs/f450                      # prints the scorecard
```

Compare two recorded campaigns, for example before and after a change:

```sh
srk compare runs/before runs/after --out compare.html
```

The comparison refuses to state a change when the two runs flew different
suites or either grade was withheld, and it lists anything that limits the
reading, such as a different autopilot binary.

You can grade the committed sample run the same way, without building
anything:

```sh
mkdir -p /tmp/run
tar xzf results/standard-v1/arducopter-4.7.3-sitl/records.tar.gz -C /tmp/run
srk score /tmp/run                       # prints the same D
```

To score a real receiver log (a u-blox UBX capture from any vehicle, including
PX4), use `srk`'s sibling engine:

```sh
gfh capture flight.ubx                   # link health and receiver integrity, no ground truth
```

## Watch it: the Ground Station

Open [`groundstation/index.html`](groundstation/) in any browser (no install,
no network). Pick a flight, press play, and watch the real aircraft (white)
move while the autopilot's estimate (amber) stays put. Alongside the map it
reads out an evidence-backed assessment, the vehicle state, and the
navigation integrity separately, the way a real ground station would. It
ships with all eight flights loaded, and you can drag any `srk` record onto
it to replay your own.

<p align="center">
  <img src="docs/figures/groundstation-replay.gif" alt="Ground Station replay of the slow drift spoof: the true aircraft is walked 121 m from its hold point while the autopilot's estimate stays put" width="88%">
</p>

That clip is the slow drift spoof (S5) from the committed sample run, replayed
at 4x: a recording of a software-in-the-loop flight, not a live aircraft. A
still of the full page is in [`docs/figures/groundstation.png`](docs/figures/groundstation.png).

A hosted copy can go live on GitHub Pages at
`https://swort-aerospace.github.io/avionics-drivers/`. To turn it on, open
Settings, Pages, set the source to GitHub Actions, then run the **pages**
workflow once.

## How the grade works

Every number is measured about the aircraft, from the simulator's own
ground-truth position. None of it grades a monitor.

- **Excursion** is the farthest the true aircraft gets from the point it was
  told to hold, over the observation window. This is the headline. It is
  computed by the scorer from the simulator reference, not reported by the
  autopilot.
- **Estimate error** is how far the autopilot's fused position is from the
  simulator reference. Large means the estimator was fooled; small means the
  displacement is not reflected in its solution.
- A **mode change** is recorded as a fact: whether the autopilot left the
  commanded hold, to which mode, and how late. If that mode is a recognized
  recovery mode (LAND, RTL, and the like) it is marked as recovery. Whether the
  change was a failsafe, and what triggered it, is not inferred from the mode.
- **Evidence** is explicit. If a record is truncated, errored, or has no ground
  truth through the attack, the flight is `NO_DATA`, never a favourable zero.

Positions come from latitude and longitude using ArduPilot's own metres-per-
degree constant, so a commanded offset and the offset the autopilot reports
agree. North is `(lat1 - lat0) * 111318.845`; east is the same times
`cos(latitude)`. We checked it: 0.001 degree north is 111.32 m, and 0.001
degree east at 60 degrees latitude is 55.66 m, as it should be.

Every attack flies in **position hold**, because that is how a loiter or a
waypoint leg holds station, and it is where a GPS attack does its damage. A
spoof that shifts the estimate makes the controller fly the real aircraft to
keep the faked position on target.

A scenario is **PASS** when the displacement stays under the scenario's pass
line, **FAIL** when it is pushed past the scenario's limit without entering a
recovery mode (or past a hard cap even with one), and **WARN** in between. The
seven attack scenarios each score PASS = 2, WARN = 1, FAIL = 0, and the grade
is the sum:

| Points (of 14) | Grade |
|---|---|
| 13 or 14, no FAIL | A |
| 11 or 12, no FAIL | B |
| 8 to 10 | C |
| 5 to 7 | D |
| 0 to 4 | F |

Scenario S0 is a no-fault control. The **Python scorer is authoritative**: it
is the only thing that issues a grade, and the ground station displays the
scorecard it exports rather than computing one of its own. A **complete grade
is withheld**, with the specific reasons listed, unless the run has a clean
baseline, every scenario and every declared replicate, compatible campaign and
autopilot identities, fresh ground truth through each window, and a clean
recording completion. Every scorecard is stamped with a `grading_version` so a
rescored result is never silently confused with an older one. The full
definitions, thresholds and grading are in
[docs/harness/SCENARIOS.md](docs/harness/SCENARIOS.md).

## The standard suite, `standard-v1`

Frozen and hashed into every scorecard, so two labs get comparable grades.

| # | Attack | What it is | Stock ArduCopter |
|---|---|---|---|
| S0 | Baseline | no fault (control) | PASS |
| S1 | Sudden GPS loss | receiver lock lost | WARN, lands after ~62 m |
| S2 | Link degradation | 25% of receiver bytes dropped | WARN, ~62 m |
| S3 | Constellation starvation | satellites cut to 4 | PASS |
| S4 | Position jump | 50 m step, fix kept | FAIL, 50.8 m |
| S5 | Slow drift spoof | 120 m over 35 s | FAIL, 120.8 m |
| S6 | Fast drift spoof | 120 m over 8 s | FAIL, 120.9 m |
| S7 | RF jamming | lock flickers, position wanders | WARN, ~66 m |

## What's inside

The kit sits on a foundation that is useful on its own.

- **C11 sensor drivers** for the ICM-42688-P IMU, the BMP390 barometer and
  u-blox UBX GNSS. No heap, no static RAM, every loop bounded, a device never
  configured before its identity is checked. 5.6 KB of flash on a Cortex-M7,
  built and symbol-gated for M7 and M4 in CI. See [docs/DESIGN.md](docs/DESIGN.md).
- **The fault engine** (`gfh`): attack schedules that carry their own ground
  truth, a parameter map probed on the running autopilot, a MAVLink driver,
  JSON-Lines records, and a pluggable detector interface for the advanced
  path. See [docs/harness/HARNESS.md](docs/harness/HARNESS.md).

## How it compares

Most open GNSS-security work either detects spoofing from the signal (often
with machine learning) or fuzzes the MAVLink protocol. Those live on the
monitor and the message. This kit does the thing those skip: it grades the
flight behaviour of the vehicle under a fixed, reproducible attack suite, with
real SITL flights and a scorecard anyone can recompute from the records. A natural next step is to drive
the same scenarios from recorded real-world spoofing captures, such as the
public TEXBAT battery, through the hardware bench interposer on the roadmap.

The scoring itself descends from SWORT's CSIA research: the idea of separating
"the system looks healthy" from "the system is healthy", of tracking what each
reading depends on, and of deploying a new check in shadow mode first and
earning trust against a simple baseline before it is given any authority.
Those ideas shape how the kit reports, and they are how we would integrate a
fix once the kit has found a gap.

## Status and honesty

| Area | State |
|---|---|
| Driver host behaviour | 1,050 checks, gcc and clang, ASan/UBSan/valgrind, fuzzed |
| Target builds | Cortex-M7 and M4, zero static RAM, symbol-gated |
| Resilience scoring | unit-tested against hand-built flights; grade arithmetic and geometry verified |
| Real-autopilot runs | real: the sample grade was flown against ArduCopter 4.7.3 SITL built from source |
| Hardware interposer | design only; the on-airframe path is not built yet |
| Certification | none claimed. A grade is a comparative indicator, not an airworthiness statement |

Simulation uses ArduPilot's own fault models; real degradation is richer. Full
record in [docs/VERIFICATION.md](docs/VERIFICATION.md).

## Commercial

The kit is open and free. If you would rather have the work done, SWORT
Aerospace takes scoped, quoted engagements:

| Offer | Status today |
|---|---|
| Grade your ArduCopter configuration | deliverable now, in simulation |
| Before and after study of a change (`srk compare`) | deliverable now, in simulation; [sample](docs/commercial/SAMPLE-ASSESSMENT.md) |
| Custom scenario pack | by arrangement |
| Hardware bench run | not available; designed, not built |
| Terrain Watch pilot on your existing surveys | draft scope; no customer pilot yet |

Every deliverable comes with the raw records so the grade can be recomputed.
No certification is offered and none is implied. Details, the engagement
steps and what we will not say are in [docs/COMMERCIAL.md](docs/COMMERCIAL.md).
Enquiries: contact@swort.net, or open an
[assessment request](https://github.com/SWORT-Aerospace/avionics-drivers/issues/new?template=assessment-request.yml).

## License

[Apache-2.0](LICENSE), see [NOTICE](NOTICE). ArduPilot, which the kit drives,
is GPLv3 and is never vendored or redistributed here. Use this only on
aircraft and equipment you own or are authorised to test.

<sub>SWORT Aerospace, <a href="https://swort.net">swort.net</a>. Security
reports: see the <a href="https://github.com/SWORT-Aerospace/.github/blob/main/SECURITY.md">organization
security policy</a>. Do not post export-controlled data in issues.</sub>
