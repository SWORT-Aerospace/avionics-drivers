<!-- SPDX-License-Identifier: Apache-2.0 -->
# DECISION 0001 - The observation program is a separate, self-contained directory

- **Status:** accepted
- **Date:** 2026-12-01
- **Context:** this repository is primarily the GNSS resilience kit. A new
  airborne-observation program was requested. It must not dilute the kit's
  identity, must not depend on the kit or on CSIA, and must be extractable later.

## Decision

Place the observation program under `programs/aerial-observatory/`, import-closed
(`observatory/` and `finance/` import only themselves and the standard library),
with its own `pyproject.toml`, tests, docs and finance model. Do **not** create a
second remote repository (no authorisation to do so). Do **not** merge it into
the resilience-kit packages.

## Consequences

- The kit keeps its identity; the new program is clearly separate on disk and in
  the top-level README.
- Extraction to its own repository is a directory move with no code change.
- Some duplication (a second test runner, a second CI job) is accepted as the
  price of separation.

## Alternatives rejected

- **New remote repository now:** needs explicit authorisation; premature for a
  concept-stage program.
- **Fold into the resilience kit:** would make the kit's purpose ambiguous and
  risk a CSIA/kit dependency the brief forbids.
