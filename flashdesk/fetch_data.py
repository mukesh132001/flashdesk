"""Download real public market data into data/raw/.

* FRED: Treasury CMT yields, ICE BofA OAS, Moody's Baa spread, FX (H.10), oil, VIX
* Yahoo Finance: ETF adjusted closes (SPY, QQQ, sector ETFs, GLD, USO, LQD, HYG) and
  optional FX / crude futures used only to splice the stale tail of weekly FRED releases.

Runs in GitHub Actions (open internet). Writes long-format CSVs plus a manifest, and only
replaces the existing files when every *required* series downloaded successfully.

    python -m flashdesk.fetch_data
"""
from __future__ import annotations

import io
import json
import sys
import time
from datetime import datetime, timezone
from urllib.parse import quote

import pandas as pd
import requests

from .config import (DATA_RAW, FRED_REQUIRED, FRED_SERIES, HISTORY_START, YAHOO_REQUIRED,
                     YAHOO_TICKERS)

# FRED's CDN tarpits browser-like user agents from cloud runners but serves plain clients;
# Yahoo's chart API wants a browser-like one. (Found with .github diagnostics, Dec 2026.)
FRED_HEADERS = {"User-Agent": "curl/8.5.0", "Accept": "*/*"}
YAHOO_HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}


def _get(url: str, params: dict, headers: dict, retries: int = 5, timeout: int = 30) -> requests.Response:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            r = requests.get(url, params=params, headers=headers, timeout=timeout)
            if r.status_code == 429:
                raise requests.HTTPError("429 rate limited")
            r.raise_for_status()
            return r
        except Exception as exc:  # noqa: BLE001 - network code, retry everything
            last = exc
            wait = 3 * 2 ** attempt
            print(f"  retry {attempt + 1}/{retries} for {url} in {wait}s ({exc})", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"failed: {url} {params}: {last}")


def fetch_fred(series_id: str, start: str = HISTORY_START) -> pd.DataFrame:
    r = _get("https://fred.stlouisfed.org/graph/fredgraph.csv", {"id": series_id, "cosd": start}, FRED_HEADERS)
    df = pd.read_csv(io.StringIO(r.text), na_values=[".", ""])
    df.columns = ["date", "value"]            # header is DATE or observation_date
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna()
    df.insert(1, "series_id", series_id)
    return df


def _fetch_yahoo_direct(ticker: str, start: str) -> pd.DataFrame:
    p1 = int(pd.Timestamp(start, tz="UTC").timestamp())
    p2 = int(time.time()) + 86_400
    url = f"https://query2.finance.yahoo.com/v8/finance/chart/{quote(ticker, safe='')}"
    r = _get(url, {"period1": p1, "period2": p2, "interval": "1d",
                   "events": "div,splits", "includeAdjustedClose": "true"}, YAHOO_HEADERS, retries=3)
    res = r.json()["chart"]["result"][0]
    tz = res["meta"].get("exchangeTimezoneName", "America/New_York")
    dates = (pd.to_datetime(res["timestamp"], unit="s", utc=True)
             .tz_convert(tz).tz_localize(None).normalize())
    close = res["indicators"]["quote"][0]["close"]
    adj = res["indicators"].get("adjclose", [{}])[0].get("adjclose") or close
    return pd.DataFrame({"date": dates, "close": close, "adj_close": adj})


def _fetch_yahoo_yfinance(ticker: str, start: str) -> pd.DataFrame:
    import yfinance as yf  # optional dependency, only used as a fallback
    h = yf.Ticker(ticker).history(start=start, auto_adjust=False, actions=False)
    if h.empty:
        raise RuntimeError(f"yfinance returned no rows for {ticker}")
    idx = pd.DatetimeIndex(h.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    adj = h["Adj Close"] if "Adj Close" in h else h["Close"]
    return pd.DataFrame({"date": idx.normalize(), "close": h["Close"].to_numpy(),
                         "adj_close": adj.to_numpy()})


def fetch_yahoo(ticker: str, start: str = HISTORY_START) -> pd.DataFrame:
    try:
        df = _fetch_yahoo_direct(ticker, start)
    except Exception as exc:  # noqa: BLE001
        print(f"  direct Yahoo failed for {ticker} ({exc}); trying yfinance", flush=True)
        df = _fetch_yahoo_yfinance(ticker, start)
    df = df.dropna(subset=["adj_close"]).drop_duplicates("date", keep="last")
    df.insert(1, "ticker", ticker)
    return df


def main() -> int:
    DATA_RAW.mkdir(parents=True, exist_ok=True)
    manifest: dict = {"fetched_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                      "history_start": HISTORY_START, "fred": {}, "yahoo": {}, "failures": []}
    fred_frames, yahoo_frames = [], []

    for sid in FRED_SERIES:
        print(f"FRED {sid}", flush=True)
        try:
            df = fetch_fred(sid)
            fred_frames.append(df)
            manifest["fred"][sid] = {"rows": len(df), "first": str(df.date.min().date()),
                                     "last": str(df.date.max().date())}
        except Exception as exc:  # noqa: BLE001
            manifest["failures"].append({"source": "fred", "id": sid, "error": str(exc)})
        time.sleep(0.5)

    for tk in YAHOO_TICKERS:
        print(f"Yahoo {tk}", flush=True)
        try:
            df = fetch_yahoo(tk)
            yahoo_frames.append(df)
            manifest["yahoo"][tk] = {"rows": len(df), "first": str(df.date.min().date()),
                                     "last": str(df.date.max().date())}
        except Exception as exc:  # noqa: BLE001
            manifest["failures"].append({"source": "yahoo", "id": tk, "error": str(exc)})
        time.sleep(1.0)

    missing_required = ({f["id"] for f in manifest["failures"] if f["source"] == "fred"} & FRED_REQUIRED) | \
                       ({f["id"] for f in manifest["failures"] if f["source"] == "yahoo"} & YAHOO_REQUIRED)
    print(json.dumps(manifest, indent=2))
    if missing_required:
        print(f"ERROR: required series failed: {sorted(missing_required)} - keeping previous files")
        return 1

    pd.concat(fred_frames).to_csv(DATA_RAW / "fred.csv", index=False, date_format="%Y-%m-%d")
    pd.concat(yahoo_frames).to_csv(DATA_RAW / "yahoo.csv", index=False, date_format="%Y-%m-%d",
                                   float_format="%.6f")
    (DATA_RAW / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print("wrote data/raw/fred.csv, data/raw/yahoo.csv, data/raw/manifest.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
