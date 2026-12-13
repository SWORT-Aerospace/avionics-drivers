<!-- SPDX-License-Identifier: Apache-2.0 -->
# DECISION 0003 - Partner-operated acquisition first; capital follows evidence

- **Status:** **deferred** by DECISION 0004 (2026-12-01): the first offer involves no acquisition at all. This record still gives the preferred order if acquisition is added later (buy before owning).
- **Original status:** accepted
- **Date:** 2026-12-01
- **Context:** the trade study compared a small survey UAV, a medium fixed-wing
  UAV, partner-operated crewed aircraft, a high-altitude persistent UAV, and
  satellite data. See HARDWARE-TRADE-STUDY.

## Decision

At launch, **buy collection from partner-operated crewed survey aircraft** and
use **small UAVs** for targeted high-resolution and storm-response spot checks.
Treat **satellite** data as a bought wide-area complement, not a platform we
operate. Defer an **owned UAV fleet** until volume and unit economics justify the
capital, and treat a **high-altitude persistent UAV** and a **UAV-class SAR** as
research options only.

## Why

Partner sorties have the lowest capital and the highest coverage/quality
certainty, so they de-risk the service while the product and customer are
unproven. The software product does not depend on owning the aircraft. UAVSAR
(S3) shows that a capable SAR needs an aircraft, power and mass well beyond a
small/medium UAV, so a SAR payload is not a day-one choice.

## Consequences

- Early economics depend on partner-sortie cost and weather-abort rate (finance
  model inputs, currently illustrative).
- The owned-fleet step is explicitly evidence-gated (Roadmap Phase 4): it needs
  sustained volume where owning beats buying.
- Repeat-pass precision (PLAT-1) becomes the key technical unknown if a SAR or
  interferometric product is ever pursued, linking back to SWORT's
  navigation-resilience work.

## Alternatives rejected (for now)

- **Owned UAV fleet from day one:** high, uncertain capital against unproven
  demand.
- **High-altitude persistent UAV:** highest cost/complexity, research-only fit.
