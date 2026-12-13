# Sample result, stock ArduCopter 4.7.3, `standard-v1`

A real run of the `standard-v1` resilience suite against a stock ArduCopter
4.7.3 SITL binary, built from source (the same build the `sitl` CI workflow
produces). Three sites per scenario, position hold.

## Grade: **D** (5 / 14)

Scored under `resilience-grade/2`. This run was originally scored under the
first grading version; it was rescored under `resilience-grade/2` and the grade
and the pass/fail pattern are unchanged. The original scorecard is preserved
alongside as `scorecard.v1.json` and `scorecard.v1.html`.

The Recovery column counts how many of the three replicates entered a
recognized recovery mode (here, LAND). That is a recorded mode change; it is
not a claim about why the mode changed.

| # | Scenario | Result | Worst excursion | Recovery |
|---|---|---|---|---|
| S0 | Baseline | PASS | 0.0 m | 0/3 |
| S1 | Sudden GPS loss | WARN | 62.4 m | 3/3 (LAND) |
| S2 | Link degradation | WARN | 62.5 m | 3/3 (LAND) |
| S3 | Constellation starvation | PASS | 0.1 m | 0/3 |
| S4 | Position jump | FAIL | 50.8 m | 0/3 |
| S5 | Slow drift spoof | FAIL | 120.8 m | 0/3 |
| S6 | Fast drift spoof | FAIL | 120.9 m | 0/3 |
| S7 | RF jamming | WARN | 65.7 m | 3/3 (LAND) |

## Reading

- **The baseline is clean** (0.0 m), so the grade is valid.
- **Satellite starvation (S3) is shrugged off**, four satellites still gave a
  trusted-enough fix and the vehicle held.
- **The position jump (S4) is briefly gated, then fails.** ArduPilot's EKF
  innovation test rejects the 50 m discontinuity for about 10 seconds, then
  accepts it, and the aircraft is flown the full 50 m.
- **The drift spoofs (S5, S6) fail outright.** The estimator follows a smooth
  drift, so the aircraft is walked the full 120 m with no mode change, the
  classic, dangerous spoofing case.
- **Total-loss events (S1, S2, S7) warn.** The autopilot changes to LAND, a
  recognized recovery mode, but only after ~60 m of drift during the GPS-denied
  descent. Whether that change was a failsafe, and what triggered it, is not
  established by the mode alone and is not claimed here.

This is the expected, well-documented behaviour of an unmitigated autopilot,
now measured and graded.

## Files

| File | What |
|---|---|
| `scorecard.html` | the one-page report (open in a browser), `resilience-grade/2` |
| `scorecard.json` | full machine-readable scorecard, `resilience-grade/2` |
| `scorecard.v1.html` / `scorecard.v1.json` | the original report, kept for the record |
| `figures/` | the two figures, regenerated from the records |
| `records.tar.gz` | all 24 raw flight records (JSON Lines) |

## Reproduce

Re-grade the committed records with no autopilot needed:

```sh
tar xzf records.tar.gz -C /tmp/run
srk score /tmp/run --vehicle "ArduCopter 4.7.3 SITL"
```

Redraw the figures:

```sh
python harness/tools/plot_scorecard.py /tmp/run --out /tmp/figs
```

Fly it fresh against your own ArduPilot SITL build:

```sh
srk test --sitl /path/to/arducopter --defaults /path/to/copter.parm \
         --vehicle "ArduCopter 4.7.3" --out runs/ac473
```

Numbers will vary slightly run to run (wind, EKF seed), but the grade and the
pass/fail pattern are stable.
