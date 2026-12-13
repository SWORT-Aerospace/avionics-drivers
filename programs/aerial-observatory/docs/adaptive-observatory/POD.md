<!-- SPDX-License-Identifier: Apache-2.0 -->
# Science module ("pod"): interface-level architecture

> **Proposed. Nothing here is built, bought or measured.** "CubeSat-inspired"
> describes the modular, removable form and the habit of explicit budgets. It
> does not mean orbital, radiation-tolerant or space-qualified, and none of
> this is. Every number is a placeholder until a part is selected and
> measured.

## 1. What the pod is

A removable module that carries one instrument, judges what it collected, and
asks for follow-up observations. It is not a flight controller and has no
authority over the aircraft. The software emulator in `adaptiveobs/pod.py`
implements the behaviour; this document describes the hardware interfaces a
real one would need.

## 2. Interfaces

| Interface | Direction | Content | Proposed form | Open point |
|---|---|---|---|---|
| Power in | aircraft to pod | one regulated rail, current limited by the aircraft | TBD voltage, fused, pod cannot back-feed | budget not measured |
| Time | aircraft or own receiver to pod | pulse per second plus time of day | hardware pulse line and serial message | holdover requirement TBD |
| Navigation state | aircraft to pod, read only | position, attitude, estimator health, `NavigationQuality` fields | MAVLink stream on a serial or Ethernet link, receive only on the pod side | which estimator messages the target autopilot exposes |
| Observation request | pod to mission coordinator | `ObservationRequest` | message over the same link to a companion process, never directly to the autopilot | where the coordinator runs |
| Decision | coordinator to pod | `ConstraintDecision` | same link | |
| Records | pod to storage and ground | `MeasurementRecord`, health | removable storage; summary telemetry | downlink budget TBD |
| Instrument | pod internal | raw samples, instrument status | instrument specific | no instrument selected |
| Mechanical | airframe to pod | mount, vibration isolation, field of view | TBD rail or plate | no airframe selected |
| Inhibit | aircraft to pod | one discrete line that disables active emission and requests | hardware line, fail-safe to inhibited | |

Rules the interfaces enforce:

1. The pod has no transmit path to the autopilot's command inputs.
2. A request is data. Only the constraint checker, running outside the pod,
   can turn one into something the flight side acts on.
3. The pod must keep working with the request path removed (fixed-plan mode).
4. Loss of time or navigation input makes records invalid by flag; it never
   makes the pod guess.

## 3. Software framework trade

Sources and how far they were read are in `../RESEARCH-SOURCES.md`, part 3.
Only repository READMEs were readable in this session, so this trade rests on
what the projects say about themselves there.

| | Plain process and typed messages (current) | F Prime | cFS |
|---|---|---|---|
| What it is | Python packages exchanging validated records | component framework with modelling and code generation, C++ | flight software framework: executive, OS and platform abstraction layers, apps |
| Stated scope | this demonstrator | "small-scale spaceflight systems such as CubeSats, SmallSats, and instruments" | "flagship spacecraft, human spacecraft, cubesats, and Raspberry Pi" |
| Licence | Apache-2.0 | Apache-2.0 | Apache-2.0 (open bundle) |
| Fit to a single-instrument pod | enough for simulation and bench | close: component and port model matches the interface list above | heavier: a software bus and app suite for a whole spacecraft |
| Caveat stated by the project | none | none read | the open bundle "has not been fully verified", "should not be flown as is" |
| Cost to adopt now | none | new toolchain, C++ rewrite of pod logic | larger again |
| Evidence we have on our hardware | none | none | none |

**Decision for this milestone: stay with the plain typed-message
implementation.** There is no hardware to run a framework on, and the
experiment did not need one. **Proposed, to revisit at the bench gate:** F
Prime for the pod processor if a C++ embedded target is chosen, because its
component and port model maps directly onto the interface table. This is a
proposal from documentation, not from a build. Neither framework confers
flight qualification on anything built with it.

## 4. Budget

[`pod_budget.csv`](pod_budget.csv) is an editable template. Every row is
marked `TBD` or `placeholder`; totals are deliberately not computed, because a
sum of placeholders would look like an estimate. The first bench task is to
replace placeholders with measured values for one candidate instrument and
one processor.

## 5. Gates before any hardware claim

| Gate | Evidence required | State |
|---|---|---|
| Bench | pod software on the target processor, instrument on a bench, measured power, mass, time-stamp error and decision latency | not started |
| Hardware in the loop | pod and constraint checker against SITL with real message links; fault injection on the links | not started |
| Shadow flight | pod carried on a crewed or already-approved uncrewed flight, requests logged and **not acted on** | not started; needs an operator and an approval this program does not hold |
| Acting on requests in flight | a safety case, an operator, regulatory approval | out of scope |
