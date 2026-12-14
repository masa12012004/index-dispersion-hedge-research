# Phase 1 — short-horizon reversion on residual returns. Verdict: STOP.

Run 2026-11-08. `phase1_reversion.py`, Nifty 100 (96 usable names),
train ≤ 2023-12-31, test 2024-01 → 2026-11 (708 sessions). Gates and the
pre-registered spec (k=5, hold=5, n_pick=10) were fixed in the script before
any result was read.

## Verdict: 3 of 4 gates FAIL. Do not deploy, and do not tune.

| Gate | Test | Result |
|---|---|:---:|
| G1 | residual IC \|t\| > 2 OOS on the wide panel | **FAIL** — t = +0.75 |
| G2 | hedged book net return > 0, net Sharpe > 0.30 | **FAIL** — −8.26%, −0.64 |
| G3 | beats the random-basket null at p95 | PASS — but see §5 |
| G4 | gross edge ≥ 2× round-trip cost | **FAIL** — **0.16×** |

**The cost floor is what killed it, by a factor of six.** This is the third
time in this program that the cost floor, not the signal, has been the binding
constraint — `STRATEGY_PORTFOLIO_REVIEW.md` recorded it as one of the three
cross-cutting patterns, and Phase 1 was explicitly ordered to face it first for
that reason. It did, and it took one run instead of a built book.

---

## 1. The cost gate, printed before any return was computed

This is the output the script produces *before* it looks at performance, so the
bar is set independently of whether the strategy clears it:

| Capital | Position size | Round trip | of which DP |
|---:|---:|---:|---:|
| ₹1,00,000 | ₹10,000 | **47.6 bps** | 15.3 bps |
| ₹5,00,000 | ₹50,000 | 35.3 bps | 3.1 bps |
| ₹20,00,000 | ₹2,00,000 | **33.0 bps** | 0.8 bps |
| ₹1,00,00,000 | ₹10,00,000 | 32.4 bps | 0.2 bps |

Model: delivery (CNC) equity, STT 0.1% **sell side only**, exchange 0.00297%,
SEBI 0.0001%, stamp 0.015% buy, 18% GST on brokerage+exchange+SEBI, DP ₹15.34
flat per scrip per sale, slippage 10 bps per side.

At hold=5 that is **50.4 round trips a year → 16.6% annual cost drag** on the
whole book at ₹20L. The signal had to clear **33.0 bps gross per 5-day holding
period** just to break even.

**A ₹1L book is not a scaled-down ₹20L book.** ₹1L pays 44% more per round trip
than ₹20L for identical trades, entirely because DP is a flat ₹15.34 rather
than a percentage. On a ₹10,000 position that single fee is 15.3 bps — about
half the total cost. Any high-turnover design is structurally worse at small
capital, and no amount of signal improvement changes that.

## 2. Gate 4 — the margin of safety, and the number that decides the project

```
gross LS edge per round trip =   5.2 bps
round-trip cost              =  33.0 bps
ratio                        =   0.16x      (bar 2.0x)
```

The signal is worth about **one sixth** of what it costs to harvest. Not
marginal — off by a factor of six. There is no execution improvement, broker
change or slippage assumption that closes a 6x gap: zero brokerage is already
assumed, and STT alone (10 bps, statutory, sell-side) is twice the gross edge.

## 3. Gate 1 — breadth changed the answer, which is why it was ordered first

| Block | Target | dates | IC | t (moving-block) |
|---|---|---:|---:|---:|
| TRAIN | raw | 1,764 | +0.0188 | **+3.17** |
| TRAIN | residual | 1,517 | +0.0159 | **+2.40** |
| TEST | raw | 703 | +0.0135 | +1.35 |
| TEST | **residual** | 703 | +0.0075 | **+0.75** |

Two things to record honestly:

1. **The signal decays out of sample** — residual t falls +2.40 → +0.75. The
   train block is where the reversion lived.
2. **Residual IC is now *below* raw IC** (+0.0075 vs +0.0135), the reverse of
   Phase 0, where residual/raw was 0.75–1.14 and for `rev_5d` the hedge
   *improved* the signal (1.07). On 96 names rather than 12, hedging takes away
   more than it cleans.

That second point is the Phase 0 finding being corrected by breadth. Phase 0's
12-name panel was already flagged as too narrow to measure a small effect
(`PHASE2A_REPORT.md` §2 made the same point about the same panel), and the wide
panel disagrees with it. The wide panel is the one to believe.

t-stats use a moving-block bootstrap with block = hold, for the reason recorded
in `bankNiftyCubic/phase2b_results/PHASE2B_REPORT.md` §2: with overlapping
5-day forward windows, i.i.d. date resampling inflated t-stats ~3x there. Had
that bug still been in place, G1 would have read t ≈ +2.3 and **passed**.

## 4. The books — healthy gross, negative net, every variant

| Block | Book | gross ann | **net ann** | net vol | **net Sharpe** | net maxDD | cost drag |
|---|---|---:|---:|---:|---:|---:|---:|
| TRAIN | LS | −1.46% | −15.80% | 9.14% | −1.73 | −68.4% | 14.34% |
| TRAIN | HEDGED | +11.67% | −5.88% | 14.96% | −0.39 | −54.9% | 17.55% |
| TRAIN | LONGONLY | +26.76% | +12.23% | 23.93% | +0.51 | −59.1% | 14.54% |
| TRAIN | INDEX | +15.76% | +15.76% | 15.47% | **+1.02** | −36.3% | 0% |
| TEST | LS | +2.64% | −11.95% | 8.14% | −1.47 | −30.9% | 14.59% |
| TEST | **HEDGED** | +9.58% | **−8.26%** | 12.94% | **−0.64** | −31.7% | 17.84% |
| TEST | LONGONLY | +20.71% | +5.89% | 19.60% | +0.30 | −26.7% | 14.82% |
| TEST | INDEX | +6.83% | +6.83% | 12.37% | **+0.55** | −15.2% | 0% |

