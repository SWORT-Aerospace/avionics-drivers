<!-- SPDX-License-Identifier: Apache-2.0 -->
# Working with SWORT Aerospace

The kit in this repository is open source under Apache-2.0 and free to use.
This page is for people who would rather have the work done for them, or who
need a written result with their vehicle's name on it.

> **Read this first.** These are new offers. Every sample linked below is
> SWORT's own run in simulation, not customer work. Nothing here is a
> certification, an airworthiness statement, or a claim about behaviour in
> real interference. No price list is published: each engagement is scoped and
> quoted in writing before any work starts.

## What you can ask for

| Offer | You send | You get | Status today |
|---|---|---|---|
| **1. Configuration assessment** | your ArduCopter parameter file and firmware version | a graded scorecard for your configuration, the raw flight records, and a short written reading of each failure | Can be delivered now, in simulation. Demonstrated on stock ArduCopter 4.7.3 and 4.6.3 |
| **2. Before and after study** | the same, plus the change you are considering (a second receiver, a failsafe setting, a firmware update) | a comparison report: grade and worst displacement per scenario, before and after, with the limits stated | Can be delivered now, in simulation. Demonstrated: [sample](commercial/SAMPLE-ASSESSMENT.md) |
| **3. Custom scenario pack** | the faults that matter for your mission | a versioned suite you can re-run yourself, with pass and fail limits agreed in writing first | By arrangement. The suite format exists; no custom pack has been built yet |
| **4. Hardware bench run** | a flight controller on a bench | the same scenarios replayed on the wire into real hardware, no radio transmission | **Not available.** The interposer is designed, not built. See the [validation plan](harness/HARDWARE-BENCH-VALIDATION.md) |
| **5. Terrain Watch pilot** | three existing terrain surveys of one site | a reviewed history of measured ground change near your assets, with detection limits | Draft scope only: [statement of work](../programs/aerial-observatory/docs/terrain-watch/PILOT-SOW.md). Runs on real public data; no customer pilot has been run |

Offers 1 to 4 belong to the resilience kit. Offer 5 belongs to the separate
observation program. They share no code and neither is evidence for the other.

## What a result looks like

- **A scorecard:** [stock ArduCopter 4.7.3, grade D](../results/standard-v1/arducopter-4.7.3-sitl/). One page, one letter, eight scenarios, every flight record attached so anyone can re-score it.
- **A before and after study:** [second receiver with lane affinity](commercial/SAMPLE-ASSESSMENT.md). The grade went from D to A when the fault reached one receiver and stayed at D when it reached both. The report says both.
- **A replay you can watch:** the [Ground Station](../groundstation/) plays any recorded flight in a browser.

Three properties are the same in every deliverable:

1. **Re-scorable.** You receive the raw records and the suite hash. The grade
   can be recomputed by you or by a third party with the open tool.
2. **Withheld when it should be.** If a run is incomplete or inconsistent, the
   grade is withheld with the reasons. A withheld grade is not sold as a pass.
3. **Limits written beside the result.** A grade earned with a fault on one of
   two receivers says so. A comparison across two firmware builds says so.

## How an engagement runs

| Step | What happens | Who |
|---|---|---|
| 1. First contact | you describe the vehicle and the question, with no sensitive detail | you |
| 2. Scoping call | we agree the question, the configurations to fly and what "done" means | both |
| 3. Written scope and quote | fixed scope, fixed deliverables, price in writing | SWORT |
| 4. Intake | you send parameter files; we confirm what was received, with checksums | both |
| 5. Run | the suite is flown; records are kept | SWORT |
| 6. Report and walkthrough | scorecard or comparison report, records, and a call to go through it | both |
| 7. One correction round | questions and corrections on the report | both |

## What we will not say

- That a vehicle is safe, certified or resistant to spoofing or jamming.
- That a simulated grade predicts behaviour in real interference. The fault
  models are ArduPilot's own; real interference is richer.
- That a second receiver protects against a jammer or spoofer near the
  aircraft. In the sample study that case graded D.
- Anything about PX4 or fixed-wing vehicles. The harness supports ArduCopter.

## Questions buyers ask

**Is my data kept private?** Parameter files and results stay out of this
public repository unless you ask for them to be published. Terms are part of
the written scope.

**Can I just run it myself?** Yes. That is the point of the open kit. Start
with the [README](../README.md). Pay for an engagement when you want the run,
the reading and the report done for you.

**Do you fix what you find?** Engineering help to close a gap is available by
arrangement, and any fix is graded with the same suite, before and after.
SWORT's CSIA trust layer is a separate product. It is not part of this kit and
has not been graded by it.

**Is this a certification?** No. It is a repeatable comparative measurement.

**Government buyers.** Registration details are on the
[organization profile](https://github.com/SWORT-Aerospace). Registration does
not imply endorsement, a contract award or certification.

## Contact

- Email **contact@swort.net** with `RESILIENCE KIT` or `TERRAIN WATCH` in the
  subject.
- Or open an [assessment request](https://github.com/SWORT-Aerospace/avionics-drivers/issues/new?template=assessment-request.yml).
  Issues are public: describe the vehicle class and the question only.

Do not include export-controlled, program-sensitive or personal detail in a
first message. SWORT will arrange an appropriate channel.
