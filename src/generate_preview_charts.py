"""Render the verified snapshot without a desktop display."""
import json
import os

from .config import ROOT

os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".mplconfig"))
os.environ.setdefault("XDG_CACHE_HOME", str(ROOT / ".mplconfig"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = ROOT / "docs" / "assets"
INK, BLUE, TEAL, ORANGE, GREY = "#102E45", "#17669D", "#00796C", "#BC4B12", "#536B7D"
plt.rcParams.update({"font.size": 12, "text.color": INK, "axes.labelcolor": INK,
                     "xtick.color": GREY, "ytick.color": GREY, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.spines.left": False,
                     "axes.spines.bottom": False, "axes.axisbelow": True})


def page(number, title, subtitle, panels=1):
    fig, axes = plt.subplots(1, panels, figsize=(15, 7), dpi=180)
    fig.subplots_adjust(left=.13, right=.96, top=.73, bottom=.16, wspace=.48)
    fig.text(.05, .92, f"COMMERCIAL ANALYTICS     /     0{number}", color=TEAL,
             weight="bold", fontsize=11)
    fig.text(.05, .835, title, weight="bold", fontsize=24)
    fig.text(.05, .78, subtitle, color=GREY, fontsize=13)
    for ax in fig.axes:
        ax.tick_params(length=0, pad=9)
        ax.grid(axis="x", color="#E1E9ED")
    return fig, axes


def save(fig, name, note):
    fig.text(.05, .045, note, color=GREY, fontsize=11)
    path = OUT / name
    fig.savefig(path, facecolor="white", dpi=180)
    plt.close(fig)
    print(path.name, path.stat().st_size, "bytes")


def waterfall(w):
    fig, ax = page(1, "From list revenue to pocket margin",
                   "Each percentage uses list revenue as the denominator. Amounts are in millions of USD.")
    fig.subplots_adjust(left=.065, right=.99, top=.65, bottom=.19)
    keys = "list_usd discount invoice rebates freight payment credits pocket cogs service margin".split()
    labels = ["List", "Invoice\ndiscount", "Invoice", "Rebates", "Freight", "Payment\ndiscounts",
              "Returns", "Pocket\nrevenue", "COGS", "Cost to\nserve", "Pocket\nmargin"]
    level = 0
    for i, key in enumerate(keys):
        total = key in ["list_usd", "invoice", "pocket", "margin"]
        value = w[key] / 1e6
        color = TEAL if key == "margin" else BLUE if total else ORANGE
        if i:
            ax.plot([i-.67, i-.33], [level, level], color=GREY, linewidth=1)
        level = value if total else level - value
        ax.bar(i, value, bottom=0 if total else level, width=.66, color=color)
        sign = "" if total else "−"
        ax.text(i, 1.13, f"{sign}${value:.2f}", transform=ax.get_xaxis_transform(),
                ha="center", color=color, weight="bold", fontsize=11)
        ax.text(i, 1.055, f"{100*w[key]/w['list_usd']:.2f}%", transform=ax.get_xaxis_transform(),
                ha="center", color=GREY, fontsize=10)
    ax.set_xticks(range(len(keys)), labels, fontsize=11)
    ax.set_xlim(-.55, len(keys)-.45)
    ax.grid(False)
    ax.grid(axis="y", color="#E1E9ED")
    save(fig, "01_pocket_price_waterfall.png",
         "Blue bars show revenue subtotals. Orange bars show deductions and costs. Green shows profit after service costs.")


def mirages(k):
    fig, ax = page(2, "Profitable invoices can hide account losses",
                   f"These accounts lost ${k['mirage_loss']/1e6:.2f}M after concessions and service costs.")
    fig.subplots_adjust(top=.68)
    accounts = k["mirages"]
    y = np.arange(len(accounts))
    left = np.array([a["pocket_pct"] for a in accounts])
    right = np.array([a["invoice_pct"] for a in accounts])
    ax.axvline(0, color=GREY, lw=1.2)
    ax.hlines(y, left, right, color="#C6D5DE", lw=4)
    for values, color, label, offset in [(left, ORANGE, "Pocket margin", -1),
                                         (right, BLUE, "Invoice margin", 1)]:
        ax.scatter(values, y, s=160, color=color, label=label, zorder=3)
        for row, value in enumerate(values):
            ax.text(value+offset, row, f"{value:.2f}%", va="center", weight="bold",
                    ha="right" if offset < 0 else "left", color=color)
    ax.set_yticks(y, [f"Account {a['customer_id']}" for a in accounts])
    ax.set_xlim(left.min()-6, right.max()+6)
    ax.set_ylim(len(y)-.5, -.6)
    ax.xaxis.set_major_formatter("{x:.0f}%")
    ax.legend(loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(.5, 1.15))
    save(fig, "02_margin_mirage_accounts.png",
         "Invoice margin uses invoice revenue. Pocket margin uses pocket revenue. Accounts are ordered by dollar loss.")


def opportunities(k):
    fig, axes = page(3, f"${k['recovery']/1e6:.2f}M in modeled margin recovery",
                     "Test the price floor first for commercial feasibility. Review excess discounts with regional sales leads.", 2)
    fig.subplots_adjust(left=.155, top=.64)
    reps = k["top_reps"]
    levers = k["levers"]
    panels = [("Recovery by lever", ["Residual floor", "Discount caps", "Freight rules", "Payment terms"],
               [levers[key] for key in ["floor_usd", "override_usd", "freight_bleed_usd", "unearned_usd"]], TEAL),
              ("Largest over-cap discounts", [f"Rep {r['rep_id']} · {r['region']}" for r in reps],
               [r["excess"] for r in reps], BLUE)]
    for ax, (title, labels, values, color) in zip(axes, panels):
        ax.set_title(title, loc="left", pad=14, weight="bold", color=INK)
        bars = ax.barh(labels, values, color=color, height=.48)
        ax.invert_yaxis()
        ax.set_xlim(0, max(values)*1.4)
        ax.bar_label(bars, labels=[f"${v:,.0f}" for v in values], padding=7, fontsize=11)
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(4))
        ax.xaxis.set_major_formatter(lambda v, _: f"${v/1000:,.0f}k")
    save(fig, "03_recovery_levers_and_hotspots.png",
         "The floor covers only the gap left after caps, freight and payment terms. Rep amounts are part of the discount total.")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    data = json.loads((OUT.parent / "kpi_snapshot.json").read_text())
    waterfall(data["waterfall"])
    mirages(data)
    opportunities(data)
