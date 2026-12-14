# Security

## Reporting a problem

Email **contact@swort.net** with `SECURITY` in the subject. Please do not open
a public issue for a vulnerability.

Say what you found, how to reproduce it and which commit you tested. You will
get an acknowledgement, and a fix or a reasoned answer will follow. No response
time is promised: this is a small team.

## What counts

- A way to make `srk` issue a grade that the recorded evidence does not
  support, or to hide a failed or missing flight.
- A way to make the Ground Station display a grade other than the exported
  scorecard.
- Memory-safety faults in the C drivers.
- A crafted record, project file or point cloud that makes a tool run code or
  write outside its output directory.

## What does not

This repository contains no interference, jamming or spoofing transmitter and
nothing that emits radio energy. Faults are injected into a simulator. Findings
about real-world interference techniques are out of scope and should not be
sent here.

## Supported versions

Only the latest commit on `main` is maintained.
