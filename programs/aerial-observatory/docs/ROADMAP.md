<!-- SPDX-License-Identifier: Apache-2.0 -->
# Roadmap

Provisional. Each phase has a **measurable exit criterion**; a phase is not
done because work happened, only when its criterion is met. Capital and
significant time follow evidence (DECISION 0004, investment gates).

The roadmap was reordered on 2026-12-01 by DECISION 0004: the first steps now
use survey data a customer already holds, and every acquisition step moved
later. The earlier ordering is kept at the end for the record.

## Phase 0 - Software and concept foundation (met)
- **Delivered:** scalar observation-data demo, illustrative finance model,
  ConOps, trade study, requirements matrix, research register.
- **Exit criterion (MET):** `obs demo` runs on simulated fixtures, tests pass,
  documents label proposed versus verified.

## Phase 1 - Terrain Watch demonstration on real data (met, with stated limits)
- **Delivered:** an executable comparison pipeline with two named backends, a
  pre-registered acceptance matrix, a real public two-date example with pinned
  provenance, a review page and exports.
- **Exit criterion (MET):** the pipeline completes on real data with full
  provenance and residuals on independent checkpoints; the acceptance matrix
  is published with every miss recorded (16 of 18 met).
- **Not met and carried forward:** a real point-cloud pair; three real dates;
  comparison with surveyed reference points; a timed human review.

## Phase 1b - Adaptive-observation demonstrator in simulation (met; primary hypothesis not supported)
- **Delivered (2026-12-13):** typed interfaces, pod emulator, bounded planner,
  independent constraint checker, truth-separated evaluation harness, nine
  synthetic and four replay scenario families, a protocol frozen before
  evaluation, comparative results, a replay console.
- **Exit criterion (MET):** four configurations compared on held-out seeds
  under matched budgets, with negative results published.
- **Outcome:** the integrated configuration verified fewer tiles than adaptive
  observation alone and accepted fewer wrong ones; no configuration caught
  confidently wrong data. See `adaptive-observatory/RESULTS.md`.
- **Also recorded:** a held-out check on the Terrain Watch real example
  failed (`terrain-watch/VALIDATION.md`, section 5). Phase 1's "residuals on
  independent checkpoints" were validation evidence, not held-out evidence.
- **Next gates, none started:** (1) replay on an operator's real rejected-data
  logs; (2) a new protocol version testing a less eager contingency rule and
  an overlap-based check for constant bias, on new evaluation seeds; (3)
  bench pod; (4) hardware in the loop; (5) shadow carriage. Each needs its own
  exit criterion before work starts.

## Phase 1c - Follow-up experiments (met, 2026-12-13)
- **Delivered:** adaptive-observation protocol version 2 (corroborated return
  rule, ground-control check), frozen before its evaluation seeds and run
  once; a no-change test of the point-cloud backend on real public lidar.
- **Outcome:** both changes did what they were built for; the integrated
  design still does not beat adaptive observation alone on verified coverage.
  The no-change test raised 116 false candidates and its held-out check passed
  (4.28% against 5%).
- **Still open:** a real repeat point-cloud pair with real change; the
  false-alarm loss in the adaptive experiment; control points are assumed.

## Phase 2 - Real point clouds and a timed review
- **Deliver:** one real multi-date ground point-cloud dataset (a prospect's
  sample or an open dataset) through the `m3c2` backend, reviewed by a person
  with the time logged.
- **Exit criterion:** the run completes with residuals on independent
  checkpoints; a named reviewer marks every listed candidate; reviewer minutes
  per candidate and total specialist hours are recorded from a log. If the
  clouds are horizontally misaligned, point-cloud co-registration is
  implemented and accepted only when independent checkpoints improve.

## Phase 3 - Design-partner conversations and sample checks
- **Deliver:** outreach from the pack in `terrain-watch/outreach/`, sent by a
  person; discovery conversations; free sample-data checks.
- **Exit criterion (gate G1 and G2):** at least 5 conversations recorded in the
  tracking sheet, at least 2 sample datasets received, and at least 1 sample
  check answered "proceed" with a detection limit the prospect calls useful.
- **Stop condition:** 20 qualified contacts and no sample dataset.

## Phase 4 - First paid pilot
- **Deliver:** one pilot under the statement of work, with counsel-reviewed
  terms.
- **Exit criterion (gate G3):** the pilot is accepted; logged specialist hours
  are at or under 12; the customer's reviewer time and review decisions are
  recorded; the closing questions in the statement of work are answered.

## Phase 5 - Repeatability
- **Deliver:** a second and third pilot, with a revised price if the first
  shows one is needed.
- **Exit criterion (gate G4):** three accepted pilots, mean logged specialist
  hours at or under 8, and at least one customer asks to repeat. A new decision
  record states the measured figures and what, if anything, to invest in.

## Phase 6 - Acquisition, only if customers ask for it
- **Deliver:** a partner-flown collection to a plan, processed through the same
  pipeline (DECISION 0003 order: buy before owning).
- **Exit criterion:** a priced partner sortie yields a delivered product that
  meets agreed acceptance, and the acquisition inputs of the historical finance
  model are replaced with real quotes.

## Phase 7 - Own versus buy; research payloads
- **Deliver:** a documented decision on owned aircraft versus partner sorties,
  from real volume and cost; evaluation of research payloads including a
  UAV-class radar.
- **Exit criterion:** a decision record with the volume and cost evidence.

## Backlog (not scheduled)
- Per-point precision for point clouds (M3C2-EP or precision maps).
- Kalman-filter time series for sites with many epochs.
- Satellite displacement or disturbance products shown as context beside a
  site, with their masks.
- Corridor vegetation clearance as a second product.
- Motion compensation and precise repeat flight lines: relevant only if this
  program ever operates a sensor.

## Explicitly not claimed
Flight readiness, certification, customer demand, customer validation,
investment readiness, or any NASA affiliation, endorsement or licence. These
are not roadmap items; they are claims this program does not make until
evidence exists.

## Earlier ordering, superseded on 2026-12-01
Phase 1 real corridor dataset; Phase 2 partner-operated acquisition; Phase 3
paid pilot of recurring corridor surveys plus one storm-response survey;
Phase 4 own versus buy; Phase 5 research payloads and radar.
