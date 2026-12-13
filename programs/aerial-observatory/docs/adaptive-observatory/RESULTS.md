<!-- SPDX-License-Identifier: Apache-2.0 -->
# Results of `adaptive-observation/1`

All numbers are from simulation or replay. Counts are tiles out of 96 per
mission (0.6 ha each), averaged over missions. "Verified" means accepted by
the system and meeting the requirement against truth. "Wrong" means accepted
by the system and not meeting it. Intervals are paired 95% bootstrap
intervals. Frozen outputs: [`results/`](results/). Print any table with
`python tools/adaptive_summary.py <file>`.

## 1. Primary comparison, held-out synthetic seeds (540 missions)

| Configuration | Verified | Wrong | Unresolved | Never recorded | Good passes left unresolved | Follow-up tiles | of which unnecessary | Plan completed |
|---|---|---|---|---|---|---|---|---|
| A fixed plan | 72.9 | 8.6 | 12.1 | 2.5 | 3.7 | 0 | 0 | 97% |
| B resilience awareness alone | 68.5 | 6.1 | 15.5 | 5.9 | 5.6 | 0 | 0 | 91% |
| C adaptive observation alone | 78.0 | 8.1 | 7.5 | 2.3 | 3.0 | 4.8 | 1.7 | 97% |
| D integrated | 73.9 | 6.0 | 10.0 | 6.1 | 4.1 | 5.4 | 2.2 | 91% |

| Paired difference | Verified | Wrong |
|---|---|---|
| D minus C | **-4.09** [-5.17, -3.05] | -2.17 |
| D minus B | +5.38 [4.78, 6.01] | about 0 |
| D minus A | +1.04 [-0.15, 2.16] | -2.65 |
| B minus A | -4.35 | -2.5 |

**The primary hypothesis is not supported.** The integrated system verified
fewer tiles than adaptive observation alone. What it bought is fewer wrong
acceptances: about a quarter fewer than C. Whether that trade is worth having
depends on what a wrong accepted tile costs a user compared with a missing
one, which is a question for a design partner and is not answered here. On the
simple score "verified minus wrong", C is at 69.9 and D at 68.0.

### Where the loss comes from

| Stratum (defined in the protocol) | n | D minus C, verified | D minus C, wrong |
|---|---|---|---|
| No configuration ended the mission early | 491 | -1.10 [-1.51, -0.74] | -1.45 [-1.83, -1.08] |
| Some configuration ended early | 49 | -34.0 [-40.9, -27.2] | -9.3 |

In 49 missions the navigation-aware configurations asked the flight controller
to return, and gave up on average 34 tiles each time. By family, D minus C is
-13.1 (F3 navigation only), -14.4 (F4 both) and **-9.3 in F9**, where the
navigation alarm was false and the true position was fine. In every other
family the difference is zero. The contingency rule acts on reported quality,
cannot tell a benign alarm from a real one, and pays the same price for both.

In the 491 missions without an early end the integrated system is still 1.1
tiles behind, because it declines data that C accepts and some of that data
was good ("good passes left unresolved": 4.1 against 3.0).

## 2. Feature removal

| Comparison | What it isolates | Verified | Reading |
|---|---|---|---|
| C minus E | recoverability model against a simple repeat rule | +0.18 [-0.04, 0.41] | no demonstrated coverage benefit |
| C against E, follow-up tiles | | 4.8 against 7.6; unnecessary 1.7 against 3.1 | same coverage for about 37% less follow-up flying |
| D minus F | the same, with navigation coupling | +0.45 | small |
| G minus C | checker navigation gate only | -0.12; wrong +0.26 | the gate alone does not help |
| D minus H | slope-aware use of navigation accuracy | +0.06 | no effect; a design change made after seeing development results, and it did not earn its place |
| D minus G | navigation in acceptance plus contingency | -3.96; wrong -2.42 | this is where both the loss and the reduction in wrong tiles arise |

By family, C minus E is +3.15 in F2 (sensor only) and +1.33 in F5 (persistent
obstruction), where knowing that a repeat will not help saves budget, and
-1.37 in F9. The hypothesis "the recoverability model increases verified
coverage" is not supported overall; "it reduces wasted follow-up flight" is
supported in this simulator.

## 3. Low reported uncertainty, wrong data (F8)

