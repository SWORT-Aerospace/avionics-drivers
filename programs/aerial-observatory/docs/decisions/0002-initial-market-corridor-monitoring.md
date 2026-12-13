<!-- SPDX-License-Identifier: Apache-2.0 -->
# DECISION 0002 - Initial market is corridor monitoring, storm response as add-on

- **Status:** **superseded as the entry market** by DECISION 0004 (2026-12-01); kept for the record. Corridor clearance remains a possible later product.
- **Original status:** accepted (strategic judgement; **not** validated customer demand)
- **Date:** 2026-12-01
- **Context:** five candidate applications were scored against explicit criteria
  (recurring, evidence precedent, fits the airborne niche, low measurement risk,
  clear acceptance). See COMMERCIAL-MODEL.

## Decision

Enter with **utility / transport corridor vegetation-clearance monitoring**, and
offer **storm-response surveys** as an added service. Build the software product
for this first (done: `observatory/` implements corridor-clearance change).

## Why

Corridor monitoring is recurring, has the clearest public precedent that a real
utility buys it (Fugro/WPD, source S6), rests on a geometric measurement we can
deliver and defend early, and has definable acceptance criteria. Flood/storm
mapping (ICEYE, S7) is a strong add-on but weak as a sole entry because satellite
constellations serve the wide-area persistent case and flood depth is a harder
measurement.

## Consequences / review condition

- The wedge is **not** "a better ROAMES"; it is lower-cost, on-demand, higher-
  resolution coverage of specific high-risk corridors and rapid post-event
  re-survey.
- **Revisit trigger:** if early customer conversations do not confirm that wedge,
  re-evaluate **mine/construction survey** as the entry market and supersede this
  decision with a new ADR citing the customer evidence.

## Alternatives rejected (for now)

- **Flood mapping as sole entry:** satellite-served, higher measurement risk.
- **Mine/construction as entry:** viable and low-risk, but crowded; held as the
  fallback if the corridor wedge is not confirmed.
