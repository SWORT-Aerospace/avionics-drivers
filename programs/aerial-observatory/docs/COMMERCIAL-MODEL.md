<!-- SPDX-License-Identifier: Apache-2.0 -->
# Commercial model

> **Partly superseded on 2026-12-01 by
> [DECISION 0004](decisions/0004-existing-data-first-terrain-watch.md).**
> The commercial entry is now a bounded pilot on survey data a customer already
> holds ("SWORT Terrain Watch", provisional), before any acquisition. What that
> changes in this document:
>
> | Section below | Status |
> |---|---|
> | Candidate applications and scores | kept as the original judgement; the riverbank, coast, erosion and drainage row is now the entry, on existing data |
> | Recommended initial market (corridor vegetation, storm response add-on) | **superseded as the entry**; a possible later product |
> | Delivery models A to E and the staged path | **an existing-data pilot now comes before model A**; the order after it stands |
> | Revenue options | not yet relevant; nothing recurring is offered |
> | Unit economics | `finance/model.py` is a **historical scenario**; the current one is `finance/pilot_model.py` |
> | Customer acceptance | stands, and is made concrete in `terrain-watch/PILOT-SOW.md` |
>
> Current documents: [`terrain-watch/README.md`](terrain-watch/README.md),
> [`terrain-watch/PILOT-SOW.md`](terrain-watch/PILOT-SOW.md),
> [`../finance/README.md`](../finance/README.md).

Provisional. This is strategic judgement plus a transparent unit-economics
model, **not** validated customer demand. No customer, contract, market size or
margin is asserted. The editable model is in [`../finance/`](../finance/); every
input there is currently illustrative.

## Candidate applications, scored for an initial market

Criteria (1-5, engineering/commercial judgement, not validated):

- **Recurring**: does the need repeat (recurring revenue), or is it one-off?
- **Evidence precedent**: is there a public precedent that someone buys this?
- **Fits airborne niche**: on-demand, local, higher-resolution (vs satellite)?
- **Low measurement risk**: can we deliver a defensible measurement early?
- **Clear acceptance**: is "good" definable up front?

| Application | Recurring | Evidence precedent | Fits airborne niche | Low measurement risk | Clear acceptance | Note |
|---|---|---|---|---|---|---|
| **Utility / transport corridor monitoring** | 5 | 4 (Fugro/WPD, S6) | 4 | 4 (clearance is geometric) | 4 | recurring, precedent, definable |
| Flood / storm impact mapping | 3 | 4 (ICEYE, S7) | 3 (satellite strong here) | 2 (depth hard) | 3 | strong add-on, weak as sole entry |
| Mine / construction survey | 4 | 4 (industry norm) | 4 | 4 (volumes) | 4 | crowded, commoditised |
| Riverbank / coast / erosion / drainage | 4 | 3 | 4 | 3 | 3 | good later, slower sales |
| Research payload hosting | 2 | 3 | 5 | 3 | 3 | opportunistic, not a base |

## Recommended initial market

**Utility / transport corridor vegetation monitoring**, with **storm-response
surveys as an added service**, matching the stated business hypothesis.

Why, explicitly: it is **recurring** (a maintenance cycle, not a one-off); it has
the **clearest public precedent** that a real utility buys the service (Fugro /
WPD, S6); clearance change is a **geometric measurement** we can deliver and
defend early (lower measurement risk than flood depth); and **acceptance is
definable** up front (coverage, resolution, clearance quality). The software
foundation in `observatory/` already implements exactly this product.

### Challenge to the hypothesis

The honest competitor read is that corridor monitoring is a market **Fugro and
peers already serve at scale** with helicopters and mature products (S6). The
entry wedge is therefore **not** "a better ROAMES"; it is lower-cost, on-demand,
higher-resolution coverage of **specific** high-risk corridors and **rapid
re-survey after events** - where a large fleet product is slower or coarser. If
early customer conversations do not confirm that wedge, the evidence may favour
**mine/construction survey** (clear acceptance, routine demand) as the entry
instead; that is a decision to revisit with real customer evidence, recorded in
DECISION 0002.

## Delivery models and the staged path

| Model | Capital | Evidence needed before committing |
|---|---|---|
| A. Service via **partner aircraft** | low | a signed pilot customer + repeatable delivery |
| B. **Payload + processing package** sold to operators | medium | proven processing/analytics others will pay to run |
| C. **Owned regional UAV fleet** | high | sustained volume where owning beats buying sorties |
| D. **Combined satellite + airborne** service | medium | customers valuing wide baseline + local detail together |
| E. **Research instrument hosting** | low-medium | inbound research demand and a documented interface |

**Staged path:** **A first** (buy collection, sell the analytics product;
software already exists). Add **D** as a wide-area baseline once a satellite data
source is integrated. Move to **C** only when volume and unit economics show
owning a fleet beats paying per sortie. **B** and **E** are opportunistic. Each
step requires the evidence in its row - capital follows evidence, not ambition.

## Revenue options

- **Recurring surveys** (base): scheduled corridor re-surveys at an agreed
  cadence.
- **Reserved response capacity**: a retainer for guaranteed storm-response slots.
- **Additional event surveys**: per-event post-storm surveys.
- **Payload integration / research campaigns**: hosting customer instruments.
- **Later equipment sales or leasing**: only where owned-fleet economics justify
  it.

## Unit economics

See [`../finance/model.py`](../finance/model.py). It computes contribution per
accepted survey and break-even volume, with a weather-abort re-fly factor and
one-at-a-time sensitivity. **All inputs are illustrative placeholders today**;
the tool prints a warning to that effect. Replace them with real partner-sortie
quotes and sourced costs before any decision.

## Customer acceptance (not flight hours)

A survey is **accepted** when it meets the **agreed coverage**, **measurement
quality**, **evidence** and **delivery** terms - not because an aircraft flew.
Acceptance criteria are set per customer in the requirement (ConOps stage 1) and
checked at delivery (stage 9). Flight hours are a cost input, never the product.
