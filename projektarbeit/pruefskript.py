"""Rechnet alle Zahlen des Papers aus den Quelldaten nach und erzeugt die Abbildungen.

Aufruf im Projektordner:  python projektarbeit/pruefskript.py
Schreibt projektarbeit/zahlen.txt und projektarbeit/abbildungen/*.pdf (dafür ist matplotlib nötig).
"""

import os
import sys
from pathlib import Path

ORDNER = Path(__file__).resolve().parent
os.chdir(ORDNER.parent)
sys.path.insert(0, str(ORDNER.parent))

import numpy as np
import pandas as pd
import build

raw = {k: build.read(k, build.BASE / p.name) for k, p in build.SOURCES.items()}
t = build.calculate(raw)
m, s = t["monitor"], t["standorte"]
ids = set(m.ortsbezirk_id)
s = s[s.ortsbezirk_id.isin(ids)]
jahr = m.jahr.max()
z = m[m.jahr == jahr].set_index("bezirk")
e = s[s.start <= jahr]
zeilen = []


def out(titel, wert=""):
    zeilen.append(f"\n## {titel}\n{wert.round(2).to_string() if hasattr(wert, 'to_string') else wert}")


g = m.groupby("jahr")[["kfz", "bev", "phev", "efz", "neue_bev", "neue_phev", "ladepunkte",
                       "ladepunkte_ohne_hub", "leistung_kw", "leistung_kw_ohne_hub", "afir_soll_kw",
                       "einwohner", "fehlende_lp", "gefiltert"]].sum()
g["quote"] = g.efz / g.ladepunkte
g["quote_ohne_hub"] = g.efz / g.ladepunkte_ohne_hub
g["bev_quote"] = g.bev / g.ladepunkte
g["bev_pct"] = 100 * g.bev / g.kfz
g["efz_pct"] = 100 * g.efz / g.kfz
g["afir"] = 100 * g.leistung_kw / g.afir_soll_kw
g["afir_ohne_hub"] = 100 * g.leistung_kw_ohne_hub / g.afir_soll_kw
g["nachholbedarf"] = m[m.klasse == "Nachholbedarf"].groupby("jahr").size()
g["ohne_ladepunkt"] = m[m.ladepunkte == 0].groupby("jahr").size()
g["efz_ohne_ladepunkt"] = m[m.ladepunkte == 0].groupby("jahr").efz.sum()
out("Gesamtstadt (26 Ortsbezirke)", g.T)

rang = z.sort_values("quote_efz_ohne_hub")[
    ["efz", "bev", "ladepunkte", "ladepunkte_ohne_hub", "quote_efz_ohne_hub", "afir_ohne_hub_pct",
     "fehlende_lp", "gefiltert", "gefiltert_ohne_hub", "klasse"]]
out(f"Ortsbezirke {jahr}", rang)

rad = []
for a in (100, 150, 200, 250, 300):
    wohn = e.wohn_m <= a
    nah = lambda b: (e.bahn_m <= b) | (e.zentrum_m <= b)
    lp = lambda maske: int(e.ladepunkte[maske].sum())
    hub = e.hub_ab <= jahr
    rad.append([a, lp(wohn), lp(wohn & ~nah(200)), lp(wohn & ~nah(a)), lp(wohn & ~nah(200) & ~hub)])
out("Radien", pd.DataFrame(rad, columns=["Radius", "Wohnumfeld", "Ausschluss 200", "Ausschluss = Radius", "Ausschluss 200, ohne Hubs"]))

wq = []
for a in (100, 150, 200, 250, 300):
    nur = e[(e.wohn_m <= a) & (e.bahn_m > 200) & (e.zentrum_m > 200) & ~(e.hub_ab <= jahr)]
    lp = z.ortsbezirk_id.map(nur.groupby("ortsbezirk_id").ladepunkte.sum()).fillna(0)
    q = (z.efz / lp.replace(0, np.nan)).fillna(np.inf)
    wq.append([a, z.efz.sum() / lp.sum(), int((q > 20).sum()), ", ".join(q[(q > 20) & (z.quote_efz_ohne_hub <= 20)].index)])
out("Quote nach Wohnortfilter, ohne Hubs", pd.DataFrame(wq, columns=["Radius", "Quote", "Nachholbedarf", "neu mit Nachholbedarf"]))
wq = []
for a in (100, 150, 200, 250, 300):
    nur = e[(e.wohn_m <= a) & (e.bahn_m > a) & (e.zentrum_m > a) & ~(e.hub_ab <= jahr)]
    lp = z.ortsbezirk_id.map(nur.groupby("ortsbezirk_id").ladepunkte.sum()).fillna(0)
    wq.append([a, z.efz.sum() / lp.sum(), int((z.efz > 20 * lp).sum())])
out("Quote nach Wohnortfilter, beide Radien gleich, ohne Hubs", pd.DataFrame(wq, columns=["Radius", "Quote", "Nachholbedarf"]))
out("Bezirke unter der EU-Leistungsvorgabe", f"{(z.afir_ohne_hub_pct < 100).sum()}")

sel = e.wohn & ~e.bahn & ~e.zentrum
hub = e.hub_ab <= jahr
art = pd.DataFrame({n: e[k][["ladepunkte", "ladepunkte_ac", "ladepunkte_dc", "nennleistung_kw"]].sum() for n, k in
    {"alle": e.wohn | ~e.wohn, "ohne Hubs": ~hub, "Wohnumfeld": e.wohn & ~hub, "Auswahl ohne Hubs": sel & ~hub}.items()}).T
