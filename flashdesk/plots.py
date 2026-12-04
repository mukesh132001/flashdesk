"""Static README figures (PNG) from the warehouse. The interactive views live in Power BI.

    python -m flashdesk.plots
"""
from __future__ import annotations

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from .config import DESKS, FIGURES, WAREHOUSE  # noqa: E402

BLUE, ORANGE, RED, INK, INK2, GRID = "#257de0", "#f47230", "#dc3c3d", "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.titlecolor": INK,
                     "axes.titlesize": 10, "figure.dpi": 150})


def _q(con, sql):
    return con.execute(sql).df()


def backtest(con):
    bt = _q(con, "select * from engine.backtest_daily")
    summ = _q(con, "select * from engine.backtest_summary").set_index("desk")
    fig, axes = plt.subplots(len(DESKS), 1, figsize=(9, 11), sharex=True)
    for ax, desk in zip(axes, DESKS):
        g = bt[bt.desk == desk].sort_values("date").tail(250)
        exc = g.exception_99
        ax.bar(g.date[~exc], g.hpl[~exc] / 1e6, width=1.0, color=BLUE, label="Daily HPL")
        ax.bar(g.date[exc], g.hpl[exc] / 1e6, width=1.6, color=RED, label="Exception (loss > VaR)")
        ax.plot(g.date, -g.var99_prev / 1e6, color=INK, lw=1.5, label="−1d 99% VaR (prior day)")
        s = summ.loc[desk]
        ax.set_title(f"{desk}: {int(s.exceptions_99)} exceptions in 250 days ({s.zone})", loc="left")
        ax.set_ylabel("$m")
    axes[0].legend(loc="upper left", ncol=3, frameon=False, fontsize=8)
    fig.suptitle("VaR backtest: hypothetical P&L vs prior-day 99% VaR (fictional book, real data)", x=0.01, ha="left",
                 color=INK, fontsize=11)
    fig.tight_layout()
    fig.savefig(FIGURES / "backtest.png")
    plt.close(fig)


def pla(con):
    p = _q(con, "select date, desk, sum(hpl) hpl, sum(rtpl) rtpl from engine.pnl_lines group by 1, 2")
    m = _q(con, "select * from engine.pla_metrics").set_index("desk")
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.2))
    for ax, desk in zip(axes, ["RATES", "CREDIT"]):
        g = p[p.desk == desk].sort_values("date").tail(250)
        lim = max(g.hpl.abs().max(), g.rtpl.abs().max()) / 1e6 * 1.05
        ax.plot([-lim, lim], [-lim, lim], color=INK2, lw=1, ls="--", label="RTPL = HPL")
        ax.scatter(g.hpl / 1e6, g.rtpl / 1e6, s=12, color=BLUE if desk == "RATES" else ORANGE, alpha=0.75,
                   edgecolor="white", linewidth=0.4, label="Trading day")
        r = m.loc[desk]
        ax.set_title(f"{desk}: Spearman {r.spearman:.2f}, KS {r.ks:.3f} -> {r.pla_zone}", loc="left")
        ax.set_xlabel("HPL, front-office full reval ($m)")
        ax.set_ylabel("RTPL, risk model ($m)")
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.legend(frameon=False, fontsize=8, loc="upper left")
    fig.suptitle("FRTB P&L attribution test: the credit desk's HYG basis is invisible to the risk model",
                 x=0.01, ha="left", color=INK, fontsize=11)
    fig.tight_layout()
    fig.savefig(FIGURES / "pla.png")
    plt.close(fig)


