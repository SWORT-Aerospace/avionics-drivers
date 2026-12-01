<!-- SPDX-License-Identifier: Apache-2.0 -->
# DECISION 0004 - Enter with existing customer data: Terrain Watch before any acquisition

- **Status:** accepted (strategic judgement; **not** validated customer demand)
- **Date:** 2026-12-01
- **Supersedes in part:** DECISION 0002 (initial market) and DECISION 0003
  (partner-operated acquisition first). See "What this supersedes".
- **Context:** the program had a concept, a scalar demo on simulated values and
  an illustrative finance model whose largest inputs were acquisition cost and
  weather aborts. It had no measurement workflow a customer could put data
  through, no real-data result and no customer conversation.

## Decision

1. The long-term program keeps the provisional name **SWORT Aerial
   Observatory**.
2. The first offer is **SWORT Terrain Watch** (provisional): *turn existing
   repeat terrain surveys into a reviewed history of changes near customer
   assets, with measurement limitations and evidence their engineers can
   inspect.*
3. The first buyer to approach is a **surveying, civil or geotechnical firm
   that already holds repeat survey datasets**.
4. The first change category is **exposed-ground erosion and deposition near
   infrastructure**.
5. The first commercial step is **one bounded pilot on existing data**, at a
   price hypothesis of USD 1,500, preceded by a free sample-data check.

## Why

- **It removes the largest unknowns from the first sale.** No aircraft, no
  sensor, no weather, no flight permissions and no partner sortie cost. What is
  left to prove is whether the analysis is useful, which is the part SWORT
  would have to prove in any version of the business.
- **It can be shown working now.** The pipeline runs on real public data and
  on a pre-registered synthetic acceptance matrix (16 of 18 cases met, two
  misses recorded). The corridor-clearance idea had only a scalar demo.
- **The measurement is defensible with established methods.** M3C2 and
  elevation differencing are published, widely used methods. The contribution
  is the discipline around them: explicit stable areas, independent
  checkpoints, a stated detection limit, and never reporting missing data as
  no change.
- **It is cheap to be wrong.** One pilot costs days, not capital.

## What this decision does not claim

- That any firm wants this. No outreach has been sent.
- That engineers cannot do this work themselves. Many do, with the same
  methods. The pilot tests whether doing it this way is worth their time.
- That USD 1,500 is the right price or that 8 specialist hours is enough.
  Both are hypotheses; no review has been timed.
- That the first buyer type, the change category or any geography is correct.

## What this supersedes

| Earlier position | Now |
|---|---|
| 0002: enter with utility and transport corridor vegetation-clearance monitoring; storm response as an add-on | **Superseded as the entry.** Corridor clearance remains a possible later product. The entry is erosion and deposition on existing surveys |
| 0002: the scalar corridor demo "implements exactly this product" | **Superseded.** The scalar demo is a legacy example; it measures nothing |
| 0003: at launch, buy collection from partner-operated crewed aircraft, with small UAVs for spot checks | **Deferred.** No acquisition of any kind in the first offer. 0003 still describes the preferred order if acquisition is ever added: buy before owning |
| COMMERCIAL-MODEL: delivery model A (service via partner aircraft) first | **Superseded as the first step** by an existing-data pilot, which sits before model A |
| Finance model: contribution per accepted survey with acquisition and weather-abort inputs | **Kept as a historical scenario.** The current scenario is `finance/pilot_model.py` |

Unchanged: DECISION 0001 (separate, self-contained program directory); the
position that satellite data is a bought complement and never a platform SWORT
operates; and every statement that there is no aircraft, flight result,
certification or customer.

## Do not begin with

Aircraft or sensor hardware; a NASA patent licence (none is claimed to be
required or held); universal monitoring; failure prediction; unlimited
subscriptions; autonomous maintenance decisions.

## Investment gates

Money and significant time follow evidence, in this order. Each gate names what
must be observed, not what is hoped.

| Gate | Evidence required | Then, and only then |
|---|---|---|
| G0 (now) | Demonstration runs on real public data; validation record published | Spend founder time on outreach. Spend no money |
| G1 | At least 5 discovery conversations held, and at least 2 firms have sent sample data | Build what the samples show is missing first (most likely point-cloud co-registration) |
| G2 | One sample check returns "proceed" on real customer point clouds or grids, with a detection limit the customer says is useful | Offer the paid pilot to that customer |
| G3 | One paid pilot accepted, with logged specialist hours at or under 12 and the customer's reviewer time recorded | Offer a second and third pilot; revisit the price |
| G4 | Three paid pilots accepted, mean logged specialist hours at or under 8, and at least one customer asks to repeat | Consider paid tooling, a contractor, or a recurring offer. Write a new decision record with the measured figures |

## Stop or re-scope conditions

- 20 qualified contacts and no sample dataset: the buyer profile or the offer
  is wrong. Stop outreach and revisit this decision.
- Two sample checks in a row fail for the same reason: fix that reason before
  any further outreach.
- The first two pilots each take more than 16 specialist hours: at USD 1,500
  the contribution is zero or negative (see `finance/pilot_model.py`).
  Re-price, re-scope or stop.
- A customer's reviewer rejects most candidates: the detection limit or the
  stable-area approach is not good enough for that data. Do not sell another
  pilot until understood.

## Alternatives rejected for now

- **Keep corridor clearance as the entry.** Needs classified vegetation and
  conductor geometry, or new acquisition; nothing executable existed beyond
  the scalar demo.
- **Start with a partner sortie.** Adds cost and weather risk before the
  analysis has been shown to be worth buying.
- **Build a monitoring platform or subscription first.** No evidence anyone
  wants one result, let alone a stream of them.
- **Kalman-filter time series (Winiwarter et al., 2023).** Suited to hundreds
  of epochs from a fixed scanner; a pilot has three. Recorded as a possible
  later method.
