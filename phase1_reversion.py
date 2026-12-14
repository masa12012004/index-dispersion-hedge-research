"""Phase 1 -- short-horizon reversion on RESIDUAL returns, with costs first.

Phase 0 established: the hedge does not delete the signal (residual IC is
0.75-1.14x raw IC), there is 54% idiosyncratic variance to isolate, beta is
stable enough to size -- but no signal cleared |t|>2 out of sample on the
12-name bank panel. `PHASE0_REPORT.md` §5 fixed what Phase 1 must be:

  1. breadth  -- Nifty 100, not 12 banks (PHASE2A_REPORT.md §2 showed a
                 12-name cross-section cannot measure a small effect)
  2. costs    -- faced up front, not after a backtest. A 5-day signal turns
                 the book over ~50x/yr and STRATEGY_PORTFOLIO_REVIEW.md found
                 the cost floor killed more of these strategies than bad
                 signals did.
  3. residual -- the target is beta-adjusted forward return, with a LAGGED
                 rolling beta (a full-sample beta would leak).
  4. feasible -- the short leg cannot be held overnight in the Indian cash
                 segment, so the implementable book is long basket + short
                 index future.

GATES, fixed here before any result is read:

  G1  residual IC: |t| > 2 out of sample, moving-block bootstrap (block=hold)
  G2  the implementable HEDGED book has net-of-cost OOS return > 0 AND
      net Sharpe > 0.3
  G3  it beats the random-basket null at the 95th percentile of 400 draws
      (cncZerodhaTrading measured a random survivor basket at Sharpe 0.84
      against an expected ~0, so this null is not a formality)
  G4  margin of safety: gross edge per round trip >= 2x round-trip cost

STOP CONDITION (from PHASE0_REPORT.md §5, quoted): "abandon if residual IC
fails |t| > 2 on the wider panel, or if the signal's gross edge is smaller
than round-trip cost."

Books reported:
  LS   long top decile / short bottom decile      reference only, NOT tradable
                                                  overnight in India
  HEDGED long top decile, short index at basket    THE IMPLEMENTABLE BOOK
       beta (needs ~Rs 20L, see PHASE0 §1)
  LONGONLY long top decile, unhedged               what Rs 1L can actually do
  INDEX  buy and hold the index proxy              the benchmark to beat

Usage:
    python phase1_reversion.py
    python phase1_reversion.py --k 5 --hold 5 --capital 2000000
    python phase1_reversion.py --universe bank
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "bankNiftyCubic"
DATA = SRC / "data" / "1D"
N100 = (HERE.parent / "Enhancing Time Series Momentum Strategies" / "data"
        / "meta" / "nifty100_constituents.csv")
OUT = HERE / "phase1_results"

INDEX_PROXY = "NIFTYBEES"
BETA_WIN = 252
BETA_CLIP = (0.2, 2.5)
SLIP_BPS = 10.0          # per side, same assumption as the cncZerodhaTrading recon
DP_CHARGE = 15.34        # flat Rs per scrip per sell, DP/depository
FUT_RT_BPS = 6.0         # index future round trip, all-in

G1_MIN_T = 2.0
G2_MIN_SHARPE = 0.30
G3_PCTILE = 95
G4_MARGIN = 2.0


# ----------------------------------------------------------------- costs ----
def equity_round_trip_bps(position_value: float) -> float:
    """All-in round-trip cost in bps for ONE delivery (CNC) position.

    Indian cash equity, delivery. The STT asymmetry matters: 0.1% on the sell
    side only. DP is a FLAT rupee charge per scrip per sale, so it is a large
    percentage cost on small positions -- which is exactly why this is
    capital-dependent and why a Rs 1L book is not a scaled-down Rs 20L book.
    """
    buy = 0.0000297 + 0.000001 + 0.00015              # exch + sebi + stamp
    buy += (0.0000297 + 0.000001) * 0.18              # gst on exch+sebi
    sell = 0.001 + 0.0000297 + 0.000001               # STT + exch + sebi
    sell += (0.0000297 + 0.000001) * 0.18
    slip = 2 * SLIP_BPS / 10000.0
    dp = DP_CHARGE / position_value if position_value > 0 else 0.0
    return (buy + sell + slip + dp) * 10000.0


# ------------------------------------------------------------------ data ----
def load(sym):
    f = DATA / f"{sym}.csv"
    if not f.exists():
        return None
    with open(f) as fh:
        has_hdr = "datetime" in fh.readline()
    d = pd.read_csv(f, header=0 if has_hdr else None,
                    names=["datetime", "open", "high", "low", "close", "volume"])
    d["date"] = pd.to_datetime(d["datetime"].astype(str).str.slice(0, 10), errors="coerce")
    d = d.dropna(subset=["date"]).drop_duplicates("date").set_index("date").sort_index()
    s = pd.to_numeric(d["close"], errors="coerce")
    return s[s > 0]


def universe(name):
    if name == "bank":
        return pd.read_csv(SRC / "meta" / "banknifty_constituents.csv")["symbol"].tolist()
    syms = pd.read_csv(N100)["symbol"].astype(str).str.strip().tolist()
    return syms


def build_panel(name):
    syms = universe(name)
    cols = {}
    for s in syms + [INDEX_PROXY]:
        v = load(s)
        if v is not None and len(v) > 400:
            cols[s] = v
    px = pd.DataFrame(cols).sort_index()
    missing = [s for s in syms if s not in px.columns]
    return px, missing


# ------------------------------------------------------- stats machinery ----
def block_boot_t(x: pd.Series, block: int, reps: int = 2000, seed: int = 11):
    """Moving-block bootstrap t-stat of the mean of a serially-dependent series.

    Same correction as bankNiftyCubic/phase2b_crossmarket.py: with overlapping
    h-day forward windows, i.i.d. resampling understates the SE ~3x.
    """
    v = x.dropna().to_numpy(float)
    n = len(v)
    if n < 30:
        return np.nan, np.nan
    block = max(1, min(int(block), n))
    nb = int(np.ceil(n / block))
    offs = np.arange(block)
    rng = np.random.default_rng(seed)
    means = np.empty(reps)
    for i in range(reps):
        st = rng.integers(0, n, size=nb)
        idx = ((st[:, None] + offs[None, :]) % n).ravel()[:n]
        means[i] = v[idx].mean()
    se = means.std(ddof=1)
    return (v.mean() / se if se else np.nan), se


def perf(daily: pd.Series, rf=0.0):
    d = daily.dropna()
    if len(d) < 30:
        return {}
    ann = d.mean() * 252
    vol = d.std(ddof=1) * np.sqrt(252)
    eq = (1 + d).cumprod()
    dd = (eq / eq.cummax() - 1).min()
    return {"ann_return_%": ann * 100, "ann_vol_%": vol * 100,
            "sharpe": (ann - rf) / vol if vol else np.nan,
            "max_dd_%": dd * 100, "n_days": int(len(d)),
            "total_return_%": (eq.iloc[-1] - 1) * 100}


# ---------------------------------------------------------------- engine ----
def run_book(px, sig, beta, idx_ret, hold, n_pick, capital, mask):
    """Staggered-tranche backtest.

    `hold` independent tranches, each rebalanced every `hold` days from its own
    offset, then averaged. This uses every date without creating overlapping
    positions inside a tranche, so the turnover each day is exactly 1/hold of
    the book and the cost charge is directly attributable.

    Returns daily net series for each book plus a turnover/cost record.
    """
    ret = px.pct_change()
    dates = px.index[mask]
    names = [c for c in px.columns if c != INDEX_PROXY]
    pos_value = capital / max(n_pick, 1)
    rt_bps = equity_round_trip_bps(pos_value)

    books = {k: pd.Series(0.0, index=dates) for k in
             ("LS", "HEDGED", "LONGONLY", "INDEX")}
    cost_rec = {k: pd.Series(0.0, index=dates) for k in ("LS", "HEDGED", "LONGONLY")}
    hedge_beta = pd.Series(np.nan, index=dates)

    for off in range(hold):
        rb = dates[off::hold]
        longs = shorts = []
        blong = 1.0
        for i, dt in enumerate(dates):
            if dt in set(rb):
                s = sig.loc[dt].dropna()
                s = s[[c for c in s.index if c in names]]
                if len(s) >= 3 * n_pick:
                    new_l = list(s.nlargest(n_pick).index)
                    new_s = list(s.nsmallest(n_pick).index)
                    turn_l = 1 - len(set(new_l) & set(longs)) / max(len(new_l), 1)
                    turn_s = 1 - len(set(new_s) & set(shorts)) / max(len(new_s), 1)
                    c_lo = turn_l * rt_bps / 10000.0 / hold
                    c_ls = (turn_l + turn_s) / 2 * rt_bps / 10000.0 / hold
                    c_hd = c_lo + FUT_RT_BPS / 10000.0 / hold
                    cost_rec["LONGONLY"].loc[dt] += c_lo
                    cost_rec["LS"].loc[dt] += c_ls
                    cost_rec["HEDGED"].loc[dt] += c_hd
                    longs, shorts = new_l, new_s
                    b = beta.loc[dt, longs].dropna()
                    blong = float(b.mean()) if len(b) else 1.0
                    hedge_beta.loc[dt] = blong
            if not longs:
                continue
            rl = ret.loc[dt, longs].mean()
            rs = ret.loc[dt, shorts].mean() if shorts else 0.0
            ri = idx_ret.loc[dt] if dt in idx_ret.index else 0.0
            rl = 0.0 if not np.isfinite(rl) else rl
            rs = 0.0 if not np.isfinite(rs) else rs
            ri = 0.0 if not np.isfinite(ri) else ri
            books["LONGONLY"].loc[dt] += rl / hold
            books["LS"].loc[dt] += (rl - rs) / 2 / hold
            books["HEDGED"].loc[dt] += (rl - blong * ri) / hold
    books["INDEX"] = idx_ret.reindex(dates).fillna(0.0)

    net = {k: (books[k] - cost_rec[k] if k in cost_rec else books[k]) for k in books}
    return books, net, cost_rec, rt_bps, hedge_beta


def random_null(px, beta, idx_ret, hold, n_pick, capital, mask, draws, seed=5):
    """Same machinery, same turnover, RANDOM picks. The null that matters."""
    rng = np.random.default_rng(seed)
    names = [c for c in px.columns if c != INDEX_PROXY]
    out = []
    for d in range(draws):
        rnd = pd.DataFrame(rng.standard_normal((len(px), len(names))),
                           index=px.index, columns=names)
        _, net, _, _, _ = run_book(px, rnd, beta, idx_ret, hold, n_pick,
                                   capital, mask)
        p = perf(net["HEDGED"])
        if p:
            out.append({"draw": d, "sharpe": p["sharpe"],
                        "ann_return_%": p["ann_return_%"]})
    return pd.DataFrame(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--universe", default="nifty100", choices=["nifty100", "bank"])
    ap.add_argument("--k", type=int, default=5, help="reversion lookback (days)")
    ap.add_argument("--hold", type=int, default=5, help="holding period (days)")
    ap.add_argument("--n-pick", type=int, default=10)
    ap.add_argument("--capital", type=float, default=2000000.0)
    ap.add_argument("--train-end", default="2023-12-31")
    ap.add_argument("--null-draws", type=int, default=400)
    ap.add_argument("--reps", type=int, default=2000)
    a = ap.parse_args()

    OUT.mkdir(exist_ok=True)
    te = pd.Timestamp(a.train_end)
    rep = {"spec": vars(a), "gates": {}}

    px, missing = build_panel(a.universe)
    if INDEX_PROXY not in px.columns:
        sys.exit("index proxy %s missing" % INDEX_PROXY)
    names = [c for c in px.columns if c != INDEX_PROXY]
    print("=" * 78)
    print("PHASE 1  universe=%s  %d names  %s -> %s   k=%d hold=%d n_pick=%d"
          % (a.universe, len(names), px.index[0].date(), px.index[-1].date(),
             a.k, a.hold, a.n_pick))
    print("          capital = Rs %s" % format(int(a.capital), ","))
    if missing:
        print("          [!] %d listed names had no usable file: %s"
              % (len(missing), ", ".join(missing[:8]) + ("..." if len(missing) > 8 else "")))
    print("=" * 78)

    ret = np.log(px / px.shift(1))
    idx_ret_simple = px[INDEX_PROXY].pct_change()

    # ---- lagged rolling beta (no leakage) ----
    print("\n### beta: %d-day rolling, LAGGED one day, clipped to %s" % (BETA_WIN, str(BETA_CLIP)))
    ivar = ret[INDEX_PROXY].rolling(BETA_WIN).var()
    beta = pd.DataFrame(index=px.index, columns=names, dtype=float)
    for n in names:
        cov = ret[n].rolling(BETA_WIN).cov(ret[INDEX_PROXY])
        beta[n] = (cov / ivar).clip(*BETA_CLIP)
    beta = beta.shift(1)

    # ---- signal: k-day reversion, lagged ----
    sig = (-np.log(px[names] / px[names].shift(a.k))).shift(1)

    # ---- cost reality check, BEFORE any performance number ----
    pos_value = a.capital / a.n_pick
    rt_bps = equity_round_trip_bps(pos_value)
    print("\n### COST GATE — stated before any return is computed\n")
    for cap in (100000, 500000, 2000000, 10000000):
        pv = cap / a.n_pick
        print("    capital Rs %-11s position Rs %-9s round trip = %6.1f bps  "
              "(DP alone %5.1f bps)"
              % (format(cap, ","), format(int(pv), ","),
                 equity_round_trip_bps(pv), DP_CHARGE / pv * 10000))
    turns_yr = 252.0 / a.hold
    drag = rt_bps / 10000.0 * turns_yr * 100
    print("\n    at hold=%d: %.1f round trips/yr  ->  annual cost drag = %.2f%% of book"
          % (a.hold, turns_yr, drag))
    print("    the signal must clear %.1f bps GROSS per %d-day holding period"
          % (rt_bps, a.hold))
    rep["cost"] = {"round_trip_bps": rt_bps, "turns_per_year": turns_yr,
                   "annual_drag_%": drag, "position_value": pos_value}

    # ---- G1: residual IC on the wide panel ----
    print("\n### GATE 1 — residual IC, out of sample, moving-block bootstrap\n")
    fwd = np.log(px[names].shift(-a.hold) / px[names]) * 100
    fwd_i = (np.log(px[INDEX_PROXY].shift(-a.hold) / px[INDEX_PROXY]) * 100)
    fwd_res = fwd - beta.mul(fwd_i, axis=0)

    def ic(sig_df, tgt_df, msk):
        rows = []
        s, t = sig_df[msk], tgt_df[msk]
        for dt in s.index:
            m = s.loc[dt].notna() & t.loc[dt].notna()
            if m.sum() >= 20:
                rows.append((dt, s.loc[dt][m].corr(t.loc[dt][m], method="spearman")))
        return pd.Series(dict(rows)).dropna()

    g1rows = []
    for blk, msk in [("TRAIN", px.index <= te), ("TEST", px.index > te)]:
        for lab, tgt in [("raw", fwd), ("residual", fwd_res)]:
            s = ic(sig, tgt, msk)
            t, se = block_boot_t(s, a.hold, a.reps)
            g1rows.append({"block": blk, "target": lab, "n_dates": len(s),
                           "ic_mean": s.mean(), "t_block": t, "se_block": se})
            print("    %-5s %-9s n=%4d  IC=%+.4f  t(block)=%+.2f"
                  % (blk, lab, len(s), s.mean(), t))
    g1 = pd.DataFrame(g1rows)
    g1.to_csv(OUT / "gate1_residual_ic.csv", index=False)
    tst = g1[(g1.block == "TEST") & (g1.target == "residual")].iloc[0]
    gate1 = bool(abs(tst.t_block) > G1_MIN_T)
    rep["gates"]["G1_residual_ic"] = {"PASS": gate1, "ic": float(tst.ic_mean),
                                      "t": float(tst.t_block), "bar": G1_MIN_T}
    print("\n    GATE 1: %s  (|t|=%.2f vs bar %.1f)"
          % ("PASS" if gate1 else "FAIL", abs(tst.t_block), G1_MIN_T))

    # ---- books ----
    print("\n### Books — gross and NET of the cost model above\n")
    allrows = []
    for blk, msk in [("TRAIN", px.index <= te), ("TEST", px.index > te)]:
        books, net, costs, _, hb = run_book(px, sig, beta, idx_ret_simple,
                                            a.hold, a.n_pick, a.capital, msk)
        for k in ("LS", "HEDGED", "LONGONLY", "INDEX"):
            pg, pn = perf(books[k]), perf(net[k])
            if not pn:
                continue
            allrows.append({"block": blk, "book": k,
                            "gross_ann_%": pg.get("ann_return_%"),
                            "net_ann_%": pn["ann_return_%"],
                            "net_vol_%": pn["ann_vol_%"],
                            "net_sharpe": pn["sharpe"],
                            "net_max_dd_%": pn["max_dd_%"],
                            "cost_drag_%": (pg.get("ann_return_%", 0)
                                            - pn["ann_return_%"]),
                            "n_days": pn["n_days"]})
        if blk == "TEST":
            test_net = net
            print("    mean hedge beta on the long basket = %.3f" % hb.dropna().mean())
    bk = pd.DataFrame(allrows)
    bk.to_csv(OUT / "books_performance.csv", index=False)
    print()
    print(bk.to_string(index=False, float_format=lambda x: "%8.2f" % x))

    # ---- G4: margin of safety ----
    print("\n### GATE 4 — margin of safety on the gross edge\n")
    ls_test = bk[(bk.block == "TEST") & (bk.book == "LS")]
    gross_per_trip = (float(ls_test["gross_ann_%"].iloc[0]) / turns_yr * 100
                      if len(ls_test) else np.nan)
    gate4 = bool(np.isfinite(gross_per_trip) and gross_per_trip >= G4_MARGIN * rt_bps)
    print("    gross LS edge per round trip = %.1f bps   |   round-trip cost = %.1f bps"
          % (gross_per_trip, rt_bps))
    print("    ratio = %.2fx   (bar = %.1fx)" % (gross_per_trip / rt_bps if rt_bps else np.nan,
                                                 G4_MARGIN))
    rep["gates"]["G4_margin"] = {"PASS": gate4, "gross_bps_per_trip": gross_per_trip,
                                 "cost_bps": rt_bps, "bar_x": G4_MARGIN}
    print("    GATE 4: %s" % ("PASS" if gate4 else "FAIL"))

    # ---- G2: implementable hedged book, net ----
    hd = bk[(bk.block == "TEST") & (bk.book == "HEDGED")]
    net_ann = float(hd["net_ann_%"].iloc[0]) if len(hd) else np.nan
    net_shp = float(hd["net_sharpe"].iloc[0]) if len(hd) else np.nan
    gate2 = bool(net_ann > 0 and net_shp > G2_MIN_SHARPE)
    print("\n### GATE 2 — the implementable hedged book, net of costs (TEST)\n")
    print("    net annual return = %+.2f%%   net Sharpe = %+.2f   (bars: >0%%, >%.2f)"
          % (net_ann, net_shp, G2_MIN_SHARPE))
    rep["gates"]["G2_hedged_net"] = {"PASS": gate2, "net_ann_%": net_ann,
                                     "net_sharpe": net_shp, "bar_sharpe": G2_MIN_SHARPE}
    print("    GATE 2: %s" % ("PASS" if gate2 else "FAIL"))

    # ---- G3: random-basket null ----
    print("\n### GATE 3 — random-basket null, %d draws, same turnover and costs\n"
          % a.null_draws)
    nullp = random_null(px, beta, idx_ret_simple, a.hold, a.n_pick, a.capital,
                        px.index > te, a.null_draws)
    nullp.to_csv(OUT / "gate3_random_null.csv", index=False)
    q = nullp["sharpe"].quantile(G3_PCTILE / 100.0)
    print("    null hedged Sharpe: mean=%+.3f  sd=%.3f  p50=%+.3f  p95=%+.3f  max=%+.3f"
          % (nullp.sharpe.mean(), nullp.sharpe.std(ddof=1), nullp.sharpe.median(),
             q, nullp.sharpe.max()))
    pctile = float((nullp.sharpe < net_shp).mean() * 100)
    gate3 = bool(net_shp > q)
    print("    signal Sharpe %+.3f sits at the %.1fth percentile of the null"
          % (net_shp, pctile))
    rep["gates"]["G3_random_null"] = {"PASS": gate3, "signal_sharpe": net_shp,
                                      "null_p95": float(q),
                                      "signal_percentile": pctile,
                                      "null_mean": float(nullp.sharpe.mean())}
    print("    GATE 3: %s" % ("PASS" if gate3 else "FAIL"))

    # ---- robustness grid (reported, NOT used to pick the spec) ----
    print("\n### Robustness — k x hold grid, TEST block, net hedged Sharpe")
    print("    (reported for honesty; the pre-registered spec is k=%d hold=%d\n"
          "     and is NOT re-chosen from this table)\n" % (a.k, a.hold))
    grid = []
    for k in (2, 3, 5, 10, 21):
        s2 = (-np.log(px[names] / px[names].shift(k))).shift(1)
        for h in (2, 5, 10):
            _, n2, _, _, _ = run_book(px, s2, beta, idx_ret_simple, h,
                                      a.n_pick, a.capital, px.index > te)
            p = perf(n2["HEDGED"])
            grid.append({"k": k, "hold": h,
                         "net_sharpe": p.get("sharpe"), "net_ann_%": p.get("ann_return_%")})
    gr = pd.DataFrame(grid)
    gr.to_csv(OUT / "robustness_grid.csv", index=False)
    print(gr.pivot(index="k", columns="hold", values="net_sharpe").to_string(
        float_format=lambda x: "%+.2f" % x))
    rep["robustness_median_sharpe"] = float(gr.net_sharpe.median())
    print("\n    median net Sharpe across all %d cells = %+.3f" % (len(gr), gr.net_sharpe.median()))

    # ---- verdict ----
    gates = {k: v["PASS"] for k, v in rep["gates"].items()}
    allp = all(gates.values())
    rep["ALL_GATES_PASS"] = bool(allp)
    print("\n" + "=" * 78)
    for k, v in gates.items():
        print("  %-22s %s" % (k, "PASS" if v else "FAIL"))
    print("  PHASE 1 VERDICT: %s" % ("PROCEED to Phase 2" if allp
                                     else "STOP — do not deploy"))
    print("=" * 78)
    (OUT / "phase1_summary.json").write_text(json.dumps(rep, indent=1, default=float))
    print("[*] wrote %s" % OUT)


if __name__ == "__main__":
    main()
