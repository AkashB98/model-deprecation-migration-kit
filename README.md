# model-deprecation-migration-kit

**Inventory every model reference across an estate and gate migration readiness — before a retired model takes a surface down with it.**

> Motivated by the steady drumbeat of real model deprecations and retirements on major AI platforms: models disappear on a vendor's schedule, not yours. This kit works entirely on a synthetic estate with a clearly synthetic deprecation table (fictional-but-plausible model names and dates) — no vendor dates are asserted as fact, no network, no real models.

## What it proves

About the builder: forward-deployed migration-readiness work — tracing a deprecated dependency through every hiding place it actually lives in (configs, prompt templates, eval suites, routing tables, and env-var indirection), then turning that inventory into a per-surface READY / BLOCKED gate a team can act on in deadline order. Report and gate only: no auto-rewrite, no silent fixes.

## Differentiation

`model-swap-regression-kit` asks *"did the new model perform as well as the old one?"* — this kit asks the prior question: *"where does the old model still live, and what breaks when it is retired?"*

## How it works

- **Formats parsed (stdlib only):** JSON, TOML (`tomllib`), `.env`, and plain-text prompt templates. No YAML — it is not in the stdlib, and this kit adds no dependencies to pretend otherwise.
- **Surfaces:** `config`, `prompt`, `eval_suite`, `routing` — classified by path, gated independently.
- **Hard cases are the headline:**
  - *Dated snapshot IDs* (`nova-1-2024-06-01`) vs *floating aliases* (`nova-1-latest`) — classified separately; a retired alias is flagged even though it never names a date.
  - *Env-var indirection* — a config value of `${PRIMARY_MODEL}` is resolved through the estate's `.env` files; if the resolved model is retired, the reference is flagged `env_indirection`, not missed.
  - *Routing fallbacks* — a healthy primary with a fallback pointing at a retired model is flagged `fallback_retired`: it only fires on the worst day, which is exactly when it would fail.
  - *Pinned eval baselines* — if an eval suite's `pinned_baseline_model` is retired, the swap invalidates its baseline / golden file, flagged `eval_baseline_invalidated`.
- **Deprecation table:** dated entries mapping each retired model to its replacement and retirement date; every retired reference in the report carries both.
- **Gate:** a surface is `BLOCKED` if it contains any retired reference (with reasons), otherwise `READY`. Retired hits are also emitted in deadline order (earliest retirement first).

## Headline numbers (from the actual eval run)

Seeded synthetic estate: **23 references** (JSON 13, TOML 3, .env 3, text 4), **11 retired**, including 1 retired reference reached only through env-var indirection (2 indirection references total), 2 retired routing fallbacks, 1 retired floating alias, and 1 invalidated pinned eval baseline. All four surfaces gate **BLOCKED** on the seeded estate; the clean control estate (same shape, replacements applied) gates **READY** on all four.

## Quickstart

```bash
python3 demo.py                                   # short summary, exit 0
python3 cli.py inventory                          # every reference, resolved
python3 cli.py report                             # full gate report as JSON
python3 cli.py check                              # exit 1: seeded estate has BLOCKED surfaces
python3 cli.py check --estate fixtures/clean_estate   # exit 0: clean control
python3 evals/run_evals.py                        # writes evals/eval_report.json
python3 -m unittest discover -s tests -v
```

Stdlib only. No network, no API keys, no personal data. Deterministic: `evals/eval_report.json` is byte-stable across runs (sorted keys, no timestamps).

## Honest limits

- The deprecation table and both estates are **synthetic fixtures**; model names and dates are fictional-but-plausible and assert nothing about any real vendor's schedule. A real run needs a table maintained from the vendor's actual notices.
- Extraction is key-driven for structured formats (keys containing `model`) plus known-model token scanning for text. A model ID smuggled under an unrelated key name in JSON/TOML, or built by string concatenation in code, will be missed — this inventories configuration estates, not source code.
- Code files, YAML, and remote config stores are out of scope by design (see above on YAML).
- The gate is binary per surface. It does not prioritise by traffic or criticality; deadline order is the only ranking it offers.

## POC framing

This is a proof-of-concept readiness gate. To use the design for real: replace the synthetic deprecation table with one maintained from your vendors' deprecation notices, point the inventory at your actual config / prompt / eval / routing trees, wire `check` into CI so a newly announced retirement turns the gate red the day the table lands, and clear BLOCKED surfaces in deadline order — re-pinning eval baselines and re-pointing fallbacks explicitly, never by silent rewrite.

## License

MIT — see `LICENSE`.
