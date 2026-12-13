<!-- SPDX-License-Identifier: Apache-2.0 -->
# Roadmap

Provisional. Each phase has a **measurable exit criterion**; a phase is not
"done" because work happened, only when its criterion is met. Phases gate on
evidence, so capital follows evidence (see COMMERCIAL-MODEL, DECISION 0003).

## Phase 0 - Software + concept foundation  *(this change)*
- **Deliver:** observation-data demo (import, validate, compare, change records),
  editable finance model, ConOps, trade study, requirements matrix, research
  source register.
- **Exit criterion (MET):** `obs demo` runs end-to-end on simulated fixtures,
  `pytest` green for the observatory package, and every document labels proposed
  vs verified honestly. No flight or customer is claimed.

## Phase 1 - Real data, one product
- **Deliver:** ingest a real (customer or open) corridor dataset through the same
  pipeline; compare against a real baseline; produce a reviewed change product.
- **Exit criterion:** one real baseline/follow-up pair produces change records a
  domain reviewer accepts, with stated coordinate reference and vertical datum,
  and a documented measurement uncertainty from a surveyed reference (MEAS-1).

## Phase 2 - Partner-operated acquisition
- **Deliver:** a collection flown by a partner crewed aircraft to a plan, through
  the full ConOps (readiness, QC, processing, review, delivery).
- **Exit criterion:** a priced partner sortie yields a delivered product meeting
  agreed acceptance; the finance model's acquisition and weather-abort inputs are
  replaced with real quotes/observations (not illustrative).

## Phase 3 - Pilot customer
- **Deliver:** a paid pilot: recurring corridor surveys plus one storm-response
  survey.
- **Exit criterion:** a customer accepts >= 3 consecutive deliveries against
  written acceptance criteria, and provides field feedback linked to change
  records; contribution per survey computed from real costs is positive.

## Phase 4 - Own vs buy decision
- **Deliver:** a decision on an owned medium fixed-wing UAV vs continued partner
  sorties, from Phase 3 volume and economics.
- **Exit criterion:** a documented decision (new ADR) with the volume/cost
  evidence that owning beats buying, or the explicit decision to keep buying.

## Phase 5 - Research payloads / SAR
- **Deliver:** evaluate a UAV-class SAR (research) and the repeat-pass precision
  it needs, reusing SWORT's navigation-resilience/flight-precision work (PLAT-1).
- **Exit criterion:** a measured repeat-line tube on the chosen platform, and a
  go/no-go on a SAR payload based on it.

## Explicitly deferred
- Any claim of flight readiness, certification, customer demand or NASA
  affiliation. These are not roadmap items; they are claims this program does not
  make until evidence exists.
