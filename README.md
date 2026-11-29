# SWORT avionics drivers and GNSS fault harness

Sensor drivers for flight computers, and a GNSS fault-injection harness that
measures how long a monitor reports "healthy" while it is wrong.

The two halves share one job: turning what a sensor actually reports into
evidence a sensor-integrity monitor can be held to account against.

```
  IMU, barometer, GNSS receiver
        │
        ▼
  C drivers (STM32, Linux)  ──►  readings, device "no data" markers,
        │                        receiver spoof/jam state, link error counts
        │ the same UBX parser, loaded through ctypes
        ▼
  gfh capture  (real receiver logs, no ground truth)  ──┐
                                                         ├──►  any detector  ──►  exposure metrics
  gfh run      (ArduPilot SITL + injected fault)  ───────┘     (pluggable)        T_NA, T_UH, T_FH, T_SOFH,
               flight records with ground truth                                    false alarms, latency
```

| Part | What it is | Language |
|---|---|---|
| [**Drivers**](#drivers) | ICM-42688-P IMU, BMP390 barometer and u-blox UBX GNSS. Zero allocation, a three-function port, built for Cortex-M7 and M4. | C11 |
| [**GNSS fault harness**](#gnss-fault-harness) (`gfh`) | Flies a real ArduPilot autopilot in SITL, injects a scheduled GNSS fault, records every layer with ground truth, and scores any detector offline. | Python 3.11+ |

> **Status in brief (v0.2.0):**
> - **Drivers:** verified on a host and compiled for target; never run on a physical sensor.
> - **Harness:** its logic is verified, and its live loop is verified against a MAVLink protocol double. It has **not yet flown a real ArduPilot binary in this form**.
>
> Both gaps are listed, with the procedure that closes each one, in [Verification](docs/VERIFICATION.md).

## Why this exists

Integrity monitors fail in a specific, under-measured way: they report
healthy when they have no evidence to report anything. A GNSS denial removes
the very measurements an innovation check would use, so the check passes. A
slow position ramp is followed by the estimator, so a raw-versus-fused check
never sees a gap. A receiver that reports "spoofing state unknown" is easy to
read as "no spoofing".

This project makes that measurable:

- **The drivers never manufacture evidence.** A device's "no data" marker is
  never converted to a number, the receiver's own spoofing and jamming state
  is passed through, and every corrupted byte on the GNSS link is counted.
- **The harness supplies ground truth.** The fault schedule is the ground
  truth, so the time a detector spends healthy while a fault is present can
  be measured rather than guessed.
- **Applicability is kept separate from the verdict.** The time a detector
  spends healthy *because it could not look* (self-occluded) is reported
  apart from the time it looked and missed.

The method comes from SWORT's CSIA sensor-integrity research (work packages
C6 to C8). This repository makes it independent of any one monitor:
[CSIA](https://github.com/SWORT-Aerospace/csia-trust-layer), a third-party
monitor, or the four open baselines included here all plug into the same
interface.

## Drivers

| Device | Class | Interfaces | Notes |
|---|---|---|---|
| TDK InvenSense **ICM-42688-P** | 6-axis IMU | SPI, I2C | Register and FIFO sampling, SI units, no-data markers reported as invalid |
| Bosch Sensortec **BMP390** / BMP388 | Barometer | SPI, I2C | Datasheet compensation, SPI dummy byte handled, device-judged configuration |
| u-blox **UBX** (M8 and later) | GNSS | any byte stream | Resynchronising parser; NAV-PVT, NAV-STATUS (spoofing), MON-RF (jamming), ACK |

Also included:

- an ISA pressure-altitude helper;
- `ubxdump`, which decodes a capture to JSON Lines and ends with link statistics;
- a Linux spidev/i2c-dev port for sensors wired to a companion computer.

**Design rules** ([full list](docs/DESIGN.md)):

- No heap and no static RAM.
- Every loop is bounded.
- Errors are return values.
- A device is never configured before its identity is confirmed.

**Footprint** (Release, `-Os`, GNU Arm 13.2):

| | Cortex-M7 (STM32H7) | Cortex-M4F (STM32G4/F4) |
|---|---|---|
| Flash, whole library | 5.6 KB | 6.4 KB |
| Static RAM | 0 | 0 |
| Handles: `icm42688_t` / `bmp390_t` / `ubx_parser_t` | 36 B / 144 B / 1,056 B | same |

## GNSS fault harness

```sh
gfh plan  harness/campaigns/coverage_map.toml                    # what would fly
gfh run   harness/campaigns/coverage_map.toml --sitl BIN \
          --defaults copter.parm --out runs/coverage             # fly it on ArduPilot SITL
gfh score runs/coverage                                          # score every built-in detector
gfh score runs/coverage --detector mypkg.monitor:MyDetector      # or yours
gfh capture flight.ubx                                           # real receiver log, no ground truth
```

### Fault classes

Each fault is a schedule, so what is injected and the ground truth come from
one definition. Parameter names are probed on the running autopilot, not
assumed from a version number.

| Kind | What the receiver experiences | Current ArduPilot (4.7.3) | Legacy (3.3) |
|---|---|---|---|
| `denial` | Lock lost, stream continues | `SIM_GPS1_ENABLE` | `SIM_GPS_DISABLE` |
| `link_loss` | A percentage of bytes dropped | `SIM_GPS1_BYTELOS` | `SIM_GPS_BYTELOSS` |
| `step` | Instant horizontal offset, fix kept | `SIM_GPS1_GLTCH_X/Y` | `SIM_GPS_GLITCH_X/Y` |
| `ramp` | Offset grown linearly, fix kept | same, updated at 5 Hz | same |
| `constellation` | Fewer satellites | `SIM_GPS1_NUMSATS` | `SIM_GPS_NUMSATS` |
| `jamming` | Lock flickers, position and accuracy wander | `SIM_GPS1_JAM` | not available: refused |

### Metrics

Over the monitored window (armed, after the pre-registered arm time), with
`A` = the detector's test had evidence and `F` = the fault is truly present:

| Quantity | Definition | Needs ground truth |
|---|---|---|
| `T_NA` | time with `A = 0` | no |
| `T_UH` | time with `A = 0` and the verdict HEALTHY: unsupported healthy | no |
| `T_FH` | time with `F = 1` and the verdict HEALTHY: false healthy | yes |
| `T_SOFH` | time with `F = 1`, `A = 0` and the verdict HEALTHY: self-occluded false healthy | yes |
| false alarm | time with `F = 0` and the verdict FAULT | yes |
| latency | first FAULT at or after onset | yes |

Stream outages (intervals over 2.5 times the record's typical tick
interval) are excluded and reported separately, never counted as healthy
time. Arm summaries use the flight as the unit of independence, with
bootstrap and Wilson intervals.

### Detectors included

| Name | Check | Blind spot, by construction |
|---|---|---|
| `fix_status` | No 3D fix, or too few satellites | Any fault that keeps the fix |
| `ekf_innovation` | ArduPilot's EKF position test ratio above 0.8 | Denial: no GPS measurements to test, so it self-occludes |
| `raw_fused` | Raw receiver position far from the fused estimate | A ramp slow enough for the estimator to follow |
| `receiver_integrity` | The receiver's own spoofing and jamming state | State "unknown"; not emulated by SITL |

Each one can abstain honestly (the default) or pass when it has no evidence
(`@when_inapplicable=HEALTHY`). Running both variants on the same flights
measures what abstaining costs.

## Status

| Area | State | Evidence |
|---|---|---|
| Driver host behaviour | 1,050 checks under gcc and clang, with ASan, UBSan and valgrind | [`tests/`](tests/) |
| Driver bus sequences | Init sequences pinned byte for byte; a bus failure injected at every operation | `test_*_init_write_sequence` |
| BMP390 arithmetic | Matches an independent Python implementation exactly on 64 vectors | [`tests/reference/`](tests/reference/) |
| UBX parser | Fuzzed (14.6 M inputs locally, plus every CI run); matches frames u-blox publishes | [`tests/fuzz/`](tests/fuzz/) |
| Target builds | Cortex-M7 and M4. No heap, stdio or assert symbols. Zero static RAM | [`tools/check_symbols.sh`](tools/check_symbols.sh) |
| Harness logic | 46 tests: faults, parameter mapping, records, metrics computed by hand, detectors, campaigns, CLI. Mutation-checked | [`harness/tests/`](harness/tests/) |
| Harness live loop | End to end against a MAVLink protocol double: connect, parameters with readback, arm, takeoff, inject, record, score | `test_autopilot_protocol.py` |
| Capture binding | The ctypes decode equals the C tool's golden decode field for field | `test_capture.py` |
| **Real ArduPilot SITL** | **Not yet flown by this package.** The 4.7.3 parameter names come from its source, and the method ran against ArduCopter 3.3 in the CSIA research. A manual CI workflow builds Copter-4.7.3 and runs the SITL test | [`sitl.yml`](.github/workflows/sitl.yml), [open items](docs/VERIFICATION.md#not-yet-verified) |
| **Hardware** | **No driver has run on a physical sensor** | [bring-up procedure](docs/VERIFICATION.md#hardware-bring-up) |
| Certification | None claimed. Not DO-178C; MISRA C compliance not claimed | [design rules](docs/DESIGN.md) |

## Quick start

Drivers, tests and the shared library the harness binds to:

```sh
cmake -S . -B build -G Ninja && cmake --build build && ctest --test-dir build --output-on-failure
```

Harness:

```sh
python3 -m venv .venv && .venv/bin/pip install -e "harness[dev]"
.venv/bin/pytest harness
.venv/bin/gfh plan harness/campaigns/coverage_map.toml
```

To fly, build ArduCopter SITL yourself (GPLv3; this repository never
redistributes it) and point `gfh` at it. ArduPilot's own documentation
lists the build prerequisites; [`sitl.yml`](.github/workflows/sitl.yml)
shows the minimal set.

```sh
git clone --depth 1 --branch Copter-4.7.3 https://github.com/ArduPilot/ardupilot
cd ardupilot && git submodule update --init --recursive --depth 1
./waf configure --board sitl && ./waf copter
```

```sh
gfh run harness/campaigns/coverage_map.toml --sitl ardupilot/build/sitl/bin/arducopter \
    --defaults ardupilot/Tools/autotest/default_params/copter.parm --out runs/coverage
```

Cross-compile the drivers for a Cortex-M target:

```sh
cmake -S . -B build-m7 -DCMAKE_TOOLCHAIN_FILE=cmake/arm-none-eabi.cmake -DSWORT_CPU=cortex-m7 -DCMAKE_BUILD_TYPE=Release
cmake --build build-m7 && tools/check_symbols.sh build-m7/libswort_avionics.a arm-none-eabi-nm
```

## Writing a detector

A detector is any object with a `name`, `reset()`, and `update(tick)` that
returns an `Assessment`. It must be causal: it may use the current tick and
earlier ones, never later ones.

```python
from gnss_fault_harness.detectors import Assessment, Verdict

class HdopDetector:
    name = "hdop"
    def reset(self): pass
    def update(self, tick):
        if tick.rx_h_acc_m is None:
            return Assessment(Verdict.NOT_APPLICABLE, applicable=False)
        bad = tick.rx_h_acc_m > 10.0
        return Assessment(Verdict.FAULT if bad else Verdict.HEALTHY, applicable=True)
```

```sh
gfh score runs/coverage --detector mymodule:HdopDetector
```

Passive monitors are scored offline from recorded flights, which is exactly
equivalent to running them in the loop. One campaign can therefore score
every detector, including ones written after the flights.

## Repository layout

```
include/swort/  src/   C drivers: public headers and implementations
ports/linux/           spidev and i2c-dev register-bus port
tools/                 ubxdump; the Cortex-M symbol gate
tests/                 C tests, fake register device, BMP390 reference, fuzz targets, golden capture
cmake/                 Arm cross-compilation toolchain
harness/               gnss_fault_harness package, campaigns, tests
docs/                  design rules, verification record, device notes, harness guide, decision records
```

## Documentation

- [Harness guide](docs/harness/HARNESS.md): architecture, the record format, metrics, autopilot support, adding a fault or a detector
- [Verification](docs/VERIFICATION.md): what is verified and how, what is not, and the procedures that close the gaps
- [Driver design rules](docs/DESIGN.md)
- Device notes: [ICM-42688-P](docs/devices/ICM-42688-P.md) · [BMP390](docs/devices/BMP390.md) · [UBX](docs/devices/UBX.md)
- Decision records: [ADR-0001](docs/adr/0001-register-bus-and-zero-allocation.md) (register bus, zero allocation) · [ADR-0002](docs/adr/0002-record-then-score.md) (record then score, the GPL boundary)
- [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

## License

[Apache License 2.0](LICENSE). See [NOTICE](NOTICE). ArduPilot, which the
harness drives, is GPLv3 and is never vendored or redistributed here.

---

SWORT Aerospace · [swort.net](https://swort.net) · Security reports: see the
[organization security policy](https://github.com/SWORT-Aerospace/.github/blob/main/SECURITY.md).
Do not post export-controlled data, CUI or program information in issues.
