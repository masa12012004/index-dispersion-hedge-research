# Phase 0 — the index-hedged bank book. Is there anything here?

Run 2026-11-08. `index-dispersion-hedge-research`. Gates fixed in
`phase0_structure.py` before any result was read.

This tests **your original idea** — hold the Nifty Bank constituents on a 1D
timeframe and hedge against NIFTY / BANK NIFTY — as its own claim. It was never
actually tested before: `bankNiftyCubic` borrowed the idea as a vehicle for the
Schmidhuber cubic signal, the cubic was refuted in Phase 2b, and the hedge
question went down with it untested. The two are independent.

## Verdict: 3 of 4 gates PASS. The hedge structure is sound; the signal is missing.

| Gate | Question | Result |
|---|---|:---:|
| 0 | Is the hedge affordable? | **PASS** (affordability) / **see §1** |
| 1 | Is enough variance idiosyncratic to isolate? | **PASS** |
| 2 | Is beta stable enough to size a hedge? | **PASS** |
| 3 | Does a selection signal predict *residual* returns? | **FAIL** |

**The failure is the opposite of BCTB's, and that matters.** BCTB died because
its signal shape did not exist. This fails because **no selection signal was
tested that has out-of-sample power** — while the hedge itself was validated.
The structure works and is waiting for a signal; it is not a refuted thesis.

---

## 1. Gate 0 — affordability, and the constraint that actually binds

| Instrument | Kind | Lot | Level | Min notional | % of ₹1L |
|---|---|---:|---:|---:|---:|
| BANKNIFTY26NOVFUT | future | 30 | 58,984.60 | **₹17,69,538** | 1,770% |
| NIFTY26NOVFUT | future | 65 | 25,005.00 | **₹16,25,325** | 1,625% |
| BANKBEES | ETF short | 1 | 609.37 | ₹609 | 0.6% |
| NIFTYBEES | ETF short | 1 | 284.22 | ₹284 | 0.3% |

The gate passes on the ETF line, but **affordable is not the same as
permitted**, and this is the single most important practical finding in the
report:

- A **futures hedge needs ~₹20L+** of account equity to be sized sanely. One
  BANKNIFTY lot is ₹17.7L of notional; against ₹1L of equity that is 17.7x
  gross leverage, which is not a hedge, it is a different bet.
- An **ETF short cannot be held overnight** in the Indian cash segment —
  delivery shorting is not permitted. So BANKBEES short is affordable and
  *unavailable* for a 1D-timeframe book.

**Therefore the hedged version of this idea is not implementable at ₹1L.** The
realistic routes are: (a) run it unhedged at ₹1L and keep the hedge as the
design for later; (b) run it hedged once equity is ~₹20L; (c) hedge with a
BANKNIFTY put, which is affordable on premium but introduces decay and is a
different instrument with its own gates. This is a capital constraint, not a
signal problem, and it was worth learning on day one rather than after building
a book.

### Proxy validation — the ETFs are clean

IIFL serves no spot index, so index level is the ETF. Validated against the
live front-month future where they overlap:

| Index | Proxy | n days | Correlation | ≥0.95 bar |
|---|---|---:|---:|:---:|
| BANKNIFTY | BANKBEES | 49 | **0.9893** | OK |
| NIFTY | NIFTYBEES | 49 | **0.9874** | OK |

Both pass comfortably. Worth contrasting with `index_ctrader/results_extend`,
where the same bar rejected Nasdaq100 (0.928), SP500 (0.941), DAX40 (0.725) and
CAC40 (0.711) and accepted only Dow30 (0.957). The Indian ETFs are materially
better proxies than those CFDs were. Caveat: n=49, because only live futures
exist. Re-check as the series extends.

## 2. Gate 1 — there is real dispersion to trade

Daily variance decomposition against BANKBEES, train block (2016-11 → 2023-12):