def stress(con):
    s = _q(con, "select scenario_id, desk, sum(pnl) pnl from engine.stress_results group by 1, 2")
    piv = s.pivot(index="scenario_id", columns="desk", values="pnl").reindex(columns=DESKS).fillna(0) / 1e6
    piv["TOTAL"] = piv.sum(axis=1)
    piv = piv.sort_values("TOTAL")
    cmap = LinearSegmentedColormap.from_list("div", [ORANGE, "#efefef", BLUE])
    v = np.abs(piv.to_numpy()).max()
    fig, ax = plt.subplots(figsize=(9, 4.6))
    ax.imshow(piv.to_numpy(), cmap=cmap, vmin=-v, vmax=v, aspect="auto")
    ax.grid(False)
    ax.set_xticks(range(piv.shape[1]), piv.columns)
    ax.set_yticks(range(piv.shape[0]), piv.index)
    for i in range(piv.shape[0]):
        for j in range(piv.shape[1]):
            ax.text(j, i, f"{piv.iat[i, j]:+.1f}", ha="center", va="center", color=INK, fontsize=8)
    ax.set_title("Stress P&L by scenario and desk, $m (orange = loss). Historical replays apply real moves "
                 "to today's book", loc="left", fontsize=9)
    fig.tight_layout()
    fig.savefig(FIGURES / "stress.png")
    plt.close(fig)


def capital(con):
    c = _q(con, "select * from engine.capital_summary where scope <> 'TOTAL'").set_index("scope").reindex(DESKS)
    x = np.arange(len(DESKS))
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ax.bar(x - 0.2, c.ima_capital_proxy / 1e6, 0.38, color=BLUE, label="IMA proxy (m_c x stressed ES)")
    ax.bar(x + 0.2, c.sa_capital / 1e6, 0.38, color=ORANGE, label="Simplified SA (delta SBM)")
    for i, r in enumerate(c.itertuples()):
        ax.text(i, max(r.ima_capital_proxy, r.sa_capital) / 1e6 + 0.8, f"uses {r.approach}\nPLA {r.pla_zone}",
                ha="center", fontsize=8, color=INK)
    ax.set_xticks(x, DESKS)
    ax.set_ylabel("$m")
    ax.set_ylim(0, (c[["ima_capital_proxy", "sa_capital"]].max().max() / 1e6) * 1.3)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    ax.set_title("Market risk capital by desk: failing PLA pushes CREDIT onto the standardised approach", loc="left")
    fig.tight_layout()
    fig.savefig(FIGURES / "capital.png")
    plt.close(fig)


def var_models(con):
    bt = _q(con, "select * from engine.backtest_daily")
    summ = _q(con, "select * from engine.backtest_summary").set_index("desk")
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=False)
    for ax, desk in zip(axes, ["COMMODITIES", "CREDIT"]):
        g = bt[bt.desk == desk].sort_values("date").tail(250)
        ax.bar(g.date, g.hpl / 1e6, width=1.0, color="#c9c9c9", label="Daily HPL")
        ax.plot(g.date, -g.var99_prev / 1e6, color=INK, lw=1.5, label="−VaR 99% HS (500d)")
        ax.plot(g.date, -g.var99_fhs_prev / 1e6, color=BLUE, lw=1.5, label="−VaR 99% filtered HS")
        s = summ.loc[desk]
        ax.set_title(f"{desk}: HS {int(s.exceptions_99)} exc ({s.zone}) vs FHS {int(s.exceptions_99_fhs)} ({s.zone_fhs})",
                     loc="left")
        ax.set_ylabel("$m")
        ax.tick_params(axis="x", labelrotation=30)
    axes[0].legend(frameon=False, fontsize=8, loc="lower left")
    fig.suptitle("Filtered HS fixes a vol-regime problem (commodities) but not a missing-risk-factor problem (credit)",
                 x=0.01, ha="left", color=INK, fontsize=10)
    fig.tight_layout()
    fig.savefig(FIGURES / "var_models.png")
    plt.close(fig)


def main():
    FIGURES.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(WAREHOUSE), read_only=True)
    for f in (backtest, pla, stress, capital, var_models):
        f(con)
    con.close()
    print("figures written to", FIGURES)


if __name__ == "__main__":
    main()
