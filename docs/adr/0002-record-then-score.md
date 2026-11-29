# ADR-0002: Record then score, behind a detector interface, outside the GPL

**Status:** accepted · **Date:** 2026-11-29

## Context

The CSIA research harness wired one monitor (CSIA itself) into the flight
loop. Every script imported it, so measuring a different monitor meant
re-flying, and the harness could not be released without the proprietary
monitor. It also copied the flight loop into each of eight scripts.

ArduPilot SITL, which the harness drives, is GPLv3.

## Decision

1. **Record, then score.** A flight writes every layer to a record; detectors
   are run over records afterwards. For a passive monitor this is exactly
   equivalent to running in the loop, because the monitor never commands
   the vehicle.
2. **One detector interface.** `name`, `reset()`, `update(tick) ->
   Assessment(verdict, applicable)`. Built-ins and third-party monitors
   are loaded the same way.
3. **Applicability is part of the interface,** not inferred by the scorer,
   because only the detector knows whether its test had evidence.
4. **The GPL boundary is the process boundary.** The harness launches a
   binary the user supplies and talks MAVLink to it. It contains no
   ArduPilot code and uses only public parameter names. CI may build
   ArduPilot to test against it, but no workflow publishes the binary.
5. **The core is standard library only.** pymavlink is needed only to fly.

## Consequences

- One campaign scores any number of detectors, including ones written later.
  Campaigns are expensive and scoring is cheap.
- An active monitor (one that commands the vehicle, for example a failsafe
  that lands it) cannot be evaluated by replay. It would need an in-loop
  mode, which is out of scope here.
- Records are about 465 bytes per tick at 10 Hz (measured): about 0.56 MB
  per two-minute flight, and 20 MB for the 36-cell coverage map. That is
  acceptable, and they compress well.
- Releasing the harness under Apache-2.0 carries no GPL obligation, as long
  as no bundle ever includes an ArduPilot binary.
