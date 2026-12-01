<!-- SPDX-License-Identifier: Apache-2.0 -->
# Unit-economics model (illustrative)

A transparent, editable model of the contribution per accepted survey and the
break-even volume. Run it:

```sh
python finance/model.py
python finance/model.py --json /tmp/finance.json
```

Edit [`assumptions.csv`](assumptions.csv) to change inputs. Each row has a
`category`:

- `sourced` - a cited public figure (add the citation in `note`).
- `quote` - a real supplier quote (add who and when in `note`).
- `illustrative` - a placeholder.

**Right now every row is `illustrative`.** The model prints a warning saying so,
and the outputs are structure (how the levers interact), not a forecast. Replace
the placeholders with real quotes and sourced costs before using any number to
make a decision.

## What it computes

- Expected acquisition attempts per *delivered* survey, `1 / (1 - weather_abort_rate)`,
  because some flights abort or fail quality and must be re-flown.
- Variable cost per survey (acquisition amortised over attempts, processing,
  analyst review, travel).
- Contribution per survey and contribution margin.
- Annual fixed cost (every `fixed_*` row).
- Break-even surveys per year.
- One-at-a-time +/-20% sensitivity on the three biggest drivers.

## What it does not do

It does not invent customers, contracts, market size, win rates or margins, and
it does not reuse any earlier multimillion-dollar figure as if it were
established. Customer acceptance is defined in
[`../docs/COMMERCIAL-MODEL.md`](../docs/COMMERCIAL-MODEL.md) in terms of agreed
coverage, measurement quality, evidence and delivery, not flight hours.
