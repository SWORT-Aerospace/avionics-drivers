<!-- SPDX-License-Identifier: Apache-2.0 -->
# Terrain-consistency shadow interface: specification only

> **Not implemented. Not validated. Not connected to anything.** This is a
> specification for an experiment that could be run later. It exists so that
> the idea is written down with its limits before anyone builds it.

## Why this is only a specification

Terrain Watch found a horizontal misregistration between two elevation models
of the same ground. It is tempting to read that as "a terrain comparison can
detect a navigation fault". The evidence does not support that:

- the two surveys are 19 years apart and were made by different methods;
- the misregistration is a property of the datasets, not of a flight;
- the held-out check on that same example failed (VALIDATION.md, section 5):
  the stable-ground residual moved by nearly 3 m one kilometre away. A
  comparison that unstable across a site cannot support a navigation alarm.

So no spoofing or navigation-fault detector is claimed, and Terrain Watch
outputs are not fed to flight navigation or to the adaptive-observation
planner.

## The interface, if it is ever tested

A shadow-mode consumer that reads and logs, and commands nothing.

**Inputs** (all read only): the instrument's range samples with time stamps;
the reported navigation solution and `NavigationQuality`; a reference
elevation model with its own stated accuracy, date and datum.

**Output:** one record per window, logged and never routed to the flight
controller, the constraint checker or the planner:

| Field | Meaning |
|---|---|
| `t_start_s`, `t_end_s` | window |
| `offset_east_m`, `offset_north_m`, `offset_up_m` | shift that best aligns measured profile with the reference |
| `offset_uncertainty_m` | from the alignment, per axis |
| `observability` | whether the terrain in the window has enough relief to constrain a horizontal shift at all |
| `reference_id`, `reference_stated_accuracy_m`, `reference_age_years` | provenance |
| `valid`, `invalid_reasons` | including "flat terrain", "reference too old", "changed ground" |

**Known reasons it may not work:** flat or repetitive terrain gives no
horizontal constraint; real ground change looks like a navigation error; the
reference's own georeferencing error is a floor on what can be detected;
vegetation and snow change the surface the instrument sees.

## What would count as evidence

An experiment with its own frozen protocol: recorded or simulated flights with
injected navigation offsets of known size; a reference model independent of
the one used to tune the alignment; the outcome stated as detection rate
against false-alarm rate by terrain class, with the no-fault false-alarm rate
measured on separate data. Until that exists, the correct status of this
interface is "idea".
