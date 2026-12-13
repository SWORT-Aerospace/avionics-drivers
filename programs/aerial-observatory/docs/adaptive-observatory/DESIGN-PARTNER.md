<!-- SPDX-License-Identifier: Apache-2.0 -->
# Design-partner research offer

> Draft for internal review. **Nothing has been sent, submitted or agreed.**
> There is no customer, no price anyone has accepted and no partner.

## What is being offered

Not a product. A short, unpaid or cost-shared research exchange with one
organisation that already flies repeat surveys, to answer a question we cannot
answer from simulation:

**When a survey line comes back unusable, what does it cost you, how often
does it happen, and would knowing before landing have changed anything?**

## What we can show a partner today

| Item | Status |
|---|---|
| A simulated survey in which four collection strategies are compared against withheld truth | working; reproducible from the repository |
| A result in which our own preferred design did not win | published in RESULTS.md |
| A replay page showing each decision and the evidence behind it | working; simulated data |
| Typed interface definitions for navigation quality, observation quality and requests | working |
| A pod | **does not exist**; interface document only |
| Any flight, any hardware test, any real instrument data | **none** |

## What we would ask of a partner

1. One hour with the person who decides whether a survey flight has to be
   reflown.
2. If they are willing: logs from past flights where data was rejected
   afterwards (navigation logs and the quality-control verdicts, not the
   deliverable data). These would become a replay source, under their terms.
3. Their real acceptance criteria, to replace our placeholder thresholds.

## What we would give back

A written analysis of their rejected-data cases through the replay harness:
which rejections would have been visible in flight from the signals available
and which would not, with the method and its misses stated. They keep their
data; the analysis is theirs to use.

## What the results so far mean for the offer

- The integrated design reduced wrong acceptances and lost coverage. Whether
  that is valuable depends on the relative cost of a wrong accepted tile and a
  missing one. **Only an operator can tell us that ratio**, and it is the first
  question to ask.
- No strategy caught confidently wrong data. A partner who already uses
  overlap or ground control is solving the part we cannot.
- In the replay of recorded flight-controller behaviour, the plain fixed plan
  verified the most tiles. We should say so before a partner finds it.

## Commercial position, unchanged by this milestone

- No pod price, market size or return figure is stated, because none has a
  basis.
- The existing finance scenario for the Terrain Watch existing-data pilot
  stands as written: **at a hypothesised USD 1,500, counting unpaid sample
  checks and outreach, the pilot contribution is negative (about -188 under
  the placeholder figures).** That pilot buys evidence; it is not a business.
  Nothing in this milestone improves that number.
- The adaptive-observation work adds cost (engineering time) and, so far, no
  revenue path.

## How opportunities are sorted

| Category | Meaning | What currently sits there |
|---|---|---|
| **Pilot: worth testing with a paying customer early.** | Uses data the customer already holds; no aircraft, no approvals. | Terrain Watch existing-data review, with the held-out caveat now attached to every detection limit. |
| **Partner: pursue with an established operator or specialist.** | Needs flights, an instrument, or approvals we do not hold. | Everything in this demonstrator: replay on an operator's logs first, then a bench pod, then shadow carriage. |
| Not now | No evidence and no near path to any. | Own aircraft; acting on requests in flight; a navigation-fault detector from terrain data. |

## Drafts

[`outreach/`](outreach/) holds two unsent drafts. Names, organisations and
addresses are deliberately blank. Sending any of them is a decision for a
person at SWORT.
