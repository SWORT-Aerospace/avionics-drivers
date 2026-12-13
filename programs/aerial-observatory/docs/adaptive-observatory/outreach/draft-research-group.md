<!-- SPDX-License-Identifier: Apache-2.0 -->
# DRAFT, NOT SENT: research group

**To:** [blank]
**Subject:** A negative result on navigation-aware adaptive sampling; request for critique

Hello [name],

I am at SWORT Aerospace, a small company. We ran a small simulation study, with the protocol frozen in
version control before the evaluation runs, and would value criticism from someone who works on
informative path planning.

Question: under a fixed flight budget, does using navigation-quality
information when accepting and re-requesting measurements increase the area
that meets an accuracy requirement against withheld truth?

Result on held-out seeds: no. The navigation-aware planner verified about 4
of 96 tiles fewer than the navigation-blind one (95% interval 3 to 5), while
accepting about 2 fewer wrong tiles. Most of the loss came from ending
missions on reported navigation alarms, including false ones. A learned-prior
recoverability model matched a naive repeat rule on coverage with roughly a
third less follow-up flight. Nothing caught a constant range bias.

Limits: the world model is ours; thresholds are placeholders; one site
geometry; simulation and replay of simulated flights only.

Two questions, if you have time: is the comparison set the right one, and is
there prior work showing the same trade that we should be citing? We could
not reach several papers from our environment and may well have missed it.

The protocol, code and frozen outputs are available on request.

Thank you,
[name], SWORT Aerospace
