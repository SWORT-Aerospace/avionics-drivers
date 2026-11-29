# SWORT avionics drivers

Portable C11 drivers for the inertial, barometric and GNSS sensors that SWORT
Aerospace integrates on flight computers. One driver codebase runs on an
STM32, on a Linux companion computer, and against a fake device in host
tests, because the only thing a platform supplies is a three-function
register-bus port.

| Device | Class | Interfaces |
|---|---|---|
| TDK InvenSense **ICM-42688-P** | 6-axis IMU | SPI, I2C |
| Bosch Sensortec **BMP390** (and the register-compatible BMP388) | Barometer | SPI, I2C |
| u-blox **UBX protocol** (M8, M9, F9 and later receivers) | GNSS | any byte stream |

> **Status in brief (v0.1.0):** verified on a host against fakes, an
> independent reference implementation, published frames and fuzzing, and
> compiled for Cortex-M7 and Cortex-M4. **No driver has yet been run against a
> physical sensor.** See [Status](#status).

## Why this exists

- **Every flight-computer program needs these drivers.** Writing them once,
  to one standard and with tests, means each engagement starts from verified
  code rather than from a vendor example that has to be re-audited.
- **They are the input side of sensor integrity.** The
  [CSIA trust layer](https://github.com/SWORT-Aerospace/csia-trust-layer)
  can only judge what its drivers report. These drivers never turn a device's
  "no data" marker into a number. They pass the receiver's own spoofing and
  jamming state through, and they count every byte a GNSS link corrupts,
  because link errors are themselves evidence.

## What's in it

- **ICM-42688-P:** reset, identity check, range and rate configuration,
  register-mode sampling, and FIFO streaming (16-byte packets with
  timestamps). Output in SI units: m/s², rad/s, °C.
- **BMP390:** reset, identity check, calibration load with plausibility
  checks, normal-mode configuration, and the datasheet's floating-point
  compensation. The BMP3 SPI dummy byte is handled inside the driver. The
  device judges whether the oversampling and rate settings are compatible.
- **UBX:** a streaming frame parser that recovers frames from arbitrary noise,
  including frames that begin inside a corrupted one, plus a frame encoder
  and decoders for NAV-PVT, NAV-STATUS (spoofing-detection state), MON-RF
  (jamming state, jamming indicator, AGC, antenna) and ACK.
- **ISA helper:** pressure altitude from the ISO 2533 standard atmosphere.
- **`ubxdump`:** a command-line tool that decodes a raw UBX capture (a
  u-center log or a serial dump) into JSON Lines, ending with link-error
  statistics.
- **Linux port:** spidev and i2c-dev implementations of the register bus, for
  sensors wired directly to a companion computer.

## Status

| Area | State | Evidence |
|---|---|---|
| Host behaviour | Verified on a host. 1,050 checks across four suites, under gcc and clang, with ASan, UBSan and valgrind. | [`tests/`](tests/), [verification](docs/VERIFICATION.md) |
| Bus sequences | Every init write sequence is pinned byte for byte, and a bus failure is injected at every single operation. | `test_*_init_write_sequence`, `test_bus_failure_at_every_step` |
| BMP390 arithmetic | Matches an independent Python implementation exactly (worst relative difference 0) on 64 vectors. | [`tests/reference/`](tests/reference/) |
| UBX parser | Fuzzed: 14.6 M inputs locally, plus 120 s on every CI run. Byte-accounting invariant asserted on every input. Matches two frames published by u-blox. | [`tests/fuzz/`](tests/fuzz/) |
| Target builds | Compiled for Cortex-M7 and Cortex-M4. No heap, stdio or assert symbols (CI symbol gate). Zero static RAM. | [`tools/check_symbols.sh`](tools/check_symbols.sh) |
| Hardware | **Not run on any physical sensor or bus.** Register maps were transcribed from the datasheets by one author and not yet cross-checked. | [open items](docs/VERIFICATION.md#not-yet-verified) |
| Certification | None claimed. Not developed under DO-178C, and MISRA C compliance is not claimed. | [design rules](docs/DESIGN.md) |

**Passing host tests does not make a driver flight-ready.** The
[hardware bring-up procedure](docs/VERIFICATION.md#hardware-bring-up) lists
the checks that come next.

## Footprint

Release build, `-Os`, GNU Arm Embedded 13.2. All state lives in handles the
caller owns: the library has no `.data` and no `.bss`.

| | Cortex-M7 (STM32H7) | Cortex-M4F (STM32G4/F4) |
|---|---|---|
| Flash, whole library | 5.6 KB | 6.3 KB (software double for BMP390 compensation) |
| Static RAM | 0 | 0 |
| `icm42688_t` / `bmp390_t` / `ubx_parser_t` | 36 B / 144 B / 1,056 B | same |

## Quick start

Requirements: a C11 compiler, CMake 3.20 or newer, and Python 3 for the
generated test data.

```sh
cmake -S . -B build -G Ninja
cmake --build build
ctest --test-dir build --output-on-failure
```

Cross-compile for a Cortex-M target:

```sh
cmake -S . -B build-m7 -DCMAKE_TOOLCHAIN_FILE=cmake/arm-none-eabi.cmake -DSWORT_CPU=cortex-m7 -DCMAKE_BUILD_TYPE=Release
cmake --build build-m7
tools/check_symbols.sh build-m7/libswort_avionics.a arm-none-eabi-nm
```

Decode a receiver capture:

```sh
./build/ubxdump capture.ubx > capture.jsonl
```

Sanitizers (`-DSWORT_SANITIZE=ON`) and fuzzers (`-DSWORT_FUZZ=ON`, clang)
are CMake options. [`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs
every gate.

## Using the drivers

A port is three functions. On an STM32 with the vendor HAL, an SPI port looks
like this (illustrative; it is not compiled in CI because it needs the HAL):

```c
static swort_status_t spi_read(void *ctx, uint8_t reg, uint8_t *data, size_t len)
{
    board_spi_t *s = ctx;
    uint8_t addr = reg | 0x80u;                       /* read flag */
    HAL_GPIO_WritePin(s->cs_port, s->cs_pin, GPIO_PIN_RESET);
    bool ok = HAL_SPI_Transmit(s->hspi, &addr, 1, 2) == HAL_OK &&
              HAL_SPI_Receive(s->hspi, data, (uint16_t)len, 2) == HAL_OK;
    HAL_GPIO_WritePin(s->cs_port, s->cs_pin, GPIO_PIN_SET);
    return ok ? SWORT_OK : SWORT_E_BUS;
}
/* spi_write is the same with the read flag clear; delay_us wraps a timer. */
```

Then:

```c
icm42688_t imu;
icm42688_config_t cfg = icm42688_default_config();   /* 16 g, 2000 dps, 1 kHz, FIFO */
swort_regbus_t bus = { spi_read, spi_write, delay_us, &board_spi1 };
if (icm42688_init(&imu, &bus, &cfg) != SWORT_OK) { /* refuse to fly on it */ }

uint8_t raw[ICM42688_FIFO_PACKET3_SIZE * 32];
icm42688_fifo_record_t rec[32];
size_t n_bytes, n_rec;
if (icm42688_fifo_drain(&imu, raw, sizeof raw, &n_bytes) == SWORT_OK &&
    icm42688_fifo_parse(&imu, raw, n_bytes, rec, 32, &n_rec) == SWORT_OK) {
    for (size_t i = 0; i < n_rec; i++) {
        if (rec[i].sample.accel_valid && rec[i].sample.gyro_valid) { /* use it */ }
    }
}
```

For GNSS, feed whatever bytes the UART delivered and drain frames:

```c
static ubx_parser_t gnss;                            /* ubx_parser_init(&gnss) once */
size_t w = ubx_parser_write(&gnss, rx, rx_len);      /* loop until all accepted */
ubx_frame_t f;
while (ubx_parser_next(&gnss, &f) == SWORT_OK) {
    ubx_nav_status_t st;
    if (ubx_decode_nav_status(&f, &st) == SWORT_OK && st.spoof_state >= UBX_SPOOF_INDICATED) {
        /* the receiver itself reports spoofing */
    }
}
/* gnss.stats.checksum_errors and bytes_discarded measure link health. */
```

## Repository layout

```
include/swort/   public headers: status, regbus, icm42688, bmp390, ubx, isa
src/             driver implementations (no platform code)
ports/linux/     spidev and i2c-dev register-bus port
tools/           ubxdump; the target symbol gate
tests/           host tests, fake register device, Python reference, fuzz targets, golden data
cmake/           Arm cross-compilation toolchain file
docs/            design rules, verification record, per-device notes, decision records
```

## Documentation

- [Design rules](docs/DESIGN.md): the rules every driver follows, and why
- [Verification](docs/VERIFICATION.md): what is verified and how, what is not, and the hardware bring-up procedure
- Device notes: [ICM-42688-P](docs/devices/ICM-42688-P.md) · [BMP390](docs/devices/BMP390.md) · [UBX](docs/devices/UBX.md)
- [ADR-0001](docs/adr/0001-register-bus-and-zero-allocation.md): register-bus injection and zero allocation
- [Contributing](CONTRIBUTING.md): the checklist a new driver must meet
- [Changelog](CHANGELOG.md)

## License

Not yet chosen. Until a `LICENSE` file is added, no rights are granted beyond
viewing.

---

SWORT Aerospace · [swort.net](https://swort.net) · Security reports:
see the [organization security policy](https://github.com/SWORT-Aerospace/.github/blob/main/SECURITY.md).
