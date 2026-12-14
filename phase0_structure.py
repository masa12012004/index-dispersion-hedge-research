"""Phase 0 -- is there anything to hedge, and is the hedge affordable?

THE IDEA UNDER TEST (the user's original proposal, never actually tested):
hold Indian stocks -- specifically the Nifty Bank constituents -- on a 1D
timeframe and hedge them against NIFTY / BANK NIFTY.

What a hedge does and does not do, stated before measuring anything: a hedge
creates no alpha. It removes index beta. So it can only help if

    (a) the hedge is affordable at the account size,            -> GATE 0
    (b) enough variance is idiosyncratic to be worth isolating, -> GATE 1
    (c) beta is stable enough that the hedge ratio is knowable, -> GATE 2
    (d) the selection signal predicts RESIDUAL returns, not just
        market direction.                                       -> GATE 3

(d) is the crux and it is where this idea lives or dies. If a stock-selection
signal's whole information content is index timing, hedging deletes the edge
rather than cleaning it. Bank Nifty also carried a strong positive drift over
the sample, and hedging gives that drift away -- so the residual alpha must be
large enough to justify losing it.

Gates are fixed HERE, before results are read.

    GATE 0  one hedge instrument has notional <= 50% of account equity
    GATE 1  median idiosyncratic share of daily variance >= 30%
    GATE 2  rolling 1y beta IQR <= 0.40 for the median name
    GATE 3  a selection signal's residual IC (vs beta-adjusted forward
            returns) is >= 50% of its raw IC, with raw IC itself non-trivial

Data: reuses D:\\quant\\bankNiftyCubic\\data\\1D (already fetched from IIFL).
No spot index exists from IIFL, so index level is the BANKBEES / NIFTYBEES ETF
proxy, validated against live futures where they overlap.

Usage:
    python phase0_structure.py
    python phase0_structure.py --capital 1000000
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
OUT = HERE / "results"

# Confirmed from the NSEFO contract master 2026-11-07
LOTS = {"BANKNIFTY": 30, "NIFTY": 65}
PROXY = {"BANKNIFTY": "BANKBEES", "NIFTY": "NIFTYBEES"}
FRONT = {"BANKNIFTY": "BANKNIFTY26NOVFUT", "NIFTY": "NIFTY26NOVFUT"}

GATE1_MIN_IDIO = 0.30
GATE2_MAX_BETA_IQR = 0.40
GATE3_MIN_RESID_FRAC = 0.50


def load(sym):
    f = DATA / f"{sym}.csv"
    if not f.exists():
        return None
    d = pd.read_csv(f, header=None if "datetime" not in open(f).readline() else 0,
                    names=["datetime", "open", "high", "low", "close", "volume"])
    d["date"] = pd.to_datetime(d["datetime"].astype(str).str.slice(0, 10), errors="coerce")
    d = d.dropna(subset=["date"]).drop_duplicates("date").set_index("date").sort_index()
    s = pd.to_numeric(d["close"], errors="coerce")
    return s[s > 0]


def panel(symbols, min_rows=250):
    """min_rows is per-symbol; the live futures only have ~50 sessions, so they
    are loaded with a lower bar and used only for proxy validation."""
    cols = {s: load(s) for s in symbols}
    return pd.DataFrame({k: v for k, v in cols.items()
                         if v is not None and len(v) > min_rows})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--capital", type=float, default=100000.0)
    ap.add_argument("--train-end", default="2023-12-31")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    te = pd.Timestamp(a.train_end)
    report = {"capital": a.capital, "train_end": a.train_end, "gates": {}}

    banks = pd.read_csv(SRC / "meta" / "banknifty_constituents.csv")["symbol"].tolist()
    px = panel(banks + list(PROXY.values()), min_rows=250)
    futs = panel(list(FRONT.values()), min_rows=20)   # ~50 sessions only
    px = px.join(futs, how="outer")
    ret = np.log(px / px.shift(1))
    have = [b for b in banks if b in px.columns]
    print("=" * 76)
    print("PANEL  %d banks + proxies   %s -> %s   %d sessions"
          % (len(have), px.index[0].date(), px.index[-1].date(), len(px)))
    print("=" * 76)

    # ---------------- GATE 0 -- can the hedge be put on at all? -------------
    print("\n### GATE 0 — hedge affordability at capital = Rs %s\n" % format(int(a.capital), ","))
    rows = []
    for idx, fut in FRONT.items():
        if fut not in px.columns:
            continue
        lvl = float(px[fut].dropna().iloc[-1])
        notional = lvl * LOTS[idx]
        rows.append({"instrument": fut, "kind": "future", "lot": LOTS[idx],
                     "level": lvl, "min_notional": notional,
                     "pct_of_capital": notional / a.capital * 100})
    for idx, p in PROXY.items():
        if p not in px.columns:
            continue
        lvl = float(px[p].dropna().iloc[-1])
        rows.append({"instrument": p, "kind": "etf_short", "lot": 1,
                     "level": lvl, "min_notional": lvl,
                     "pct_of_capital": lvl / a.capital * 100})
    g0 = pd.DataFrame(rows)
    g0.to_csv(OUT / "gate0_hedge_affordability.csv", index=False)
    print(g0.to_string(index=False, float_format=lambda x: "%.2f" % x))
    feas = g0[g0.pct_of_capital <= 50.0]
    print("\n  affordable (<=50%% of equity): %s"
          % (", ".join(feas.instrument) if len(feas) else "NONE"))
    # an ETF short is only affordable, not necessarily permitted -- flagged in the report
    gate0 = bool(len(feas) > 0)
    report["gates"]["gate0_affordable"] = {"PASS": gate0,
                                           "affordable": feas.instrument.tolist(),
                                           "detail": rows}
    print("  GATE 0: %s" % ("PASS" if gate0 else "FAIL"))

    # ---------------- proxy validation (the >=0.95 bar) ---------------------
    print("\n### Proxy validation — ETF vs live future, where they overlap\n")
    pv = []
    for idx in PROXY:
        p, f = PROXY[idx], FRONT[idx]
        if p not in ret.columns or f not in ret.columns:
            continue
        both = ret[[p, f]].dropna()
        c = both[p].corr(both[f]) if len(both) > 10 else np.nan
        pv.append({"index": idx, "proxy": p, "future": f, "n_days": len(both),
                   "corr": c, "passes_0.95": bool(c >= 0.95)})
        print("  %-10s %-11s vs %-18s n=%3d  corr=%.4f  %s"
              % (idx, p, f, len(both), c, "OK" if c >= 0.95 else "BELOW 0.95 BAR"))
    pd.DataFrame(pv).to_csv(OUT / "proxy_validation.csv", index=False)
    report["proxy_validation"] = pv

    # ---------------- GATE 1 -- how much is idiosyncratic? ------------------
    print("\n### GATE 1 — idiosyncratic share of daily variance (TRAIN block)\n")
    tr = ret[ret.index <= te]
    rows = []
    for idx, p in PROXY.items():
        if p not in tr.columns:
            continue
        for b in have:
            d = tr[[b, p]].dropna()
            if len(d) < 250:
                continue
            x, y = d[p].values, d[b].values
            beta = np.cov(y, x)[0, 1] / np.var(x)
            r = np.corrcoef(y, x)[0, 1]
            resid = y - beta * x
            rows.append({"stock": b, "index": idx, "beta": beta, "corr": r,
                         "r2": r ** 2, "idio_share": 1 - r ** 2,
                         "total_vol_ann": y.std() * np.sqrt(252) * 100,
                         "idio_vol_ann": resid.std() * np.sqrt(252) * 100,
                         "n": len(d)})
    g1 = pd.DataFrame(rows)
    g1.to_csv(OUT / "gate1_beta_decomposition.csv", index=False)
    for idx in g1["index"].unique():
        s = g1[g1["index"] == idx].sort_values("idio_share")
        print("  --- vs %s ---" % idx)
        print(s[["stock", "beta", "corr", "r2", "idio_share",
                 "total_vol_ann", "idio_vol_ann"]].to_string(
            index=False, float_format=lambda x: "%.3f" % x))
        print("    median idio share = %.1f%%   median idio vol = %.1f%% ann\n"
              % (s.idio_share.median() * 100, s.idio_vol_ann.median()))
    med_idio = float(g1[g1["index"] == "BANKNIFTY"]["idio_share"].median())
    gate1 = bool(med_idio >= GATE1_MIN_IDIO)
    report["gates"]["gate1_idio_share"] = {"PASS": gate1, "median_idio_share": med_idio,
                                           "bar": GATE1_MIN_IDIO}
    print("  GATE 1: %s  (median idio share %.1f%% vs bar %.0f%%)"
          % ("PASS" if gate1 else "FAIL", med_idio * 100, GATE1_MIN_IDIO * 100))

    # ---------------- GATE 2 -- is beta stable? ----------------------------
    print("\n### GATE 2 — rolling 1y beta stability vs BANKNIFTY proxy\n")
    p = PROXY["BANKNIFTY"]
    rows = []
    if p in ret.columns:
        for b in have:
            d = ret[[b, p]].dropna()
            if len(d) < 500:
                continue
            cov = d[b].rolling(252).cov(d[p])
            var = d[p].rolling(252).var()
            rb = (cov / var).dropna()
            if len(rb) < 50:
                continue
            q1, q3 = rb.quantile(0.25), rb.quantile(0.75)
            rows.append({"stock": b, "beta_mean": rb.mean(), "beta_min": rb.min(),
                         "beta_max": rb.max(), "beta_iqr": q3 - q1,
                         "beta_std": rb.std(), "n_windows": len(rb)})
    g2 = pd.DataFrame(rows).sort_values("beta_iqr")
    g2.to_csv(OUT / "gate2_beta_stability.csv", index=False)
    print(g2.to_string(index=False, float_format=lambda x: "%.3f" % x))
    med_iqr = float(g2.beta_iqr.median()) if len(g2) else np.nan
    gate2 = bool(med_iqr <= GATE2_MAX_BETA_IQR)
    report["gates"]["gate2_beta_stability"] = {"PASS": gate2, "median_beta_iqr": med_iqr,
                                              "bar": GATE2_MAX_BETA_IQR}
    print("\n  GATE 2: %s  (median rolling-beta IQR %.3f vs bar %.2f)"
          % ("PASS" if gate2 else "FAIL", med_iqr, GATE2_MAX_BETA_IQR))

    # ---------------- GATE 3 -- is the signal residual or market? ----------
    print("\n### GATE 3 — does a selection signal predict RESIDUAL returns?\n")
    print("    raw IC    : cross-sectional Spearman(signal_t, fwd_ret_{t+1})")
    print("    resid IC  : same, but forward return is beta-adjusted")
    print("                fwd_resid = fwd_stock - beta_i * fwd_index")
    print("    If resid IC collapses toward 0, the signal was index timing and")
    print("    hedging deletes it. That is the whole question.\n")

    sub = ret[have + [p]].dropna(how="all")
    fwd = sub[have].shift(-1)
    fidx = sub[p].shift(-1)
    beta_map = g1[g1["index"] == "BANKNIFTY"].set_index("stock")["beta"]
    fwd_resid = fwd.copy()
    for b in have:
        if b in beta_map.index:
            fwd_resid[b] = fwd[b] - beta_map[b] * fidx

    sigs = {}
    for lb, name in [(21, "mom_1m"), (63, "mom_3m"), (126, "mom_6m"), (252, "mom_12m")]:
        sigs[name] = np.log(px[have] / px[have].shift(lb)).reindex(sub.index)
    sigs["rev_5d"] = -np.log(px[have] / px[have].shift(5)).reindex(sub.index)

    def ic_series(sig, tgt):
        both = sig.notna() & tgt.notna()
        out = []
        for dt in sig.index:
            m = both.loc[dt]
            if m.sum() >= 6:
                out.append(sig.loc[dt][m].corr(tgt.loc[dt][m], method="spearman"))
        return pd.Series(out, dtype=float).dropna()

    rows = []
    for blk, mask in [("TRAIN", sub.index <= te), ("TEST", sub.index > te)]:
        for name, sig in sigs.items():
            s, fr, fd = sig[mask], fwd_resid[mask], fwd[mask]
            ic_raw, ic_res = ic_series(s, fd), ic_series(s, fr)
            if len(ic_raw) < 60:
                continue
            t_raw = ic_raw.mean() / (ic_raw.std(ddof=1) / np.sqrt(len(ic_raw)))
            t_res = ic_res.mean() / (ic_res.std(ddof=1) / np.sqrt(len(ic_res)))
            rows.append({"block": blk, "signal": name, "n_dates": len(ic_raw),
                         "ic_raw": ic_raw.mean(), "t_raw": t_raw,
                         "ic_resid": ic_res.mean(), "t_resid": t_res,
                         "resid_frac": (ic_res.mean() / ic_raw.mean()
                                        if ic_raw.mean() != 0 else np.nan)})
    g3 = pd.DataFrame(rows)
    g3.to_csv(OUT / "gate3_residual_ic.csv", index=False)
    print(g3.to_string(index=False, float_format=lambda x: "%+.4f" % x))

    test = g3[g3.block == "TEST"]
    best = test.loc[test.ic_resid.abs().idxmax()] if len(test) else None
    gate3 = bool(best is not None and abs(best.t_resid) > 2
                 and abs(best.resid_frac) >= GATE3_MIN_RESID_FRAC)
    report["gates"]["gate3_residual_ic"] = {
        "PASS": gate3,
        "best_test_signal": None if best is None else str(best.signal),
        "ic_resid": None if best is None else float(best.ic_resid),
        "t_resid": None if best is None else float(best.t_resid),
        "resid_frac": None if best is None else float(best.resid_frac),
        "bar": "|t_resid|>2 and |resid_frac|>=%.2f" % GATE3_MIN_RESID_FRAC}
    print("\n  GATE 3: %s" % ("PASS" if gate3 else "FAIL"))

    allp = all(v.get("PASS") for v in report["gates"].values())
    report["ALL_GATES_PASS"] = bool(allp)
    print("\n" + "=" * 76)
    for k, v in report["gates"].items():
        print("  %-26s %s" % (k, "PASS" if v.get("PASS") else "FAIL"))
    print("  PHASE 0 VERDICT: %s" % ("PROCEED to Phase 1" if allp else "DO NOT BUILD YET"))
    print("=" * 76)
    (OUT / "phase0_summary.json").write_text(json.dumps(report, indent=1, default=float))
    print("[*] wrote %s" % OUT)


if __name__ == "__main__":
    main()
