# Design rules

Every driver in this repository follows these rules. Each rule says how it is
enforced; a rule with no enforcement is marked as reviewed by hand.

## 1. Memory

**No dynamic allocation, no static mutable state.** Every byte of state lives
in a handle the caller declares (`icm42688_t`, `bmp390_t`, `ubx_parser_t`),
so the caller decides where it goes: static RAM, a task's stack, DTCM.

*Enforced:* the Cortex-M symbol gate ([`tools/check_symbols.sh`](../tools/check_symbols.sh))
fails on any `malloc`/`free` reference. `arm-none-eabi-size` reports `.data`
and `.bss` of 0 for the whole library, and the CI size report shows it on
every run.

**No variable-length arrays and no recursion.** *Enforced:* `-Wvla -Werror`.
*Reviewed by hand:* recursion.

## 2. Bounded work

Every loop is bounded by an input length or a compile-time constant, and each
bound is stated in a comment where the loop is not a plain `for` over an array:

- `icm42688_fifo_parse`: at most `len / 8` iterations (the smallest packet).
- `ubx_parser_next`: every iteration either returns or consumes at least one
  byte, so at most the number of bytes buffered. Worst case per input byte is
  one checksum over one maximum frame (1,032 bytes by default), which happens
  only on adversarial input.

*Enforced:* the fuzz targets (a non-terminating loop shows up as a libFuzzer
timeout). *Reviewed by hand:* the bound comments.

## 3. Errors are values

Every fallible function returns `swort_status_t`. Nothing calls `assert`,
`abort` or `exit`, and nothing writes to `errno`. A driver propagates
`SWORT_E_BUS` unchanged and never retries on its own: retry policy belongs to
the system, which knows the timing budget and the redundancy available.

*Enforced:* the symbol gate fails on `__assert_func`, `abort` and `exit`.

## 4. Device-reported invalid data never becomes a number

When a device says "no data" (ICM-42688-P −32768 and −128, BMP390 0x800000),
the driver sets a `valid` flag false and zeroes the SI field. It never passes
the marker through as a reading: −32768 is not a negative full-scale
acceleration. Compensated values outside the rated range are flagged the same
way.

*Enforced:* `test_no_data_marker`, `test_read_and_plausibility`.

## 5. Never configure an unidentified device

Init reads the identity register immediately after reset. On a mismatch it
returns `SWORT_E_ID` before writing any configuration, so a wiring error or a
substituted part is never driven with the wrong register map.

*Enforced:* `test_wrong_device_is_not_configured` and `test_identity` assert
that no configuration write reaches the bus.

## 6. Timing

Drivers block only in `init`, and only for the datasheet's minimum waits
(soft reset, power-mode transitions). The sample path never sleeps or polls in
a loop. Data-ready decisions belong to the caller: an interrupt, a scheduler
tick, or `bmp390_data_ready`.

*Enforced:* `test_init_timing_constraints` checks that the waits are present
and in the right place. *Not verified:* that the minimums suffice on real
parts (see [verification](VERIFICATION.md#not-yet-verified)).

## 7. Types and conversions

Only fixed-width integer types cross an API boundary. Every narrowing is
explicit. Wire bytes become signed integers only through `src/endian.h`, which
does not depend on implementation-defined unsigned-to-signed conversion.

*Enforced:* `-Wconversion -Wsign-conversion -Wcast-qual -Wcast-align -Werror`
under gcc, clang and arm-none-eabi-gcc, plus UBSan in CI.

## 8. Floating point

- The ICM-42688-P conversions are `float`, which is native on any Cortex-M4F
  or M7.
- The BMP390 compensation is `double`, because the datasheet's coefficients
  reach 2⁻⁶⁵ and single precision loses the low-order terms. On a Cortex-M7
  that is native. On a Cortex-M4F it is software floating point: about 30
  double-precision operations per sample. That cost has not been measured on
  target, but barometer rates are 200 Hz at most.
- `-Wdouble-promotion -Werror` on the library catches an accidental `double`
  in `float` code, which on an M4F is a silent software call.

## 9. Concurrency

Handles carry no locks. Use one handle per execution context, or serialise
access yourself. For UBX, call `ubx_parser_write` and `ubx_parser_next` from
the same context. A UART ISR should push bytes into a ring buffer that the
parsing task drains, not call the parser itself.

## 10. Portability

The library is ISO C11 with no extensions (`CMAKE_C_EXTENSIONS OFF`, `-Wpedantic`).
Platform code lives only in `ports/`. The SPI read flag (bit 7) is the port's
job. Device-specific framing, such as the BMP3 dummy byte, is the driver's.

## What is not claimed

- **MISRA C compliance.** The rules above overlap with MISRA C:2012 in
  intent (no dynamic memory, bounded loops, explicit conversions, no
  recursion), but no MISRA checker has been run and no deviation record
  exists. A rule-by-rule review is a prerequisite for any certifiable
  program.
- **DO-178C objectives.** None.
