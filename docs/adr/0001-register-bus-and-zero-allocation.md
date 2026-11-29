# ADR-0001: Register-bus injection and zero allocation

**Status:** accepted · **Date:** 2026-11-29

## Context

SWORT builds flight computers for different programs on different MCUs
(STM32H7 and STM32G4 so far), and also runs sensor software on Linux
companion computers. Sensor drivers have historically been rewritten per
board, usually starting from vendor example code that is coupled to one HAL,
allocates, blocks in polling loops, and turns device error markers into
numbers. Each rewrite has to be re-reviewed, and none of them can be tested
without hardware.

## Decision

1. Drivers depend on one interface, `swort_regbus_t`: register read, register
   write, and a microsecond delay, plus an opaque context. Platform code lives
   only in ports.
2. Drivers allocate nothing and hold no static state. Every handle is a plain
   struct the caller owns.
3. Every fallible call returns `swort_status_t`. Drivers never retry, assert
   or abort.
4. Device-specific bus framing (the BMP3 SPI dummy byte) belongs to the
   driver. Generic framing (the SPI read flag) belongs to the port.
5. ISO C11, no extensions, warnings as errors on host and target compilers.

## Consequences

- One driver codebase is testable on a host against a fake register device.
  The fake records every bus operation, so init sequences can be pinned byte
  for byte and failures injected at every step. This is the main reason for
  the decision.
- A new board needs about 40 lines of port code, not a driver rewrite.
- The interface costs one indirect call per bus transaction. That is
  negligible against SPI and I2C transfer times.
- The register-level interface does not model DMA or queued transfers. A
  future high-rate driver that needs DMA will need an asynchronous
  interface; that will be a separate ADR, not a change to this one.
- The UBX parser, which is not register-based, follows rules 2, 3 and 5
  but not rule 1: it takes bytes, so it has no bus at all.
