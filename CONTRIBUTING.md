# Contributing

## Before you open a pull request

```sh
cmake -S . -B build -G Ninja && cmake --build build && ctest --test-dir build --output-on-failure
cmake -S . -B build-asan -G Ninja -DCMAKE_C_COMPILER=clang -DSWORT_SANITIZE=ON && cmake --build build-asan && ctest --test-dir build-asan
python3 -m venv .venv && .venv/bin/pip install -e "harness[dev]" && .venv/bin/pytest harness
```

Every new source file starts with an SPDX header
(`SPDX-License-Identifier: Apache-2.0`); CI fails without one.

CI runs these plus valgrind, the fuzzers, cppcheck, both Cortex-M cross
builds with the symbol gate, and the generated-file check. A red CI is not
reviewed.

## Adding a driver

A new driver is accepted when every item below is true. The checklist is the
standard; it is what makes each driver as trustworthy as the existing ones.

- [ ] `docs/devices/<PART>.md` names the source document (title and document
      number) and tabulates every register, bit field and scale factor the
      driver uses.
- [ ] Init reads the identity register right after reset and writes no
      configuration to a device it has not identified. A test proves it.
- [ ] A test pins the full init write sequence byte for byte against the
      fake register device (`tests/fake_regbus.h`).
- [ ] A test injects a bus failure at every bus operation of init and
      expects `SWORT_E_BUS` and an unusable handle.
- [ ] Every "no data" or "skipped" marker the device defines is reported as
      invalid and never converted to a number. A test proves it.
- [ ] Conversions to SI units are tested against values derived by hand from
      the datasheet.
- [ ] If the driver parses a stream (a FIFO or a protocol), it has a libFuzzer
      target in `tests/fuzz/` and a CI job runs it.
- [ ] No allocation, no static mutable state, no `assert`. The symbol gate
      passes on both Cortex-M targets.
- [ ] `docs/VERIFICATION.md` gains rows for what is verified and an entry
      under "Not yet verified" for anything hardware-dependent.
- [ ] `CHANGELOG.md` has an entry.

## Adding a detector or a fault kind to the harness

A detector is accepted when:

- [ ] it is causal: it uses only the current tick and earlier ones;
- [ ] it reports `applicable` honestly, even when its verdict says HEALTHY;
- [ ] a synthetic-flight test in `harness/tests/` shows what it sees and
      what it is blind to;
- [ ] its blind spot is stated in its docstring and in the README's
      detector table.

For a fault kind, follow [Adding a fault kind](docs/harness/HARNESS.md#adding-a-fault-kind).
A parameter name must cite the ArduPilot source file it comes from.

Results from the protocol double are never presented as measurements. Only
records from a real SITL binary are, and they carry the binary's SHA-256.

## Changing a register sequence

If a change alters an init write sequence, the pull request says which
datasheet section requires the change, and the pinned sequence in the test is
updated in the same commit. A sequence change with no datasheet reference is
not merged.

## Generated files

`tests/bmp390_vectors.h`, `tests/data/sample.ubx` and
`tests/data/sample.jsonl` are generated. Change the generator, regenerate,
and commit both; CI fails if they drift.

## Controlled information

This is a public repository. Do not commit export-controlled technical data,
CUI, program-specific configurations or customer identifiers. See the
[organization security policy](https://github.com/SWORT-Aerospace/.github/blob/main/SECURITY.md).
