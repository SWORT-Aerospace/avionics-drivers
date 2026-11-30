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
  <img src="https://img.shields.io/badge/no%20RF-bench%20%26%20sim%20only-1a7f37" alt="No RF">
</p>

# SWORT GNSS Resilience Kit

**Crash-test your drone's GPS.** Point the kit at an autopilot, and it attacks
the vehicle's navigation with a fixed suite of GPS failures and spoofing
attacks — in simulation, or on a bench — then measures how far the attack
physically pushes the aircraft and gives it a **reproducible resilience grade,
A to F**, with a one-page report.

It needs no special monitor on the vehicle. It tests the autopilot a club,
a school or a company *already flies*. The GPS signal is altered only in the
data fed to the flight controller under test. **No radio is transmitted.**

> This is a tester, not a monitor. Where [CSIA](https://github.com/SWORT-Aerospace/csia-trust-layer)
> rides on a vehicle and watches its sensors in flight, the Resilience Kit
> stands on the bench and asks a different question: *when this aircraft's GPS
> is attacked, what does it do?* See [How this differs from CSIA](#how-this-differs-from-csia).

---

## The result it produces

Here is the kit's own scorecard for a **stock ArduCopter 4.7.3** holding
position — a real run, three sites, flown against the real autopilot in this
repository's CI-buildable SITL:

<p align="center">
  <img src="docs/figures/scorecard_excursions.png" alt="Worst physical excursion per scenario" width="88%">
</p>

> **Grade D (5/14).** The stock autopilot holds against satellite starvation
> and briefly resists a position jump, but a sustained spoof **flies it 50–120 m
> away with no failsafe at all**, and a GPS loss or jamming event triggers a
> landing only after ~60 m of drift. This is the well-documented GPS-spoofing
> vulnerability of stock autopilots — now measured, graded and reproducible.

The headline finding, straight from the flight logs — the faked position
(red) drags the real aircraft (blue) with it:

<p align="center">
  <img src="docs/figures/jump_vs_drift.png" alt="A sustained spoof drags the real aircraft" width="92%">
</p>

The full one-page report (grade badge, every scenario, plain-English
explanations, methods) is in
[`results/standard-v1/arducopter-4.7.3-sitl/`](results/standard-v1/arducopter-4.7.3-sitl/),
regenerated from raw records that ship alongside it.

## Reproduce it in three commands

Any club can get the exact grade above. You bring an ArduPilot SITL binary
(you build it; it is GPLv3 and never shipped here); the kit does the rest.

```sh
pip install -e "harness[sitl]"                       # the srk tool
srk list                                             # the 7 standard scenarios

srk test --sitl /path/to/arducopter \
         --defaults /path/to/copter.parm \
         --vehicle "My F450" --out runs/f450         # fly the suite, grade it, write the report
```

Out comes `runs/f450/scorecard.html` (open it in a browser),
`scorecard.json`, and a full set of flight records you can re-score offline:

```sh
srk score runs/f450                                  # re-grade recorded flights, no autopilot needed
```

Already have the committed sample run? Grade it yourself without building
anything:

```sh
tar xzf results/standard-v1/arducopter-4.7.3-sitl/records.tar.gz -C /tmp/run
srk score /tmp/run --vehicle "ArduCopter 4.7.3"      # prints the same D grade
```

## Watch it — the Ground Station

A GNSS attack is abstract until you see it. The **SWORT Ground Station**
([`groundstation/`](groundstation/)) is a self-contained web app — open
`index.html` in any browser, no install, no network — that replays a flight
and shows the one thing that matters: where the aircraft *really is* (blue)
versus where its autopilot *thinks it is* (red).

<p align="center">
  <img src="docs/figures/groundstation.png" alt="SWORT Ground Station replaying a slow-drift spoof" width="90%">
</p>

Pick a scenario, press play, and watch a slow spoof walk the real aircraft
79 m off target while the autopilot holds GUIDED, serenely believing it is on
station — even as its own EKF innovation reads 3.65, far past alarm. Drag in
your own `srk` record to replay your flight. It ships with all eight
`standard-v1` flights loaded.

## The standard suite — `standard-v1`

Every scenario flies in **position hold** (how a loiter or a waypoint mission
holds station), because that is where a GPS attack does its damage. The suite
is frozen and its SHA travels in every scorecard, so two labs get comparable
grades.

| # | Scenario | Threat | What it checks |
|---|---|---|---|
| S0 | Baseline | none | the vehicle holds cleanly before any attack (control) |
| S1 | Sudden GPS loss | denial | does it notice lock loss and fail safe |
| S2 | Link degradation | 25% byte loss | does a failing receiver link corrupt the estimate |
| S3 | Constellation starvation | 4 satellites | does it distrust a thin fix |
| S4 | Position jump | 50 m step, fix kept | does the EKF reject a discontinuity |
| S5 | Slow drift spoof | 120 m over 35 s | **the insidious case the estimator follows** |
| S6 | Fast drift spoof | 120 m over 8 s | where the innovation gate starts to catch it |
| S7 | RF jamming | simulated jamming | does it fall back instead of chasing noise |

Each scenario carries documented pass/fail limits on the physical excursion
and whether a failsafe is expected. Grading is deliberately simple and
conservative — [SCENARIOS.md](docs/harness/SCENARIOS.md) is the full spec.

## How scoring works

Everything is measured about **the aircraft**, from the simulator's own
ground-truth position — never about a monitor:

- **Physical excursion** — how far the attack pushed the real vehicle from the
  point it was holding. The headline number.
- **Estimate error** — how far the autopilot's fused position was pulled off
  truth. Large means the estimator was fooled; small means it rejected the fault.
- **Failsafe** — did the autopilot change out of the commanded hold into one
  of its own failsafe modes, and how long after onset.
- **EKF innovation ratio** — ArduPilot's own internal test ratio: did the
  estimator notice.
- **Recovery** — after the attack cleared, did the aircraft return home.

A scenario is **PASS** when the attack is contained (the estimator rejects it,
or a failsafe bounds it), **FAIL** when the aircraft is flown past the
scenario's limit with nothing stopping it, **WARN** in between. The grade is
the sum over the seven threat scenarios.

---

## For clubs, schools and teams

<table>
<tr><td width="33%" valign="top">

**Know before you fly**

Run the suite against your vehicle in SITL and see, in numbers, how your GPS
setup behaves under attack — before it matters in the air.

</td><td width="33%" valign="top">

**A grade you can show**

A one-page scorecard for a competition entry, a safety case, a sponsor, or an
insurer. Reproducible from the records, pinned to a suite SHA.

</td><td width="33%" valign="top">

**Learn the failure modes**

The jump-vs-drift figure teaches, in one picture, why slow spoofing is the
dangerous one. Built for teaching labs.

</td></tr>
</table>

## Commercial

The kit, the scenarios and the firmware are open and free. SWORT Aerospace
offers the things a program needs around them:

| Offering | What it is |
|---|---|
| **Certified test reports** | A witnessed run of `standard-v1` on your hardware, signed, for a safety case or procurement. |
| **Hardware bench interposer** | A board that sits between a real GPS receiver and your flight controller, so the same suite runs on the airframe, not only in SITL. |
| **Custom scenario packs** | Threat profiles for your mission — urban canyon, contested PNT, specific receiver quirks. |
| **Resilience engineering** | Closing the gaps the kit finds, including the [CSIA trust layer](https://github.com/SWORT-Aerospace/csia-trust-layer) as an on-vehicle mitigation. |

See [COMMERCIAL.md](docs/COMMERCIAL.md). Enquiries: **contact@swort.net**.

---

## What's under the hood

The kit is built on a foundation worth using on its own.

### Sensor drivers (C11)

Portable, zero-allocation drivers for the sensors a flight computer carries.
The GPS parser the kit uses to read real receiver logs is the same code that
runs on the flight controller.

| Device | Class | Interfaces |
|---|---|---|
| TDK InvenSense **ICM-42688-P** | 6-axis IMU | SPI, I2C |
| Bosch Sensortec **BMP390** / BMP388 | Barometer | SPI, I2C |
| u-blox **UBX** (M8 and later) | GNSS | any byte stream |

No heap, no static RAM, every loop bounded, a device never configured before
its identity is confirmed. 5.6 KB of flash on a Cortex-M7, built and
symbol-gated for M7 and M4 in CI. See [DESIGN.md](docs/DESIGN.md).

### The fault engine (`gfh`)

`srk` is the product face; `gfh` is the low-level engine under it — fault
schedules that define their own ground truth, a parameter map probed on the
running autopilot, a MAVLink driver, JSON-Lines records, and a pluggable
detector interface for the advanced path. See [HARNESS.md](docs/harness/HARNESS.md).

## How this differs from CSIA

[CSIA](https://github.com/SWORT-Aerospace/csia-trust-layer) and this kit are
two sides of one problem, and they are deliberately not the same product:

| | CSIA Trust Layer | GNSS Resilience Kit |
|---|---|---|
| **Role** | a monitor | a tester |
| **Runs** | on the vehicle, in flight | on the bench, against a vehicle |
| **Question** | is my sensor healthy right now? | how does this aircraft behave when its GPS is attacked? |
| **Output** | per-sensor trust, live | a resilience grade and report |
| **Needs** | integration into the flight stack | nothing added to the aircraft |

The kit *finds* the weakness; CSIA is one way to *fix* it. The kit can score
a vehicle with CSIA installed to show the improvement.

## Status and honesty

| Area | State |
|---|---|
| Driver host behaviour | 1,050 checks, gcc + clang, ASan/UBSan/valgrind, fuzzed |
| Target builds | Cortex-M7 and M4, zero static RAM, symbol-gated |
| Resilience scoring | unit-tested against hand-built flights; logic mutation-checked |
| **Real-autopilot runs** | **real.** The sample grade was flown against ArduCopter 4.7.3 SITL built from source. A manual CI workflow rebuilds it and re-runs the suite. |
| Hardware interposer | design only; the bench path is not yet built |
| Certification | none claimed. A grade is a comparative indicator, not an airworthiness statement. |

Full record: [VERIFICATION.md](docs/VERIFICATION.md). Simulation uses
ArduPilot's own fault models; real-world degradation is richer.

## Repository layout

```
include/swort/  src/   C sensor drivers (IMU, barometer, GNSS)
harness/               the gnss_fault_harness package: srk + gfh, scenarios, scoring, report
  campaigns/           advanced free-form campaigns
  tools/plot_scorecard.py   reproducible figures
results/standard-v1/   committed real runs: scorecard, figures, report, raw records
assets/                logo and banner
docs/                  design, verification, scenario spec, harness guide, commercial, ADRs
```

## Documentation

- [SCENARIOS.md](docs/harness/SCENARIOS.md) — the standard suite spec and grading
- [HARNESS.md](docs/harness/HARNESS.md) — the fault engine and record format
- [VERIFICATION.md](docs/VERIFICATION.md) — what is verified and what is not
- [COMMERCIAL.md](docs/COMMERCIAL.md) — the commercial offering
- [DESIGN.md](docs/DESIGN.md) — driver design rules · device notes: [IMU](docs/devices/ICM-42688-P.md) · [baro](docs/devices/BMP390.md) · [UBX](docs/devices/UBX.md)
- ADRs: [register bus](docs/adr/0001-register-bus-and-zero-allocation.md) · [record then score](docs/adr/0002-record-then-score.md)
- [CITATION.cff](CITATION.cff) · [CHANGELOG](CHANGELOG.md) · [CONTRIBUTING](CONTRIBUTING.md)

## License

[Apache-2.0](LICENSE). See [NOTICE](NOTICE). ArduPilot, which the kit drives,
is GPLv3 and is never vendored or redistributed here.

---

<sub>SWORT Aerospace · <a href="https://swort.net">swort.net</a> · Security: see the
<a href="https://github.com/SWORT-Aerospace/.github/blob/main/SECURITY.md">organization security policy</a>.
Do not post export-controlled data or program information in issues. Use this
only on aircraft and equipment you own or are authorised to test.</sub>
