<!-- SPDX-License-Identifier: Apache-2.0 -->
# XTECH Interceptor methods: status

**No Interceptor method is used in this demonstrator, and none is claimed.**

## What was looked for and what was found

The search was limited to the two repositories attached to this work and the
conversation's attachments. No other directory or connected account was
searched.

| Location | Finding |
|---|---|
| `avionics-drivers` (this repository) | No paper, no code and no derived notes. `docs/RESEARCH-SOURCES.md` already lists the paper as source S8, missing. |
| `csia-trust-layer`, `docs/external/MANIFEST.csv` | Lists `SWORT_CSIA.pdf` (US Army xTech Apex Intercept) with status `PENDING_FILE_NOT_SUPPLIED`: "the file has never been under version control". Only excerpts quoted during an earlier audit exist there. |
| Conversation attachments | None. |

An automated read of those quoted excerpts for transferable general-purpose
methods was started during this milestone and was stopped by the assistant's
safety controls before it produced a result. It was not repeated. So the
excerpts have not been assessed for this purpose either.

## Consequence

There is no traceability table, because there is nothing verified to trace.
Every method in this demonstrator (fault injection, state consistency checks,
replay, scenario generation, uncertainty handling, the constraint checker) was
written for this program or comes from the resilience kit already in this
repository, and is documented where it is implemented.

## What is needed

Please supply the paper itself (the PDF, or the sections on state estimation,
consistency checking, fault injection, scenario generation, replay and
evaluation). With the source in hand, each candidate method would be recorded
as: source section, method, original context, whether it transfers to civilian
observation or aircraft resilience, where it is implemented or why it was
rejected, and how it was validated.

One boundary applies whatever the paper contains: interception, engagement,
targeting and pursuit logic will not be imported into this program. Only
general-purpose engineering that suits civilian observation and aircraft
resilience is in scope.