art["dc_pct"] = 100 * art.ladepunkte_dc / art.ladepunkte
out("Stromart", art)
park = e[e.sammelkoordinate]
out("Parkhaus Elsässer Platz", park[["wohn_m", "bahn_m", "zentrum_m"]].iloc[0])

r = z.assign(kfz_1000=1000 * z.kfz / z.einwohner)
alt = m[m.jahr == 2024].set_index("bezirk")
r["klein_pct"] = alt.klein_pct
merk = ["klein_pct", "alter_jahre", "dichte", "kfz_1000"]
ziele = ["quote_efz_ohne_hub", "afir_ohne_hub_pct", "bev_1000", "efz_pct"]
out("Spearman", r[merk + ziele].rank().corr().loc[merk + ["afir_ohne_hub_pct"], ziele])
out("Pearson", r[merk + ziele].corr().loc[merk, ziele])

sens = []
for name, fz in (("BEV + PHEV", "efz"), ("nur BEV", "bev")):
    for ab in ((50, 100, 20, 10**9) if fz == "efz" else (50,)):
        ort = e.groupby(["breitengrad", "laengengrad", "strasse", "hausnummer"], dropna=False).ladepunkte.transform("sum")
        klein = e[ort < ab].groupby("ortsbezirk_id")
        lp = z.ortsbezirk_id.map(klein.ladepunkte.sum()).fillna(0)
        kw = z.ortsbezirk_id.map(klein.nennleistung_kw.sum()).fillna(0)
        q = (z[fz] / lp.replace(0, np.nan)).fillna(np.inf)
        soll = 1.3 * z.bev + (0.8 * z.phev if fz == "efz" else 0)
        sens.append([name, ab, z[fz].sum() / lp.sum(), int((q > 20).sum()), 100 * kw.sum() / soll.sum(),
                     int(np.ceil(z[fz] / 10 - lp).clip(lower=0).sum()), ", ".join(q.nlargest(5).index)])
out("Definitionen", pd.DataFrame(sens, columns=["Fahrzeuge", "Hub ab", "Quote", "Nachholbedarf", "AFIR", "fehlend", "Schlusslichter"]))
out("Mitte und Nordost", m[m.bezirk.isin(["Mitte", "Nordost"]) & m.jahr.isin([2024, 2025])].set_index(["bezirk", "jahr"])[
    ["einwohner", "alter_jahre", "klein_pct", "bev", "phev", "efz", "ladepunkte", "ladepunkte_ohne_hub", "quote_efz_ohne_hub", "efz_1000", "bev_1000"]].T)
q = z.quote_efz_ohne_hub
gesamt = z.efz.sum() / z.ladepunkte_ohne_hub.sum()
beide = int(e.ladepunkte[e.wohn & e.bahn & e.zentrum].sum())
assert int(e.ladepunkte[e.wohn & (e.bahn | e.zentrum)].sum()) == int(
    e.ladepunkte[e.wohn & e.bahn].sum() + e.ladepunkte[e.wohn & e.zentrum].sum() - beide)
out("Zusatzwerte", f"Median {q.median():.2f}, Bezirke über Stadtquote {(q > gesamt).sum()}, Überschneidung Bahnhof und Zentrum {beide}")
out("BEV in Bezirken ohne Ladepunkt", m[m.ladepunkte == 0].groupby("jahr").bev.sum())
v = m[m.jahr == 2024].set_index("bezirk")
out("Pearson 2024", v[["alter_jahre", "klein_pct", "dichte", "quote_efz_ohne_hub", "lp_1000"]].corr())
out("Pearson 2024 ohne Bezirk 06", v[v.ortsbezirk_id != "06"][["klein_pct", "lp_1000"]].corr())
(ORDNER / "zahlen.txt").write_text("\n".join(zeilen).strip() + "\n")
print("\n".join(zeilen))

try:
    import matplotlib
except ImportError:
    sys.exit("matplotlib fehlt, Abbildungen übersprungen")
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "STIXGeneral"], "font.size": 9,
                     "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42})
BLAU, ORANGE, GRUEN, LILA = "#2D52E4", "#B8520D", "#007C78", "#8250CC"
ziel = ORDNER / "abbildungen"
ziel.mkdir(exist_ok=True)
komma = lambda v, n=1: f"{v:.{n}f}".replace(".", ",")

fig, ax = plt.subplots(figsize=(3.6, 2.1))
for sp, farbe, name, dy in (("quote_ohne_hub", ORANGE, "ohne Ladehubs", 1.1), ("quote", BLAU, "alle Ladepunkte", -2.6)):
    ax.plot(g.index, g[sp], "-o", color=farbe, lw=1.8, ms=4)
    ax.text(jahr + .12, g[sp].iloc[-1] + dy, f"{komma(g[sp].iloc[-1])} {name}", color="black", va="center", fontsize=8)
ax.axhline(10, color="#666", lw=.8, ls="--")
ax.text(2021, 10.5, "Richtwert 10", fontsize=8, color="#444")
ax.set(ylim=(0, 30), xlim=(2020.8, jahr + 1.9), xticks=list(g.index), ylabel="E-Fahrzeuge je Ladepunkt")
fig.savefig(ziel / "zeitreihe.pdf", bbox_inches="tight")