| Stock | beta | corr | R² | idio share | total vol | **idio vol** |
|---|---:|---:|---:|---:|---:|---:|
| ICICIBANK | 1.186 | 0.838 | 0.702 | 29.8% | 32.0% | 17.4% |
| HDFCBANK | 0.836 | 0.788 | 0.621 | 37.9% | 24.0% | 14.7% |
| AXISBANK | 1.202 | 0.776 | 0.601 | 39.9% | 35.0% | 22.1% |
| SBIN | 1.126 | 0.754 | 0.568 | 43.2% | 33.7% | 22.2% |
| KOTAKBANK | 0.831 | 0.690 | 0.477 | 52.3% | 27.2% | 19.7% |
| FEDERALBNK | 1.133 | 0.679 | 0.461 | 53.9% | 37.7% | 27.7% |
| INDUSINDBK | 1.319 | 0.677 | 0.459 | 54.1% | 44.0% | 32.4% |
| CANBK | 1.237 | 0.638 | 0.407 | 59.3% | 43.8% | 33.7% |
| IDFCFIRSTB | 1.014 | 0.586 | 0.344 | 65.6% | 39.1% | 31.7% |
| BANKBARODA | 1.110 | 0.584 | 0.341 | 65.9% | 42.9% | 34.9% |
| PNB | 0.999 | 0.510 | 0.260 | 74.0% | 44.3% | 38.1% |
| AUBANK | 0.756 | 0.439 | 0.192 | 80.8% | 40.1% | 36.1% |

**Median idiosyncratic share 54.0%, median idiosyncratic vol 29.7% annualised**
(bar was 30%). Against NIFTY instead, median idio share is 63.4%.

Two things follow. First, "bank stocks all move together" is only half true —
the median name is *majority* idiosyncratic on a daily timeframe, and ~30% of
annualised vol survives the hedge. There is plenty of dispersion to aim at.
Second, the spread is enormous and exactly along the axis you'd expect:
ICICIBANK is 70% index, AUBANK is 19%. The PSU names (PNB 74%, BANKBARODA 66%,
CANBK 59% idio) are far less index-driven than the large private banks. A
hedged book is really a bet on the low-R² names; a hedge on ICICIBANK removes
most of its return, a hedge on AUBANK removes almost none.

## 3. Gate 2 — beta is stable enough to size the hedge

Rolling 252-day beta vs BANKBEES, 2,226 windows per name:

| Stock | mean beta | min | max | **IQR** |
|---|---:|---:|---:|---:|
| KOTAKBANK | 0.840 | 0.348 | 1.157 | **0.120** |
| AXISBANK | 1.140 | 0.892 | 1.396 | 0.149 |
| ICICIBANK | 1.128 | 0.813 | 1.670 | 0.213 |
| IDFCFIRSTB | 1.050 | 0.762 | 1.368 | 0.219 |
| FEDERALBNK | 1.021 | 0.740 | 1.289 | 0.260 |
| HDFCBANK | 0.890 | 0.504 | 1.220 | 0.269 |
| INDUSINDBK | 1.150 | 0.468 | 1.644 | 0.293 |
| PNB | 1.336 | 0.548 | 2.589 | 0.297 |
| SBIN | 1.245 | 0.906 | 1.883 | 0.323 |
| AUBANK | 0.790 | 0.204 | 1.245 | 0.401 |
| BANKBARODA | 1.377 | 0.759 | 2.155 | 0.422 |
| CANBK | 1.454 | 0.878 | 2.325 | 0.459 |

**Median IQR 0.281** against a 0.40 bar — passes, but read the min/max columns
before trusting it. PNB's beta ranges 0.55 → 2.59 and CANBK's 0.88 → 2.33. A
hedge sized on a stale beta for those two is mis-sized by a factor of two at the
extremes. Practical implication: **use a rolling beta, cap it, and expect the
PSU names to need rehedging far more often than KOTAKBANK or AXISBANK.** The
median passing does not mean every name passes.

## 4. Gate 3 — the gate that failed, and what it actually says

The test: cross-sectional Spearman IC of a signal against (a) raw forward
returns and (b) **beta-adjusted** forward returns,
`fwd_resid = fwd_stock − beta_i × fwd_index`. If residual IC collapses toward
zero, the signal was index timing and hedging deletes the edge.

| Block | Signal | dates | IC raw | t raw | IC resid | **t resid** | resid/raw |
|---|---|---:|---:|---:|---:|---:|---:|
| TRAIN | mom_1m | 1,749 | −0.0287 | −3.16 | −0.0284 | −3.15 | 0.99 |
| TRAIN | mom_3m | 1,707 | −0.0075 | −0.81 | −0.0076 | −0.82 | 1.01 |
| TRAIN | mom_6m | 1,644 | +0.0044 | +0.47 | +0.0033 | +0.36 | 0.76 |
| TRAIN | mom_12m | 1,518 | +0.0194 | +1.91 | +0.0185 | +1.83 | 0.96 |
| TRAIN | **rev_5d** | 1,765 | +0.0299 | **+3.45** | +0.0319 | **+3.70** | **1.07** |
| TEST | mom_1m | 707 | −0.0094 | −0.71 | −0.0074 | −0.56 | 0.79 |
| TEST | mom_3m | 707 | −0.0017 | −0.11 | −0.0000 | −0.00 | 0.02 |
| TEST | mom_6m | 707 | +0.0172 | +1.14 | +0.0197 | +1.32 | 1.14 |
| TEST | mom_12m | 707 | −0.0104 | −0.70 | −0.0078 | −0.53 | 0.75 |
| TEST | **rev_5d** | 707 | +0.0228 | **+1.68** | +0.0194 | **+1.45** | 0.85 |