In the misleading-proxy family every configuration accepted about 53 of 96
tiles that did not meet the requirement. A constant range bias produces a
clean plane fit, full returns and a small fit uncertainty. No onboard signal
in this design can see it, and the navigation-aware configurations are no
better in the half of the family where reported navigation quality is nominal
while the true error is not. **This is a failure of all four systems**, and it
is the strongest argument in this milestone for an independent check
(overlapping lines, a calibration surface, or ground control) before any
accuracy claim.

## 4. Replay of recorded SITL navigation behaviour (240 missions)

| Configuration | Verified | Wrong |
|---|---|---|
| A fixed plan | **75.4** | 3.5 |
| B | 73.2 | 2.0 |
| C | 74.7 | 2.9 |
| D | 73.2 | **1.7** |

D minus C: -1.50 verified [-2.82, -0.39]. Here the fixed plan verified the
most tiles of all. In 70 of 240 missions the mission ended early, most of them
because the recorded flight controller itself landed (sudden GPS loss); the
adaptive configurations had by then spent flight distance on follow-ups.
Where no mission ended early (170), D was +0.65 [0.44, 0.87] verified and
-1.40 wrong against C: the one condition in this milestone where the
integrated system is ahead on both, and a small effect. It should be treated
as a lead to test, not a finding, because the stratum is post hoc with respect
to what each configuration did, and the replay has the limits listed in
RESILIENCE-INTEGRATION.md.

## 5. Safety-relevant counters

- Reserve violations: 0 in 780 missions times 8 configurations. This shows the
  checker's arithmetic is consistent with the simulator's, which shares the
  same energy model. It is not evidence about a real battery.
- Follow-up flight time outside the navigation requirement: C 3.7 s, D 0.8 s
  per mission (synthetic).
- Longest planner decision: 20.7 ms on the evaluation host, an x86 cloud
  machine. No embedded timing exists.

## 6. Development seeds, for comparison

On the 20 development seeds the picture was the same before the freeze: D
below C on verified (74.6 against 78.3), fewer wrong (6.0 against 8.3). The
configuration without the slope-aware change (H) scored 74.5, so the
direction of the primary comparison was visible before that change and was
not altered by it. The run from before the change was not kept as a separate
file; H on development seeds reproduces that configuration and is in
`results/development_synthetic.json.gz`.

## 7. Hypotheses, as tested

| Hypothesis | Outcome |
|---|---|
| Integrated (D) gives more verified coverage than adaptive alone (C) | **Not supported.** D is lower. |
| D gives more verified coverage than resilience awareness alone (B) | Supported in this simulator. |
| D gives more verified coverage than a fixed plan (A) | Not established; the interval includes zero. In replay the fixed plan is ahead. |
| D accepts fewer wrong tiles than C | Supported in this simulator, synthetic and replay. |
| The recoverability model beats a simple repeat rule on coverage | Not supported. It uses less follow-up flight for equal coverage. |
| Slope-aware navigation use helps | Not supported. |
| Any configuration catches confident wrong data | **Not supported. None does.** |

## 8. What these results cannot say

1. The world is a model written by the same people who wrote the planner. The
   error budget, the fault durations and the recovery behaviour are
   assumptions. Different assumptions could reverse any comparison here.
2. Navigation-aware acceptance wins or loses according to how well reported
   accuracy tracks true error. In the synthetic families that relationship
   was chosen; in replay it comes from a simulated estimator under simulated
   faults. Neither is a receiver in the field.
3. The requirement thresholds are placeholders. Results at other thresholds
   were not computed.
4. One site geometry, one speed, one budget.
5. The contingency rule's parameters were not tuned. A less eager rule would
   probably narrow the gap to C and give back some wrong acceptances. That is
   a hypothesis for a new protocol version with new evaluation seeds, not
   something to adjust and rerun on these.

---

# Results of `adaptive-observation/2`

Held-out seeds 3000 to 3059, run once after the freeze in `4b92015`.
Simulation and replay only. Frozen outputs:
`results/v2_evaluation_synthetic.json.gz`, `results/v2_evaluation_replay.json.gz`.

## 9. Synthetic missions (540), mean tiles of 96

| Configuration | Verified | Wrong | Plan completed |
|---|---|---|---|
| A fixed plan | 73.8 | 8.5 | 97% |
| B resilience awareness alone | 69.4 | 6.0 | 92% |
| C adaptive alone | **78.9** | 7.9 | 97% |
| D integrated, version 1 rule | 74.6 | 5.9 | 92% |
| I integrated, corroborated return | 77.7 | 5.9 | 97% |
| J integrated, corroborated return, ground-control check | 76.4 | **0.4** | 97% |
| K adaptive alone, ground-control check | 75.0 | 1.6 | 97% |