Mean hedge beta on the long basket was 1.195, so the hedge was doing real work
— the basket genuinely carried above-market beta.

The decisive comparison is the last two rows of each block. **The hedged book
turns a +9.58% gross into −8.26% net, while simply holding NIFTYBEES returns
+6.83% at a better Sharpe and less than half the drawdown.** Even the
unhedged long-only version (+5.89% net, Sharpe 0.30) loses to buying the index
and doing nothing. Nothing here beats the benchmark after costs in either block.

`LS` is reported for reference only — the short leg cannot be held overnight in
the Indian cash segment, so it was never tradable (`PHASE0_REPORT.md` §1).

## 5. Gate 3 passed, and it is the weakest evidence in the report

| | Sharpe |
|---|---:|
| random-basket null, mean | −1.313 |
| null, p50 | −1.341 |
| null, p95 | −0.839 |
| **signal** | **−0.639** |

The signal sits at the 99th percentile of the null, so G3 passes as written.
But the null is itself deeply negative, because the null pays the same 16.6%
cost drag. **Beating a null that loses 1.3 Sharpe by losing only 0.64 is not an
edge** — it means the signal picks slightly better than random while both are
drowned by costs. The gate was badly specified: it should have required the
signal to beat the null *and* clear zero. Recording that as a gate-design fault
rather than quietly treating the PASS as support.

## 6. Robustness — the grid shows a cost artefact, not a signal

Net hedged Sharpe, TEST block (reported after the fact; the pre-registered spec
k=5/hold=5 was **not** re-chosen from this table):

| k \ hold | 2 | 5 | 10 |
|---|---:|---:|---:|
| 2 | −1.91 | −0.79 | −0.10 |
| 3 | −1.42 | −0.72 | −0.20 |
| 5 | −1.46 | **−0.64** | −0.16 |
| 10 | −1.09 | −0.52 | −0.05 |
| 21 | −0.47 | +0.00 | **+0.10** |

**Negative in 13 of 15 cells; median −0.519.** The pattern is the diagnosis:
Sharpe improves monotonically as `hold` rises and as `k` lengthens — that is,
*the less you trade, the better it does*, converging on zero rather than on
something positive. The best cell (+0.10) is the slowest one and is still worse
than holding the index.

A grid whose gradient points entirely at "trade less" is measuring the cost
model, not a signal. If the edge were real, some fast cell would show it
surviving.

## 7. What this settles, and what is now closed

**Closed:** short-horizon cross-sectional reversion on Indian large caps, as a
standalone book, at any capital I can model. The gross edge is 0.16× costs.
This also closes the lead that Phase 0 identified, and with it the last
candidate signal for the hedged-dispersion structure.

**Still true, and not refuted by this:**

- The **hedge mechanism** works as Phase 0 measured it — 54% idiosyncratic
  variance, stable enough beta, and a hedge that does not delete signal
  information. What is missing is a signal, and this phase shows it must be a
  **low-turnover** one. The structure is not the problem.
- The **left-tail reversion** result from `bankNiftyCubic` Phase 2b (positive in
  3 of 3 panels) is a *rare-event* signal — `phi < −1.44` fires on ~3% of
  name-days. A signal that fires rarely has low turnover by construction, which
  is exactly the property this phase proves is required. **That is a different
  design from a 5-day decile rotation and is not tested by this report.**

**The honest conclusion about the idea you proposed:** the hedging structure is
sound and measured. Its problem was never the hedge — it is that the Indian
cost floor (STT 10 bps sell-side, statutory, plus flat DP) makes any
weekly-turnover cross-sectional book uneconomic at retail capital. Anything
built on this structure has to hold positions for months, not days.

**Next, if anything:** the only route this report leaves open is a low-turnover
version — hold ≥ 60 days, trade on rare triggers rather than a rotation
schedule, and set the cost gate *first* as it was here. The `etfrebalancing`
book already operates in that regime and is the thing in this program that
actually works (Sharpe 1.0–1.37). The honest recommendation is to put `phi`
into that book as a momentum input rather than build a fourth folder.

---

## Files

```
indexHedgeDispersion/
  phase1_reversion.py                 this analysis, re-runnable
  PHASE1_REPORT.md                    this report
  logs/phase1_final.log               full console output of the recorded run
  phase1_results/
    gate1_residual_ic.csv             raw vs residual IC, both blocks
    books_performance.csv             gross/net for all four books
    gate3_random_null.csv             100 random-basket draws
    robustness_grid.csv               k x hold net Sharpe
    phase1_summary.json               machine-readable gates
```

Reads `../bankNiftyCubic/data/1D`; nothing re-fetched. 4 of 100 listed Nifty-100
names had no usable file (ENRIN, TATACAP, TMCV, VAML).

**Caveat applying to every number:** index membership is current, not
point-in-time, so the long-only and index figures are upper bounds
(`bankNiftyCubic/meta/INDEX_NOTE.md` §4). This cuts *against* the strategy
conclusion, not for it — the benchmark it already loses to is itself flattered.

*Gates fixed before results were read. The G3 specification fault in §5 is
recorded rather than retrofitted. Not investment advice.*
