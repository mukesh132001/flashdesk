"""Morning risk note: optional LLM draft, every number validated against the data.

Flow:  facts (computed numbers) -> LLM draft (if ANTHROPIC_API_KEY is set) -> validator
       -> release the LLM draft only if EVERY number in it traces back to a fact
       -> otherwise (or with no key / API error) release the deterministic template note.
"""
from __future__ import annotations

import json
import os
import re

import requests

_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}[- ](?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[- ]\d{4}\b")
_NUM_RE = re.compile(r"(?<![A-Za-z_])[-+−]?\$?\d[\d,]*(?:\.\d+)?")


def m(v: float) -> str:
    """$ millions with sign, e.g. +$1.23m / -$0.45m."""
    return f"{'+' if v >= 0 else '-'}${abs(v) / 1e6:,.2f}m"


def mu(v: float) -> str:
    """unsigned $ millions."""
    return f"${abs(v) / 1e6:,.2f}m"


# ------------------------------------------------------------------------------------
# Template (deterministic fallback)
# ------------------------------------------------------------------------------------
def template_note(f: dict) -> str:
    L = [f"# FlashDesk morning risk note: {f['as_of']}",
         "",
         "_Fictional positions, real market data. Educational FRTB simplifications._",
         "",
         "## P&L (hypothetical, yesterday's positions)",
         f"- Book flash P&L: **{m(f['total_hpl'])}** (MTD {m(f['total_mtd'])}).",
         ]
    for d, v in f["desk_hpl"].items():
        L.append(f"- {d}: {m(v)}; largest driver {f['desk_driver'][d]['component']} {m(f['desk_driver'][d]['amount'])}.")
    if f["unexplained_flags"]:
        L.append("- Unexplained P&L flags: " + "; ".join(f"{u['desk']} {m(u['unexplained'])}" for u in f["unexplained_flags"]) + ".")
    else:
        L.append("- No unexplained P&L flags.")
    L += ["", "## Risk and limits",
          f"- Book 1-day 99% VaR {mu(f['total_var99'])} vs limit {mu(f['total_var99_limit'])}; 10-day 97.5% ES (LH-scaled) {mu(f['total_es_lh'])}."]
    for d, v in f["desk_var99"].items():
        L.append(f"- {d} VaR {mu(v)}.")
    if f["limit_flags"]:
        for x in f["limit_flags"]:
            L.append(f"- **{x['status']}**: {x['desk']} {x['metric_label']} at {x['utilization_pct']:.0f}% of limit.")
    else:
        L.append("- All limits below 80% utilisation.")
    L += ["", "## Model health",
          "- Backtesting (99% VaR, last 250 days): " + "; ".join(f"{d} {b['exceptions']} exceptions ({b['zone']})" for d, b in f["backtest"].items()) + ".",
          "- PLA test: " + "; ".join(f"{d} Spearman {p['spearman']:.2f}, KS {p['ks']:.3f} ({p['zone']})" for d, p in f["pla"].items()) + ".",
          "", "## Stress and capital",
          f"- Worst stress: {f['worst_stress']['label']} at {m(f['worst_stress']['pnl'])} for the book.",
          f"- Stressed ES (reduced-set, 2008 window) {mu(f['stressed_es_total'])}; simplified SA capital {mu(f['sa_capital_total'])}, RWA {mu(f['rwa_total'])}.",
          f"- Reverse stress: the book's {mu(f['reverse_total']['limit'])} stress-loss limit is hit by a {f['reverse_total']['k10']:.1f}-sigma 10-day move led by {f['reverse_total']['lead']}.",
          "", "## Emerging-risk radar"]
    if f["radar"]:
        for r in f["radar"]:
            L.append(f"- {r['factor']}: 20d vol z-score {r['z_score']:.1f} ({r['regime_flag']}).")
    else:
        L.append("- No volatility regime flags.")
    for c in f["concentration"]:
        L.append(f"- Concentration: {c['factor']} contributes {c['share_pct']:.0f}% of {c['desk']} parametric risk"
                 + (" (other factors partly offset)." if c['share_pct'] > 100 else "."))
    if f["stale_factors"]:
        L += ["", "## Data quality", "- Stale / spliced inputs on the as-of date: " + ", ".join(f["stale_factors"]) + "."]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------
# Validator
# ------------------------------------------------------------------------------------
def _fact_numbers(obj) -> list[float]:
    out: list[float] = []
    if isinstance(obj, bool):
        return out
    if isinstance(obj, (int, float)):
        return [float(obj)]
    if isinstance(obj, dict):
        for v in obj.values():
            out += _fact_numbers(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            out += _fact_numbers(v)
    elif isinstance(obj, str):
        for tok in _NUM_RE.findall(_DATE_RE.sub(" ", obj)):
            try:
                out.append(float(tok.replace("$", "").replace(",", "").replace("−", "-")))
            except ValueError:
                pass
    return out


def validate_numbers(text: str, facts: dict) -> dict:
    """Every number in `text` must match a fact (as-is, in $m, $k, or x100 as a percent),
    within the rounding tolerance implied by the number of decimals shown."""
    allowed = set()
    for v in _fact_numbers(facts):
        for c in (v, v / 1e6, v / 1e3, v * 100):
            allowed.add(abs(c))
    allowed = sorted(allowed)
    dates_ok = all(d == facts["as_of"] or d in facts.get("allowed_dates", []) for d in re.findall(r"\b\d{4}-\d{2}-\d{2}\b", text))
    body = _DATE_RE.sub(" ", text)
    checked, unmatched = [], []
    for tok in _NUM_RE.findall(body):
        raw = tok.replace("$", "").replace(",", "").replace("−", "-").lstrip("+")
        try:
            x = abs(float(raw))
        except ValueError:
            continue
        dec = len(raw.split(".")[1]) if "." in raw else 0
        tol = 0.5 * 10 ** (-dec) + 1e-9
        ok = any(abs(x - a) <= tol for a in allowed)
        checked.append(tok)
        if not ok:
            unmatched.append(tok)
    return {"passed": dates_ok and not unmatched, "numbers_checked": len(checked),
            "unmatched": unmatched, "dates_ok": dates_ok}


# ------------------------------------------------------------------------------------
# LLM draft
# ------------------------------------------------------------------------------------
PROMPT = """You are a first-line market risk analyst writing the one-page morning risk note
for the trading desk heads. Use ONLY the numbers in the JSON facts below; do not compute new
numbers (no sums, differences or percentages that are not already in the facts). Format money
as $ millions with 2 decimals (e.g. +$1.23m), keep z-scores to 1 decimal, Spearman to 2,
KS to 3. Sections: Headline (2 sentences), P&L, Risk & limits, Model health, Stress & capital,
Radar. Be direct, max 350 words, Markdown. State that positions are fictional.

FACTS:
{facts}
"""


def llm_draft(facts: dict, timeout: int = 60) -> str | None:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    try:
        r = requests.post("https://api.anthropic.com/v1/messages", timeout=timeout,
                          headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                                   "content-type": "application/json"},
                          json={"model": os.environ.get("FLASHDESK_LLM_MODEL", "claude-sonnet-5-5"),
                                "max_tokens": 1200,
                                "messages": [{"role": "user", "content": PROMPT.format(facts=json.dumps(facts, indent=1, default=str))}]})
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json().get("content", []))
    except Exception as exc:  # noqa: BLE001
        print(f"  LLM draft failed ({exc}); using template")
        return None


def build_note(facts: dict, draft_fn=llm_draft) -> tuple[str, dict]:
    draft = draft_fn(facts)
    if draft:
        report = validate_numbers(draft, facts)
        if report["passed"]:
            return draft, {"source": "llm", **report}
        print(f"  LLM draft rejected, unmatched numbers: {report['unmatched']}")
        tmpl = template_note(facts)
        return tmpl, {"source": "template (llm rejected)", **report}
    tmpl = template_note(facts)
    return tmpl, {"source": "template", **validate_numbers(tmpl, facts)}
