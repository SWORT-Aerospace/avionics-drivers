# Verification record

Version 0.1.0. This records what has been verified, how, and what has not.
"Verified" here always means on a host or in a cross build; nothing in this
version has touched a physical sensor.

## Verified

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

## Not yet verified

These are open, in roughly the order they should close.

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
