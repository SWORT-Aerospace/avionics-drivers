# Changelog

## 0.1.0 (2026-11-29)

First release. Host-verified; not yet run on hardware.

- `swort_regbus_t` register-bus contract and `swort_status_t` error model.
- ICM-42688-P: init with identity check, range and rate configuration,
  register sampling, FIFO drain and parse (packets 1–3; packet 4 skipped).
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
