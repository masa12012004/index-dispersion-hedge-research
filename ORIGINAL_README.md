# indexHedgeDispersion — index-hedged Indian bank book

**The idea:** hold the Nifty Bank constituents on a 1D timeframe and hedge the
index exposure against NIFTY / BANK NIFTY, so the return comes from *which*
banks are held rather than from bank-sector direction.

This is the original proposal, tested on its own terms. It is **not**
`bankNiftyCubic` — that folder used this idea as a vehicle for the Schmidhuber
cubic trend signal, and the cubic was refuted (see
`../bankNiftyCubic/phase2b_results/PHASE2B_REPORT.md`). The hedge question was
never tested there and is independent of it.

## STATUS (2026-11-08): Phase 1 run. STOP — do not deploy.

Phase 1 (`phase1_reversion.py`, Nifty 100, 96 names) tested the lead signal from
Phase 0 — short-horizon reversion on residual returns — with the cost gate
applied first. **3 of 4 gates FAIL.** Full detail in `PHASE1_REPORT.md`.

| Gate | Test | Result |
|---|---|:---:|
| G1 | residual IC \|t\|>2 OOS, wide panel | **FAIL** — t=+0.75 (train +2.40) |
| G2 | hedged book net return >0, Sharpe >0.30 | **FAIL** — −8.26%, −0.64 |
| G3 | beats random-basket null at p95 | PASS — but the null is −1.31; weak evidence |
| G4 | gross edge ≥ 2x round-trip cost | **FAIL** — **0.16x** |

**The cost floor killed it by a factor of six:** gross edge 5.2 bps per round
trip against 33.0 bps of cost. At hold=5 that is 50 round trips/yr = **16.6%
annual drag**. The hedged book turns +9.58% gross into **−8.26% net**, while
buying NIFTYBEES returned +6.83% at a better Sharpe and half the drawdown.

The robustness grid is negative in 13 of 15 cells and improves monotonically as
turnover falls — a cost artefact, not a signal.

**What survives:** the hedge *mechanism* (Phase 0's measurements stand), and the
conclusion that any book on this structure must be **low-turnover** — hold
months, trade on rare triggers. A weekly decile rotation is uneconomic at retail
capital in India because STT (10 bps, sell-side, statutory) plus flat DP sets
the floor.

Note: ₹1L pays **47.6 bps** per round trip vs ₹20L's 33.0 bps, purely because DP
is a flat ₹15.34. A small book is not a scaled-down large one.

## Phase 0 (2026-11-08): 3 of 4 gates pass.

| Gate | Question | Result |
|---|---|:---:|
| 0 | hedge affordable? | PASS on ETF, **not implementable at ₹1L** — see report §1 |
| 1 | enough idiosyncratic variance? | **PASS** — median 54% idio, 29.7% idio vol ann |
| 2 | beta stable enough to size? | **PASS** — median rolling-beta IQR 0.281 |
| 3 | signal predicts *residual* returns? | **FAIL** — no signal clears \|t\|>2 OOS |

**The hedge thesis is confirmed; the signal is missing.** Residual IC is 0.75-1.14x
raw IC across 9 of 10 signal/block cells, so hedging does **not** delete the
edge — the information is genuinely idiosyncratic. For 5-day reversal in the
train block, hedging *improved* the IC (resid/raw = 1.07). What fails is that no
signal tested has out-of-sample power. That is the inverse of `bankNiftyCubic`,
where the signal shape itself was refuted.

**Two hard constraints found on day one:**

- A futures hedge needs **~₹20L+** equity. One BANKNIFTY lot is ₹17.7L notional
  (30 x 58,984); one NIFTY lot is ₹16.3L (65 x 25,005).
- An ETF short **cannot be held overnight** in the Indian cash segment. So
  BANKBEES short is affordable and unavailable for a 1D book.

Net: at ₹1L this runs unhedged, or waits for capital, or hedges with a
BANKNIFTY put (different instrument, own gates).

**The lead signal is 5-day reversal**, not momentum — strongest in both blocks
(train t=+3.70 residual, test t=+1.45), and it converges with two independent
findings already on disk (`bankNiftyCubic` Phase 2b left-tail reversion in 3/3
panels; `IndexLiterature`'s push-response paper).

Read `PHASE0_REPORT.md` before building anything. §5 fixes what Phase 1 must be
and the stop conditions.

## Running it

```
cd index-dispersion-hedge-research
python phase0_structure.py                      # ₹1L default
python phase0_structure.py --capital 2000000    # what changes at ₹20L
```

Reads `../bankNiftyCubic/data/1D` (already fetched from IIFL). Nothing is
re-fetched; no token needed.

## Index data

IIFL serves no spot NIFTY / NIFTY BANK, so index level is an ETF proxy. Both
proxies were validated against the live front-month future and **pass the ≥0.95
correlation bar**: BANKBEES 0.9893, NIFTYBEES 0.9874 (n=49 — only live futures
exist). Full constraint list in `../bankNiftyCubic/meta/INDEX_NOTE.md`.

## Caveat that applies to every number here

Index membership is **current, not point-in-time** — the 12 names are today's
Nifty Bank. `cncZerodhaTrading` measured a *random* basket from its survivor
universe at Sharpe 0.84 against an expected ~0. Every figure in this folder is
an upper bound until membership is rebuilt from NSE constituent archives.

Not investment advice.
