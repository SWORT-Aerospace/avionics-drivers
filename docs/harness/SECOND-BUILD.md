<!-- SPDX-License-Identifier: Apache-2.0 -->
# A second graded build: ArduCopter 4.6.3

> Software in the loop only. ArduCopter built from source at tag
> `Copter-4.6.3`, flown in a cloud container on 2026-12-13. No hardware.
> This is a second release of the same autopilot, not a different autopilot.
> PX4 is still not supported by the harness.

## The short answer

| Stock build | Grade | Points | S1 loss | S2 link | S4 jump | S5 slow drift | S6 fast drift | S7 jamming |
|---|---|---|---|---|---|---|---|---|
| ArduCopter 4.7.3 | D | 5 of 14 | WARN 62.5 m | WARN | FAIL 50.8 m | FAIL 120.9 m | FAIL 120.9 m | WARN 64.1 m |
| ArduCopter 4.6.3 | **F** | **4 of 14** | WARN 60.4 m | WARN 60.5 m | FAIL 50.9 m | FAIL 120.9 m | FAIL 121.0 m | **FAIL 104.6 m** |

Both pass S0 (no fault) and S3 (few satellites) with no unnecessary
intervention. The spoofing scenarios are the same to within a metre. The one
difference is jamming: 4.6.3 drifted 104.6 m in its worst flight where 4.7.3
drifted 64.1 m, which moves S7 from WARN to FAIL and the grade from D to F.

Summary record:
[`results/experiments/arducopter-4.6.3-2026-12-13.json`](../../results/experiments/arducopter-4.6.3-2026-12-13.json).

## How far to trust the difference

Not far. The three S7 flights on 4.6.3 drifted 18.0, 104.6 and 50.7 m. That
spread inside one scenario is as large as the gap between the releases. The
suite flies three sites per scenario and grades on the worst, so one bad
flight decides the letter. The honest reading is:

- The spoofing weakness is the same in both releases. That part is solid.
- Jamming response is variable in both. Whether 4.6.3 is really worse than
  4.7.3 under jamming would need many more flights per release. That has not
  been done.

## What had to change in the harness

ArduCopter 4.6.3 uses the older simulated-GPS parameter names
(`SIM_GPS_DISABLE`, `SIM_GPS_GLITCH_X`), which the harness already knew from
ArduCopter 3.3. It also has a jamming switch, `SIM_GPS_JAM`, which 3.3 does
not. The harness assumed the older names never come with jamming, so it
refused to fly S7 and the first campaign ended with the grade withheld
("scenario S7 is missing"). That was the correct behaviour for a missing
scenario.

The fix is one line: the older family now names `SIM_GPS_JAM`, and jamming is
used only when the running autopilot reports that parameter. Two tests cover
both cases (with and without the switch).

**Disclosure.** S0 to S6 were flown before the fix and S7 after it, with the
same binary (SHA-256 `dbaeaf8b...`) and the same suite. The eight scenarios
were then scored together. The record header, written at the first flight,
still says `has_jamming: false`.

## Reproduce

```sh
git clone --depth 1 --branch Copter-4.6.3 --recurse-submodules --shallow-submodules \
    https://github.com/ArduPilot/ardupilot ardupilot-4.6.3
cd ardupilot-4.6.3 && ./waf configure --board sitl && ./waf copter && cd ..
srk test --sitl ardupilot-4.6.3/build/sitl/bin/arducopter \
    --defaults ardupilot-4.6.3/Tools/autotest/default_params/copter.parm \
    --vehicle "ArduCopter 4.6.3 SITL, stock" --out runs/copter463
```

The 4.6.3 build needs older Python packages than 4.7.3 does. What worked here:
`setuptools<81`, `empy==3.3.4`, `pexpect`, `future`, `dronecan`, `pyyaml`.