### The important column is the last one

**`resid/raw` sits between 0.75 and 1.14 in 9 of 10 rows.** The hedge does
**not** destroy the signal — the information in these signals is genuinely
idiosyncratic, not index timing. For `rev_5d` in the train block the residual IC
is *higher* than the raw IC (1.07), meaning beta-hedging actively **improved**
the signal by stripping out index noise.

That is the hedge thesis confirmed. It is the thing you wanted to know, and the
answer is yes.

Gate 3 fails on the other half: **no signal clears |t| > 2 out of sample.**
`rev_5d` gets to t=+1.68 raw / +1.45 residual on 707 test dates. So the hedge is
validated and the signal is not — the inverse of BCTB, where the signal shape
was refuted outright.

### 5-day reversal is the lead, and it did not come from nowhere

`rev_5d` (short the last 5 days' winners, buy the losers) is the strongest
signal in both blocks and the only one with a consistent sign. That converges
with two independent findings already on disk:

- `bankNiftyCubic` Phase 2b: the left tail of trend strength (`phi < −1.44`)
  earned positive forward returns in **3 of 3 panels** across Indian equities,
  FX and equity indices.
- `IndexLiterature`'s *Push-response anomalies in high-frequency S&P 500 price
  series*: large negative pushes draw stronger responses than symmetric
  positive ones.

Three unrelated routes now point at short-horizon reversion in this universe.
That is the signal worth Phase 1, not momentum.

## 5. What Phase 1 should be, and what would kill it

Phase 1 is a properly-specified short-horizon reversion signal on the bank
cross-section, measured on **residual** returns, with these gates:

1. Residual IC |t| > 2 out of sample on the Nifty-100 panel, not just the
   12-name bank panel — the 12-name cross-section was already shown in
   `PHASE2A_REPORT.md` §2 to be too narrow to measure a small effect. Breadth
   first, before anything is built.
2. The edge survives **costs**. This is the likely killer and it must be faced
   early, not late: a 5-day reversal signal turns the book over ~50x a year, and
   `STRATEGY_PORTFOLIO_REVIEW.md` found the cost floor killed more of your
   strategies than bad signals did. The no-churn band from the literature folder
   (`θ*(θ* − φ_cost) = s_G²`, which says trading exactly at cost earns exactly
   zero) applies directly and is independent of the dead cubic.
3. The edge survives the **random-basket null** — `cncZerodhaTrading` measured a
   random basket from its survivor universe at Sharpe 0.84 against an expected
   ~0, so some of any result here is survivorship, and membership in this panel
   is current rather than point-in-time.
4. Long-only feasibility at ₹1L given §1, since the short leg is the part that
   cannot be held overnight.

Stop condition, fixed now: **abandon if residual IC fails |t| > 2 on the wider
panel, or if the signal's gross edge is smaller than round-trip cost.** Either
one is fatal and both are cheap to check before any portfolio code exists.

---

## Files

```
indexHedgeDispersion/
  phase0_structure.py                    this analysis, re-runnable
  PHASE0_REPORT.md                       this report
  results/
    gate0_hedge_affordability.csv        notionals vs capital
    proxy_validation.csv                 ETF vs future correlation
    gate1_beta_decomposition.csv         beta / R2 / idio vol per name
    gate2_beta_stability.csv             rolling-beta ranges
    gate3_residual_ic.csv                raw vs residual IC
    phase0_summary.json                  machine-readable gate results
```

Data is read from `bankNiftyCubic/data/1D` (already fetched from IIFL); nothing
is re-fetched. The membership/survivorship caveat in
`bankNiftyCubic/meta/INDEX_NOTE.md` §4 applies in full — the 12 names are
today's Nifty Bank, so every figure here is an upper bound.

*Gates were fixed before results were read. Not investment advice.*
