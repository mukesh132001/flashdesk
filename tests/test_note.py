from flashdesk.note import build_note, template_note, validate_numbers

FACTS = {
    "as_of": "2026-12-02", "constants": [1, 10, 20, 80, 97.5, 99, 250, 2008],
    "total_hpl": 1_234_567.0, "total_mtd": -2_500_000.0,
    "desk_hpl": {"RATES": 400_000.0, "CREDIT": 834_567.0},
    "desk_driver": {"RATES": {"component": "rates", "amount": 380_000.0},
                    "CREDIT": {"component": "credit", "amount": 700_000.0}},
    "unexplained_flags": [], "total_var99": 3_100_000.0, "total_var99_limit": 5_000_000.0,
    "total_es_lh": 9_800_000.0, "desk_var99": {"RATES": 1_500_000.0, "CREDIT": 900_000.0},
    "limit_flags": [{"desk": "RATES", "metric_label": "Net DV01 ($/bp)", "utilization_pct": 84.2, "status": "WARNING"}],
    "backtest": {"RATES": {"exceptions": 3, "zone": "GREEN"}},
    "pla": {"CREDIT": {"spearman": 0.4123, "ks": 0.2011, "zone": "RED"}},
    "worst_stress": {"label": "Equity crash", "pnl": -12_300_000.0},
    "stressed_es_total": 20_000_000.0, "sa_capital_total": 30_000_000.0, "rwa_total": 375_000_000.0,
    "radar": [{"factor": "VIX", "z_score": 2.31, "regime_flag": "ELEVATED"}], "concentration": [],
    "stale_factors": ["EURUSD"],
    "reverse_total": {"limit": 25_000_000.0, "k10": 5.82, "lead": "BRENT -41% and SPY -5%"},
}


def test_template_passes_its_own_validation():
    rep = validate_numbers(template_note(FACTS), FACTS)
    assert rep["passed"], rep["unmatched"]
    assert rep["numbers_checked"] > 15


def test_fabricated_number_is_rejected():
    bad = "Book P&L was +$1.23m but VaR jumped to $4.75m."
    rep = validate_numbers(bad, FACTS)
    assert not rep["passed"] and "$4.75" in rep["unmatched"]


def test_wrong_date_is_rejected():
    assert not validate_numbers("As of 2026-11-30 the book made +$1.23m.", FACTS)["passed"]


def test_llm_draft_with_bad_number_falls_back_to_template():
    note, rep = build_note(FACTS, draft_fn=lambda f: "Headline: P&L +$9.99m, VaR $3.10m.")
    assert rep["source"] == "template (llm rejected)"
    assert note.startswith("# FlashDesk morning risk note")


def test_clean_llm_draft_is_released():
    draft = "Headline: book made +$1.23m (MTD -$2.50m); 1-day 99% VaR $3.10m. Credit PLA RED (Spearman 0.41, KS 0.201)."
    note, rep = build_note(FACTS, draft_fn=lambda f: draft)
    assert rep["source"] == "llm" and note == draft
