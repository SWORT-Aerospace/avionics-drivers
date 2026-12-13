<!-- SPDX-License-Identifier: Apache-2.0 -->
# Evaluation protocol `adaptive-observation/1`

The machine-readable protocol is
[`adaptiveobs/protocols/adaptive-observation-v1.json`](../../adaptiveobs/protocols/adaptive-observation-v1.json),
SHA-256 `db3d6ac74f73...` (full value beside it and pinned in a test). It was
committed in `769f33b` and pushed before any evaluation seed was run.

## Research question

Does combining navigation-quality information with measurement-recoverability
estimates improve independently verified useful coverage under a fixed mission
budget, compared with treating flight resilience and adaptive collection
separately?

## Measurement objective and sensing configuration

One objective: **surface elevation per tile** over a site of 8 survey lines by
12 tiles (100 m by 60 m each, 57.6 ha). One sensing configuration: a nadir
ranging profiler giving 16 range samples per tile, with one alternative
supported geometry (the same line on a 30 m lateral offset).

**Requirement, fixed before evaluation:** a tile is useful if at least 60% of
its samples returned, the mean elevation error is within 0.10 m and the sample
error RMSE is within 0.15 m, all against simulator truth. These are
placeholders for a decimetre-class repeat-survey objective, not a customer
specification.

## Outcomes

- **Primary:** verified tiles: accepted by the system, and the accepted pass
  meets the requirement against truth. Area is tiles times 0.6 ha.
- **Failure outcome:** incorrectly accepted tiles: accepted by the system, not
  meeting the requirement. A method that reports good quality and is wrong is
  charged for it here.
- **Secondary:** unresolved and never-recorded tiles; tiles left unresolved
  although a pass met the requirement; planted change tiles without a valid
  measurement; follow-up tiles and how many were unnecessary; follow-up flight
  time outside the navigation requirement; flight time with true navigation
  error over 1.5 m; requests rejected; recovery requests; flight distance;
  mission time; whether the original plan was completed; reserve violations;
  planner decision time on the host.

Four kinds of quality are kept apart: metric accuracy (bias, RMSE against
truth, evaluator only); appearance (return fraction, fit scatter, onboard);
onboard uncertainty (the fit uncertainty in the measurement record, which
excludes navigation and calibration error and says so); and the independent
evaluation result.

## Configurations

| Key | Name | Planner | Navigation in acceptance | Checker navigation gate | Slope-aware |
|---|---|---|---|---|---|
| A | Fixed survey plan | none | no | n/a | no |
| B | Flight-resilience awareness alone | none | yes, plus contingency requests | n/a | no |
| C | Adaptive observation alone | recoverability | no | no | no |
| D | Integrated flight-aware adaptive observation | recoverability | yes, plus contingency requests | yes | yes |
| E | Ablation: simple repeat-pass rule | naive repeat | no | no | no |
| F | Ablation: navigation coupling with the simple rule | naive repeat | yes | yes | no |
| G | Ablation: only the checker's navigation gate | recoverability | no | yes | no |
| H | Ablation: D without slope-aware navigation use | recoverability | yes | yes | no |

All configurations honour instrument fault flags, share the same budget
(flight distance 35% above the base plan, 10% held as return reserve), and see
an identical world for a given family and seed. They do not see the same
information, by design: A, C, E never read navigation quality. Configurations
without a recoverability model get a simulated operator who resets a faulted
instrument after 120 s when the link is up, so that they are not handicapped
by having no one watching.

"Flight-resilience awareness" in B and D means two things in this
demonstrator: reported navigation quality joins the onboard acceptance checks,
and a return is requested from the flight controller when reported quality has
been more than five times outside the requirement for 20 s. It does not mean a
hardened flight stack; see RESILIENCE-INTEGRATION.md.

## Scenario families

Each scenario is drawn from (family, seed). Every family also contains 4
rough-ground tiles (noisy fit, accurate measurement: a built-in false alarm)
and 4 planted change tiles.

| Family | What changes | Drawn parameters |
|---|---|---|
| F1 Nominal | nothing | |
| F2 Sensor only | instrument noise raised 3.5 to 5.5 times for 60 to 200 s; one run of 3 to 5 tiles with poor nadir returns; in half the seeds a persistent timing fault | |
| F3 Navigation only | true horizontal error ramps to 3 to 10 m for 60 to 250 s and is reported (gain 0.7 to 1.2, 5 s lag); in a fifth of seeds the fix is lost for 15 to 60 s | |
| F4 Both | F2's noise window and F3's navigation window, drawn independently | |
| F5 Persistent unobservable region | two runs obstructed from both geometries; one run the offset geometry can see | |
| F6 Communications loss | operator link down for 200 to 500 s; a noise window and a poor-return run to ask about | |
| F7 Payload interruption | payload down for 20 to 50 s, then 15 s of invalid timing | |
| F8 Misleading proxy | even seeds: a constant 0.20 to 0.35 m range bias with no onboard symptom; odd seeds: a navigation error with nominal reported quality | |
| F9 Benign navigation alarm | reported accuracy degrades to 2 to 4 m with no true error; a noise window competes for the budget | |
| R1, R4, R5, R6 Replay | the navigation channel is replayed from recorded ArduCopter 4.7.3 SITL flights (sudden GPS loss, 50 m position jump, slow drift, fast drift), fault placed at a drawn mission time | see RESILIENCE-INTEGRATION.md |

## Evidence roles

| Role | Seeds | Used for |
|---|---|---|
| Development | 1000 to 1019 | debugging; every design change listed below; the recovery priors |
| Held-out evaluation | 2000 to 2059 | run once after the freeze; nothing was changed afterwards |

Seeds are independent draws, so there is no spatial dependence between the
roles. The world model is the same in both, which is the real limit: this is
held-out with respect to the scenarios drawn, not with respect to the
simulator's assumptions.

## What was changed during development, and why

All on development seeds, before the freeze.

1. **Run shortening.** A follow-up run that did not fit the budget was
   dropped whole; it is now shortened from its far end until it fits.
2. **Whole-site candidates at each line end**, with not-yet-flown tiles
   excluded. A first version treated unflown base lines as missing data and
   "repeated" them; that was a defect.
3. **Recovery grace period of 20 s.** The planner asked for an instrument
   resynchronisation immediately after a payload restart, which blinded the
   instrument for a further 15 s while it was already recovering by itself.
4. **Nominal navigation error reduced from 0.30 to 0.15 m** and its vertical
   share from 0.10 to 0.05, because the nominal scenario sat on the edge of
   the bias requirement.
5. **Slope-aware use of reported navigation accuracy** was added after the
   integrated configuration was seen to trail on development seeds. It is a
   post-hoc design change motivated by a result, so it has its own ablation
   (H). It made no material difference (see RESULTS.md).
6. **Recovery priors** were measured on development seeds (configurations D
   and E) and written into the protocol. They order candidates only.

Development results before and after change 5 are in RESULTS.md so the
direction of the primary comparison can be seen not to have been tuned.

## Statistics

Paired by (family, seed). Mean difference with a 95% percentile bootstrap
interval (4000 resamples, fixed seed), and counts of wins, ties and losses.
Results are also given separately for missions in which no configuration
ended early, a stratification written into the protocol before evaluation.

## Rule for reruns

Evaluation seeds were run once. If any code that affects results changes, the
evaluation must be rerun and both results published. As of the commit that
adds RESULTS.md there has been no rerun.
