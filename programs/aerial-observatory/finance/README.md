<!-- SPDX-License-Identifier: Apache-2.0 -->
# Finance models

Two scenarios live here. Neither contains a quote, a signed price or an
observed customer outcome.

| Scenario | File | Status |
|---|---|---|
| **Existing-data pilot** (Terrain Watch) | [`pilot_model.py`](pilot_model.py), [`pilot_assumptions.csv`](pilot_assumptions.csv) | **current** |
| Service with acquisition (per accepted survey) | [`model.py`](model.py), [`assumptions.csv`](assumptions.csv) | **historical**, kept unchanged; superseded as the first step by DECISION 0004 |

```sh
python finance/pilot_model.py
python finance/pilot_model.py --json /tmp/pilot.json
python finance/model.py            # the historical scenario
```

## Existing-data pilot scenario

One bounded pilot on survey data the customer already holds. No aircraft, no
acquisition, no sensor hardware. Inputs are labelled `hypothesis` (a planning
figure fixed for this milestone, not validated with any customer), `measured`
(none yet) or `illustrative` (a placeholder).

### Base case (planning figures)

| Line | USD |
|---|---|
| Price per pilot | 1,500 |
| Specialist labour, 8 hours at 75 | 600 |
| Compute and storage | 50 |
| Customer support | 100 |
| The one included correction round | 150 |
| **Direct cost** | **900** |
| **Contribution** | **600 (40%)** |

### Downside fixed for this milestone

12 additional specialist hours: direct cost **1,800**, contribution **-300**, a
loss of USD 300 on the pilot. Contribution reaches zero at 8 additional hours,
that is 16 hours in total.

### Sensitivities (output of the model, 2026-12-01)

| What moves | Result |
|---|---|
| Total specialist hours 6, 8, 10, 12, 16, 20 | contribution 750, 600, 450, 300, 0, -300 |
| Extra correction rounds beyond the included one: 0, 1, 2, 3 (2 hours each, illustrative) | contribution 600, 450, 300, 150 |
| Unpaid sample checks per paid pilot: 1, 2, 3, 5 (1.5 hours each, illustrative) | loaded contribution 488, 375, 262, 38 |
| Outreach hours per paid pilot: 0, 4, 6, 8, 16 (with 3 sample checks) | loaded contribution 262, -38, -188, -338, -938 |
| Full-refund rate 0%, 10%, 25%, 40% | expected contribution 600, 450, 225, 0 |
| Labour by a contractor | cash out 900, cash contribution 600 |
| Labour by the founder | cash out 300, cash contribution 1,200, **which is 8 unpaid hours and not profit**; economic contribution unchanged at 600 |
| Deposit 0%, 50%, 100% | cash paid out before final payment (contractor) 900, 150, 0, for about 30 days |
| One-time development of 120 hours (illustrative) | 9,000; recovered after 15 pilots at the direct contribution; **never** at the loaded contribution with the placeholder outreach and overhead figures |

### What the scenario says

- **The direct margin is real only if the hours hold.** Eight hours is a plan.
  No review has been timed, and the downside is one bad dataset away.
- **Counting the unpaid work, a USD 1,500 pilot does not pay for itself** under
  the placeholder figures: three sample checks and six hours of outreach per
  paid pilot take the contribution from 600 to -188. The pilot is a way to buy
  evidence, not a business. That is an acceptable reason to run a few of them
  and not a reason to scale them.
- **What would change that:** fewer than about 3.5 outreach hours per paid
  pilot, a higher price once value is shown, or repeat work from the same
  customer, which carries no acquisition cost and no sample check.

### Rules that prevent double counting

- The rework allowance **is** the one included correction round. Extra rounds
  add hours; the included round never does.
- Support and rework are money allowances. Planned specialist time is priced in
  one line only.
- Sample checks and outreach appear only in the separate loaded view.
- Founder labour is shown as a cash view and an economic view. The cash view is
  not profit.
- One-time development is never spread into the direct cost of a pilot.

### Cash savings versus capacity released

The model computes **nothing** about the customer's gain. If a customer's
engineer spends fewer hours comparing surveys, that is capacity released. It is
cash saved only if the customer actually pays less for something: a
subcontractor invoice, overtime, a site visit that did not happen. No customer
baseline has been measured, so the model reports both as unknown, and pilot
acceptance is not treated as proof of either. The closing table in the
statement of work is where a real figure would first be recorded.

### Investment gates

In DECISION 0004. In short: spend no money until sample data arrives from real
prospects; build what the samples show is missing; offer a paid pilot only
after a sample check passes; and consider tooling, contractors or a recurring
offer only after three accepted pilots with logged hours.

## Historical scenario: service with acquisition

`model.py` computes the contribution per accepted survey and the break-even
volume for a service that pays for its own data collection, with a
weather-abort re-fly factor and one-at-a-time sensitivity. Every input in
`assumptions.csv` is illustrative and the tool prints a warning saying so. It
is preserved as written because it describes a later stage (ROADMAP Phase 6),
not the current one. Its fixed-cost lines (staff, sales, insurance) are **not**
carried into the pilot scenario and must not be added to it.

## What neither model does

Invent customers, contracts, market size, win rates or margins, or reuse any
earlier multimillion-dollar figure as if it were established.
