# Commercial

The SWORT GNSS Resilience Kit is open source under Apache-2.0. The tool, the
`standard-v1` suite and the sensor drivers are free to use, copy and build on.

SWORT Aerospace offers the services and hardware a serious program needs
around it. The open kit is how you find a GNSS weakness; these are how you
prove it is gone.

## The problem this addresses

Stock autopilots are vulnerable to GPS spoofing and jamming. The kit measures
exactly how vulnerable — a stock ArduCopter in position hold grades **D**,
flown 50–120 m off by a sustained spoof with no alarm. For a commercial
operator, an insurer, a competition organiser or a defence customer, "how
resilient is this aircraft's navigation, and can you prove it?" is a real,
unanswered question. The kit answers it, repeatably.

## Offerings

### Certified test reports
A witnessed run of `standard-v1` (or a custom pack) on your vehicle, with a
signed report and the raw records, for a safety case, a procurement
requirement, or a sponsor. Reproducible and pinned to a suite SHA, so a
reviewer can re-score the records independently.

### Hardware bench interposer
A board that sits between a real GNSS receiver and your flight controller and
replays the same scenarios on the wire into the real airframe — the same
grade, on hardware rather than SITL, with no RF transmitted. (Designed; not
yet built — see the roadmap.)

### Custom scenario packs
Threat profiles for your mission and environment: urban-canyon multipath,
contested-PNT drift profiles, a specific receiver's failure quirks, a
fixed-wing or large-vehicle threshold set. Delivered as a versioned suite you
can re-run yourself.

### Resilience engineering
Closing the gaps the kit finds. This includes integrating the
[CSIA trust layer](https://github.com/SWORT-Aerospace/csia-trust-layer) as an
on-vehicle mitigation and re-scoring to show the before/after — the kit grades
the same airframe with and without the fix.

## How the pieces fit

```
  Resilience Kit (open)     finds and grades the weakness      free
        │
        ▼
  Certified report          proves the grade, signed           service
  Custom scenarios          grades your real threat            service
  Hardware interposer       runs it on the airframe            hardware
        │
        ▼
  CSIA + engineering        fixes the weakness, re-scored      product + service
```

## Roadmap

- **Now:** SITL testing, the `standard-v1` suite, open scorecards and reports.
- **Next:** the hardware bench interposer; a PX4 driver so the suite grades
  PX4 vehicles as well as ArduPilot; a `standard-v2` pack for fixed wing.
- **Later:** a hosted report service; fleet-level resilience tracking.

## Contact

**contact@swort.net** — put `RESILIENCE KIT` in the subject. Do not include
export-controlled or program-sensitive detail in a first email; SWORT will
arrange an appropriate channel.

<sub>Registration information (SAM.gov, CAGE, UEI) is on the
[organization profile](https://github.com/SWORT-Aerospace). Registration does
not imply government endorsement, contract award or certification.</sub>
