"""Synthetic raw files in the exact format of data/raw/ (for tests that must not depend on
live data). Random walks with realistic daily volatilities and the same data quirks as the
real feeds: ICE OAS only for the last ~3 years, HYG starting 2007-04, weekly-lagged FX/oil."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

START, END = "2006-03-01", "2026-12-02"

# name: (start level, daily vol, kind 'abs'|'log')
FRED = {
    "DGS3MO": (4.5, 0.03, "abs"), "DGS1": (4.6, 0.04, "abs"), "DGS2": (4.7, 0.06, "abs"),
    "DGS5": (4.6, 0.07, "abs"), "DGS10": (4.7, 0.07, "abs"), "DGS30": (4.8, 0.065, "abs"),
    "BAMLC0A0CM": (1.0, 0.02, "abs"), "BAMLH0A0HYM2": (3.5, 0.06, "abs"), "BAA10Y": (1.8, 0.03, "abs"),
    "DEXUSEU": (1.20, 0.006, "log"), "DEXJPUS": (115.0, 0.006, "log"), "DEXUSUK": (1.75, 0.006, "log"),
    "DCOILWTICO": (60.0, 0.022, "log"), "DCOILBRENTEU": (62.0, 0.02, "log"), "VIXCLS": (15.0, 1.2, "abs"),
}
YAHOO = {
    "SPY": (125.0, 0.012), "QQQ": (40.0, 0.015), "XLK": (22.0, 0.015), "XLF": (30.0, 0.017),
    "XLE": (55.0, 0.017), "XLV": (32.0, 0.010), "GLD": (55.0, 0.010), "USO": (60.0, 0.022),
    "LQD": (105.0, 0.004), "HYG": (100.0, 0.004), "EURUSD=X": (1.20, 0.006), "JPY=X": (115.0, 0.006),
    "GBPUSD=X": (1.75, 0.006), "CL=F": (60.0, 0.022), "BZ=F": (62.0, 0.02),
}


def make_raw(out_dir: Path, seed: int = 7) -> Path:
    rng = np.random.default_rng(seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    days = pd.bdate_range(START, END)
    n = len(days)
    common = rng.standard_normal(n)                      # a shared market factor
    fred_rows = []
    for sid, (lvl, vol, kind) in FRED.items():
        z = 0.5 * common + np.sqrt(0.75) * rng.standard_normal(n)
        if kind == "abs":
            x = lvl + np.cumsum(vol * z) * 0.25
            x = np.abs(x - lvl) * 0.2 + lvl * (0.6 + 0.4 * np.abs(np.sin(np.arange(n) / 900)))
            x = x + np.cumsum(vol * z) * 0.15
            x = np.maximum(x, 0.05)
        else:
            x = lvl * np.exp(np.cumsum(vol * z) * 0.6)
        s = pd.Series(x, index=days)
        if sid.startswith("BAML"):
            s = s[s.index >= "2023-12-04"]
        if sid.startswith("DEX"):
            s = s[s.index <= days[-6]]
        if sid.startswith("DCOIL"):
            s = s[s.index <= days[-4]]
        fred_rows.append(pd.DataFrame({"date": s.index, "series_id": sid, "value": s.to_numpy()}))
    yh_rows = []
    for tk, (lvl, vol) in YAHOO.items():
        z = (0.7 if tk in ("SPY", "QQQ", "XLK", "XLF", "XLE", "XLV") else 0.3) * common + rng.standard_normal(n) * 0.7
        x = lvl * np.exp(np.cumsum(vol * z) + 0.0002 * np.arange(n))
        s = pd.Series(x, index=days)
        if tk == "HYG":
            s = s[s.index >= "2007-04-11"]
        yh_rows.append(pd.DataFrame({"date": s.index, "ticker": tk, "close": s.to_numpy(), "adj_close": s.to_numpy()}))
    pd.concat(fred_rows).to_csv(out_dir / "fred.csv", index=False, date_format="%Y-%m-%d")
    pd.concat(yh_rows).to_csv(out_dir / "yahoo.csv", index=False, date_format="%Y-%m-%d")
    return out_dir


if __name__ == "__main__":
    import sys
    make_raw(Path(sys.argv[1]))
