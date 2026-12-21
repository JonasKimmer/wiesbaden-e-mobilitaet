"""Erzeugt die Abbildungen des Papers aus den Ergebnissen der Datenstrecke (data/processed).

Aufruf aus dem Projektordner:  .venv/bin/python paper/abbildungen.py
Benötigt matplotlib (paper/requirements.txt).
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Patch, Polygon  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "paper" / "abbildungen"
OUT.mkdir(exist_ok=True)
STICHTAG = "2025-12-31"

INK, MUTED, RULE = "#16181d", "#5b616e", "#d9dce1"
BLAU, ORANGE = "#257de0", "#f47230"
STATUS = {"gut": "#0aac23", "angespannt": "#fbb315", "nachholbedarf": "#dc3c3d", "keine": "#dc3c3d"}

plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 8, "axes.edgecolor": RULE, "axes.labelcolor": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#eef0f3", "grid.linewidth": 0.6, "legend.frameon": False,
})

k = pd.read_csv(ROOT / "data/processed/kennzahlen_ortsbezirk.csv", dtype={"ortsbezirk_id": str})
g = pd.read_csv(ROOT / "data/processed/kennzahlen_gesamtstadt.csv", parse_dates=["datum"])
d = k[(k.stichtag == STICHTAG) & (k.ortsbezirk_id != "99")].copy()
d["name"] = d.ortsbezirk_name.str.replace(", ", "/", regex=False)


def karte() -> None:
    """Versorgungsklassen je Ortsbezirk (E-Fahrzeuge je Ladepunkt ohne Ladehub)."""
    geo = json.loads((ROOT / "data/raw/ortsbezirke_wiesbaden.geojson").read_text())
    status = dict(zip(d.ortsbezirk_id, d.status))
    fig, ax = plt.subplots(figsize=(3.0, 3.0))
    for f in geo["features"]:
        oid = f["properties"]["ortsbezirk_id"]
        geom = f["geometry"]
        polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        for p in polys:
            ax.add_patch(Polygon(p[0], closed=True, facecolor=STATUS.get(status.get(oid), "#eeeeee"),
                                 edgecolor="white", linewidth=0.6, alpha=0.85))
    ax.autoscale()
    ax.set_aspect(1 / 0.64)  # Breitengrad ~50°: 1° Länge ≈ 0,64° Breite
    ax.axis("off")
    ax.legend(handles=[Patch(color=STATUS["gut"], label="gut (≤ 10)"),
                       Patch(color=STATUS["angespannt"], label="angespannt (10–20)"),
                       Patch(color=STATUS["nachholbedarf"], label="Nachholbedarf (> 20)")],
              loc="upper left", bbox_to_anchor=(1.0, 0.95), fontsize=7, title="E-Fz je Ladepunkt\n(ohne Ladehub)",
              title_fontsize=7, alignment="left")
    fig.savefig(OUT / "karte_versorgung.pdf", bbox_inches="tight")
    plt.close(fig)


def zeitreihe() -> None:
    """Kernkennzahl der Gesamtstadt mit und ohne Ladehub, Richtwert als Referenzlinie."""
    fig, ax = plt.subplots(figsize=(3.4, 2.0))
    ax.plot(g.datum, g.e_fz_je_ladepunkt, color=BLAU, lw=1.6, marker="o", ms=3, label="alle Ladepunkte")
    ax.plot(g.datum, g.e_fz_je_ladepunkt_ohne_hub, color=ORANGE, lw=1.6, marker="o", ms=3, label="ohne Ladehub")
    ax.axhline(10, color=MUTED, lw=0.8, ls="--")
    ax.text(g.datum.iloc[0], 10.8, "Richtwert 10", color=MUTED, fontsize=7)
    ax.set_ylim(0, 35)
    ax.set_ylabel("E-Fahrzeuge je Ladepunkt")
    jahresenden = g[g.datum.dt.month == 12].datum
    ax.set_xticks(jahresenden, [f"12/{x:%y}" for x in jahresenden])
    ax.legend(loc="upper right", fontsize=7)
    fig.savefig(OUT / "zeitreihe.pdf", bbox_inches="tight")
    plt.close(fig)


def rangvergleich() -> None:
    """Rangfolge nach Ladepunkten (links) und nach Ladeleistung (rechts); Linien verbinden denselben Ortsbezirk."""
    d["rang_lp"] = d.e_fz_je_ladepunkt_ohne_hub.rank(method="first")  # 1 = am besten versorgt
    d["rang_kw"] = (-d.afir_erfuellung_ohne_hub_pct).rank(method="first")
    n = len(d)
    fig, ax = plt.subplots(figsize=(3.4, 4.0))
    ax.grid(False)
    for _, r in d.iterrows():
        sprung = abs(r.rang_lp - r.rang_kw) >= 8
        farbe = INK if sprung else RULE
        ax.plot([0, 1], [r.rang_lp, r.rang_kw], color=farbe, lw=1.2 if sprung else 0.8, zorder=2 if sprung else 1)
        ax.scatter([0], [r.rang_lp], s=14, color=STATUS[r.status], zorder=3, edgecolor="white", linewidth=0.4)
        ax.scatter([1], [r.rang_kw], s=14, color=STATUS[r.afir_status], zorder=3, edgecolor="white", linewidth=0.4)
        ax.text(-0.04, r.rang_lp, f"{r['name']} ({r.e_fz_je_ladepunkt_ohne_hub:.1f})".replace(".", ","),
                ha="right", va="center", fontsize=6, color=INK if sprung else MUTED)
        ax.text(1.04, r.rang_kw, f"{r['name']} ({r.afir_erfuellung_ohne_hub_pct:.0f} %)",
                ha="left", va="center", fontsize=6, color=INK if sprung else MUTED)
    ax.set_xlim(-0.9, 1.9)
    ax.set_ylim(n + 0.8, 0.2)
    ax.set_xticks([0, 1], ["E-Fahrzeuge\nje Ladepunkt", "Erfüllung der\nLeistungsvorgabe"], fontsize=7)
    ax.set_yticks([])
    for s in ("left", "bottom"):
        ax.spines[s].set_visible(False)
    ax.tick_params(length=0)
    fig.savefig(OUT / "rangvergleich.pdf", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    karte()
    zeitreihe()
    rangvergleich()
    print("Abbildungen in", OUT)