| Paired difference | Verified | Wrong |
|---|---|---|
| D minus C (replication of version 1) | -4.32 [-5.49, -3.26] | -1.93 |
| I minus D | **+3.16** [2.12, 4.31] | 0.00 |
| I minus C | -1.16 [-1.53, -0.81] | -1.93 |
| J minus I | -1.34 [-2.04, -0.70] | -5.52 |
| J minus C | **-2.50** [-3.27, -1.79] | **-7.45** |
| K minus C | -3.92 [-5.03, -2.87] | -6.25 |
| J minus A | +2.58 [1.71, 3.37] | -8.09 |

## 10. Hypotheses

| | Outcome |
|---|---|
| H1: I verifies more than D | **Supported.** +3.16 tiles. Requested early returns fell from 45 missions to 14 (the 14 are the flight controller's own modelled failsafe, common to every configuration). |
| H2: J accepts at most half the wrong tiles of C | **Supported.** 0.4 against 7.9 overall; 2.8 against 52.5 in F8. |
| H3: J within 1.0 tile of C on verified | **Not supported, as expected.** -2.50, interval entirely below -1.0. |
| H4: I adds at most 10 s of flight with true navigation error over the limit | **Supported.** +4.98 s per mission [3.12, 7.10] (35.4 s against 30.4 s). The cost is real and is the price of H1. |

The version 1 primary result replicated on new seeds (D minus C: -4.32
against -4.09).

## 11. What the ground-control check does and does not do

| F8 variant | C verified / wrong | J verified / wrong |
|---|---|---|
| Constant range bias (even seeds) | 0.0 / 93.4 | 0.0 / **0.0** |
| True navigation error with nominal reported quality (odd seeds) | 82.2 / 11.5 | 60.2 / 5.7 |

- For a constant bias the check converts "the whole site accepted and wrong"
  into "the whole site unresolved". It does not recover the data: nothing is
  verified in either case. Applying the measured residual as a correction was
  not tested.
- For an unreported navigation error it halves the wrong tiles and discards
  22 good ones per mission, because a failed check condemns every tile
  between two control tiles. That is the main coverage cost.
- Outside F8 the check costs little on top of I (-0.13 tiles) but J is still
  1.44 tiles behind C there, almost all of it inherited from using navigation
  quality in acceptance: in F9, where the alarm is false, I and J verify 77.8
  against C's 87.3. **The corroborated rule did not fix the false-alarm
  family**; the loss there comes from declining good data, not from ending
  missions.
- On "verified minus wrong", J is at 76.0 and C at 71.0. Whether that is the
  right score depends on what a wrong tile costs a user.

## 12. Replay (240 missions)

| Configuration | Verified | Wrong |
|---|---|---|
| A | 75.3 | 3.5 |
| C | 74.9 | 3.0 |
| D | 73.2 | 1.7 |
| I | 75.2 | 1.7 |
| J | 74.3 | 1.6 |

I minus C: +0.36 verified [0.13, 0.59], -1.26 wrong. I minus D: +2.00
[0.77, 3.48]. J minus C: -0.60 [-1.66, +0.20], -1.30 wrong. With the
corroborated rule the integrated configuration is level with the fixed plan
and adaptive-alone on coverage in replay, with about half their wrong tiles.
The replay contains no constant-bias case, so it says nothing about the
control check's main purpose. The replay's limits are unchanged
(RESILIENCE-INTEGRATION.md).

## 13. Reading, with its limits

1. The eager return rule was the largest single cost of integration. That is
   now supported on two independent seed sets.
2. Integrated-with-corroboration (I) is still slightly behind adaptive-alone
   on verified coverage in the synthetic world and slightly ahead in replay.
   The honest summary is "about level on coverage, fewer wrong tiles".
3. A ground-control check is very effective against confidently wrong data in
   this simulator and costs coverage whenever a check fails for a transient
   reason.
4. All of section 8 still applies: one world model, placeholder thresholds,
   one site. In particular the control check was evaluated against fault
   types that were written before the check existed but by the same authors;
   the constant bias is the easiest possible case for it.
5. Version 2 does not claim that I or J "wins". No configuration is best on
   both outcomes.
