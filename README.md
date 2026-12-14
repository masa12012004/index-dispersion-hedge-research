# Index-Hedged Dispersion on Indian Equities — Killed by the Cost Floor, Not the Signal

A two-phase, gated research programme on **beta-hedged cross-sectional reversion in
NSE large caps**. The hedge structure works. The signal does not clear the cost of
harvesting it — by a factor of six.

Gates were fixed in the script **before any result was read**, and the project stopped
after one run rather than tuning its way to a number.

> **Gross edge 5.2 bps per round trip. Round-trip cost 33.0 bps. Ratio 0.16×, against
> a 2.0× bar.**

[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Verdict](https://img.shields.io/badge/verdict-STOP%20·%203%20of%204%20gates%20fail-critical.svg)](#the-four-gates)
[![Gates](https://img.shields.io/badge/gates-pre--registered-success.svg)](#the-four-gates)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

---

## The cost gate, printed before any return was computed

<p align="center"><img src="figures/cost_by_capital.png" width="860" alt="Round-trip transaction cost by capital on NSE delivery trades, broken into DP charge and all other costs, against the measured gross edge of 5.2 bps"></p>

The script prints this table **before it looks at performance**, so the bar is set
independently of whether the strategy clears it:

| Capital | Position size | Round trip | of which DP |
|---:|---:|---:|---:|
| ₹1,00,000 | ₹10,000 | **47.6 bps** | 15.3 bps |
| ₹5,00,000 | ₹50,000 | 35.3 bps | 3.1 bps |
| ₹20,00,000 | ₹2,00,000 | **33.0 bps** | 0.8 bps |
| ₹1,00,00,000 | ₹10,00,000 | 32.4 bps | 0.2 bps |

Cost model: NSE delivery (CNC), **STT 0.1% sell-side only**, exchange 0.00297%, SEBI
0.0001%, stamp 0.015% buy-side, 18% GST on brokerage + exchange + SEBI, **DP ₹15.34
flat per scrip per sale**, slippage 10 bps per side. Zero brokerage is already assumed.

### A ₹1L book is not a scaled-down ₹20L book

₹1L pays **44% more per round trip** than ₹20L for identical trades, entirely because
the DP charge is a flat ₹15.34 rather than a percentage. On a ₹10,000 position that
single fee is **15.3 bps — about half the total cost.**

Any high-turnover design is *structurally* worse at small capital, and no amount of
signal improvement changes that. This is the kind of constraint that never appears in
a backtest that models costs as a flat percentage.

At hold = 5 sessions that is **50.4 round trips a year → 16.6% annual cost drag** on
the whole book. The signal had to clear 33.0 bps gross per 5-day holding period just
to break even. It cleared 5.2.

**There is no execution improvement, broker change or slippage assumption that closes
a 6× gap.** STT alone — 10 bps, statutory, sell-side — is twice the gross edge.

---

## The four gates

Nifty 100 (96 usable names), train ≤ 2023-12-31, test 2024-01 → 2026-11 (708
sessions). Pre-registered spec: k = 5, hold = 5, n_pick = 10, capital ₹20L.

| Gate | Test | Result |
|---|---|:---:|
| **G1** | residual IC \|t\| > 2 out-of-sample on the wide panel | ❌ **FAIL** — t = +0.75 |
| **G2** | hedged book net return > 0 and net Sharpe > 0.30 | ❌ **FAIL** — −8.26%, −0.64 |
| **G3** | beats the random-basket null at p95 | ✅ PASS — *see below* |
| **G4** | gross edge ≥ 2× round-trip cost | ❌ **FAIL** — **0.16×** |

### Two moments of honesty that are worth more than the result

**1. The gate that passed was badly specified, and the report says so.**

| | Sharpe |
|---|---:|
| random-basket null, mean | −1.313 |
| null, p95 | −0.839 |
| **signal** | **−0.639** |

The signal sits at the **99th percentile** of the null, so G3 passes as written. But
the null is itself deeply negative, because the null pays the same 16.6% cost drag.

> **Beating a null that loses 1.3 Sharpe by losing only 0.64 is not an edge.** The gate
> should have required the signal to beat the null *and* clear zero.

Recorded as a gate-design fault rather than quietly banked as supporting evidence.

**2. A bootstrap bug fixed earlier would have flipped the verdict.**

t-statistics use a **moving-block bootstrap with block length = hold**, because with
overlapping 5-day forward windows, i.i.d. date resampling had previously inflated
t-stats by roughly 3×.

> Had that bug still been in place, **G1 would have read t ≈ +2.3 and passed.**

The entire project turns on a methodological fix made before this run. That sentence
is in the report because it is true, not because it flatters anyone.

---

## What the books actually did

| Block | Book | gross ann | **net ann** | net Sharpe | net maxDD | cost drag |
|---|---|---:|---:|---:|---:|---:|
| TEST | LS *(not tradable)* | +2.64% | −11.95% | −1.47 | −30.9% | 14.6% |
| TEST | **HEDGED** | **+9.58%** | **−8.26%** | **−0.64** | −31.7% | 17.8% |
| TEST | LONGONLY | +20.71% | +5.89% | +0.30 | −26.6% | 14.8% |
| TEST | **INDEX (NIFTYBEES)** | +6.83% | **+6.83%** | **+0.55** | **−15.2%** | **0%** |

The decisive comparison is the last two rows. **The hedged book turns +9.58% gross
into −8.26% net, while simply holding NIFTYBEES returns +6.83% at a better Sharpe and
less than half the drawdown.** Even the unhedged long-only version loses to buying the
index and doing nothing.

Mean hedge beta on the long basket was **1.195**, so the hedge was doing real work —
the basket genuinely carried above-market beta. The structure functioned. The
economics did not.

`LS` is reported for reference only: **the short leg cannot be held overnight in the
Indian cash segment**, so it was never tradable.

---

## The robustness grid diagnoses itself

<p align="center"><img src="figures/robustness_grid.png" width="620" alt="Heatmap of net hedged Sharpe across lookback k and holding period, negative in 13 of 15 cells and improving only as holding period lengthens"></p>

Net hedged Sharpe on the TEST block. The pre-registered k = 5 / hold = 5 cell was
**not** re-chosen from this table.

**Negative in 13 of 15 cells; median −0.519.** And the pattern *is* the diagnosis:
Sharpe improves monotonically as `hold` rises and as `k` lengthens. That is, **the
less you trade, the better it does** — converging on zero rather than on something
positive. The best cell (+0.10) is the slowest one and is still worse than holding the
index.

> A grid whose gradient points entirely at "trade less" is measuring the cost model,
> not a signal. If the edge were real, some fast cell would show it surviving.

---

## Phase 0 — the structure was validated first

Before any signal was tested, the hedge mechanism itself was measured against four
gates:

| Gate | Question | Result |
|---|---|:---:|
| 0 | Is the hedge affordable? | ⚠️ PASS on ETF, **not implementable at ₹1L** |
| 1 | Is there enough idiosyncratic variance to trade? | ✅ **PASS** — median 54% idio, 29.7% idio vol annualised |
| 2 | Is beta stable enough to size? | ✅ **PASS** — median rolling-beta IQR 0.281 |
| 3 | Does any signal predict *residual* returns? | ❌ **FAIL** — nothing clears \|t\| > 2 OOS |

**The hedge thesis was confirmed; the signal was missing.** Residual IC came in at
0.75–1.14× raw IC across 9 of 10 signal/block cells, so hedging does **not** delete
the edge — the information is genuinely idiosyncratic.

Two hard structural constraints found on day one:

- A **futures hedge needs ~₹20L+** equity. One BANKNIFTY lot is ₹17.7L notional
  (30 × 58,984); one NIFTY lot is ₹16.3L (65 × 25,005).
- An **ETF short cannot be held overnight** in the Indian cash segment. So BANKBEES
  short is affordable and unavailable for a daily book.

### Where breadth changed the answer

| Block | Target | n | IC | t (moving-block) |
|---|---|---:|---:|---:|
| TRAIN | raw | 1,764 | +0.0188 | **+3.17** |
| TRAIN | residual | 1,517 | +0.0159 | **+2.40** |
| TEST | raw | 703 | +0.0135 | +1.35 |
| TEST | **residual** | 703 | +0.0075 | **+0.75** |

The signal decays out of sample, and **residual IC is now below raw IC** (+0.0075 vs
+0.0135) — the reverse of Phase 0, where hedging had *improved* the signal. On 96
names rather than 12, hedging takes away more than it cleans.

That is Phase 0's finding being corrected by breadth, and the wide panel is the one to
believe. Phase 0's 12-name panel had already been flagged as too narrow to measure a
small effect.

---

## What this closes, and what survives

**Closed:** short-horizon cross-sectional reversion on Indian large caps as a
standalone book, at any capital that can be modelled here.

**Not refuted:**

- **The hedge mechanism works** — 54% idiosyncratic variance, stable enough beta, and
  a hedge that does not delete signal information. What is missing is a signal, and
  this phase shows it must be a **low-turnover** one. The structure is not the problem.
- **Rare-event signals remain open.** A trigger firing on ~3% of name-days has low
  turnover by construction, which is exactly the property this phase proves is
  required. That is a different design from a 5-day decile rotation and is not tested
  here.

> **The honest conclusion:** the problem was never the hedge. It is that the Indian
> cost floor — STT 10 bps sell-side and statutory, plus a flat DP charge — makes any
> weekly-turnover cross-sectional book uneconomic at retail capital. Anything built on
> this structure has to hold positions for **months, not days**.

---

## Reproduce

```bash
git clone https://github.com/masa12012004/index-dispersion-hedge-research.git
cd index-dispersion-hedge-research
pip install -r requirements.txt

python phase0_structure.py                      # ₹1L default
python phase0_structure.py --capital 2000000    # what changes at ₹20L
python phase1_reversion.py                      # the gated run
```

**Data is not redistributed here.** Both phases read daily NSE bars for the Nifty 100
constituents from a sibling data directory; set `DISPERSION_DATA_DIR` or place
per-ticker CSVs in `data/1D/`. 4 of the 100 listed names had no usable file (ENRIN,
TATACAP, TMCV, VAML).

The committed `results/`, `phase1_results/` and `logs/` hold every gate output, so all
the numbers above are checkable without re-running anything. The two figures are
generated from those committed CSVs.

---

## Limitations

1. **Index membership is current, not point-in-time.** The long-only and index figures
   are upper bounds. Note that this cuts **against** the strategy conclusion, not for
   it — the benchmark the strategy already loses to is itself flattered.
2. **Index level is an ETF proxy** (NIFTYBEES / BANKBEES), because the data source
   serves no spot index. Both proxies were validated against the live front-month
   future and clear a ≥0.95 correlation bar — BANKBEES 0.9893, NIFTYBEES 0.9874 — but
   on only n = 49 observations, since only live futures exist.
3. **Two phases, not a full programme.** Phase 1 stopped the project. Nothing here is
   a complete strategy, and nothing was tuned after the gates were read.
4. **Slippage is a 10 bps-per-side assumption**, not measured fills. It is the softest
   number in the cost model — though at a 6× gap it would have to be wrong by an
   implausible margin to matter.
5. **The G3 null specification is faulty**, as documented above. It is left as it ran
   rather than retrofitted.

### What I would check first, as a reviewer

**(a)** Whether the 5.2 bps gross edge is itself inside its own standard error — the
report gives the point estimate but not a confidence interval on the *gross* figure,
and at that magnitude it may not be distinguishable from zero either. **(b)** Whether
the TRAIN-block residual t of +2.40 survives the same moving-block correction at the
same block length, or whether the train/test decay is partly a bootstrap artefact.
**(c)** The 10 bps slippage assumption against actual mid-cap NSE fills at ₹2L
position size, which is the one input that could move the cost bar.

---

## Repository layout

```
.
├── phase0_structure.py        hedge affordability, beta decomposition and stability,
│                              residual-IC screen across candidate signals
├── phase1_reversion.py        the gated run: cost gate first, then IC, books, nulls
├── PHASE0_REPORT.md           structure validated, signal missing
├── PHASE1_REPORT.md           3 of 4 gates fail — the full write-up
├── ORIGINAL_README.md         the project's own notes as written during the work
├── figures/                   generated from the committed CSVs
├── results/                   Phase 0 gate outputs
│   ├── gate0_hedge_affordability.csv   gate1_beta_decomposition.csv
│   ├── gate2_beta_stability.csv        gate3_residual_ic.csv
│   └── proxy_validation.csv            phase0_summary.json
├── phase1_results/            Phase 1 gate outputs
│   ├── gate1_residual_ic.csv           raw vs residual IC, both blocks
│   ├── books_performance.csv           gross and net for all four books
│   ├── gate3_random_null.csv           100 random-basket draws
│   ├── robustness_grid.csv             k × hold net Sharpe
│   └── phase1_summary.json             machine-readable gate verdicts
└── logs/phase1_final.log      full console output of the recorded run
```

## License

MIT — see [LICENSE](LICENSE).

**Not investment advice.** The project's own verdict is STOP. Gates were fixed before
results were read, and the G3 specification fault is recorded rather than retrofitted.
