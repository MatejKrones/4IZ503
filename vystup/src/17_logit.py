"""Krok 17: úloha 7 – logistická regrese (interpretovatelný model těžkého následku, srovnání se stromem A).

Otázka: o kolik se při stejných ostatních okolnostech mění šance na těžký následek (odds ratio, OR)?

Vstup:  data/processed/ds_matrix.parquet (krok 11)
Výstup: výpis v terminálu, docs/logit_or.csv (všechny koeficienty), docs/img/logit_or.png (forest plot)

Data a ochrana proti úniku informací jsou stejné jako u stromu A (16_decision_tree.py):
- bez nehod s neznámou denní dobou (72 085 nehod), alkohol jen jako příznak alkohol_ano (ano vs. ostatní),
  bez drogy_vinik a nejmladsi_ridic_jezdec_kat, sníh jen snih_rano_kat, bez druh_nehody;
- stejné rozdělení 70 % / 30 % (stratify, random_state = 42); model se odhaduje na trénovacích datech.

Model: statsmodels, smf.logit, bez interakcí; u každého nominálního atributu je zadána referenční kategorie
(OR = 1), ostatní kategorie se k ní vztahují. OR = exp(koeficient). Počty nehod a těžkých u kategorií jsou z trénovacích dat.
Práh pro balanced accuracy = podíl těžkých v tréninku (ne 0,5), protože cíl je nevyvážený.

Spuštění z kořene repozitáře:  python src/17_logit.py
"""
import re
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.metrics import balanced_accuracy_score, roc_auc_score
from sklearn.model_selection import train_test_split

matplotlib.use("Agg")  # kreslení do souboru, bez okna
import matplotlib.pyplot as plt  # noqa: E402

# atribut -> referenční kategorie
REFERENCE = {
    "lokalita": "v obci",
    "druh_komunikace": "komunikace místní",
    "smerove_pomery": "přímý úsek",
    "viditelnost_kratce": "den, nezhoršená",
    "stav_povrchu": "povrch suchý (neznečištěný)",
    "denni_doba": "odpoledne",
    "pricina_podskupina": "nevěnování se řízení",
    "snih_rano_kat": "bez sněhu",
}
BINARNI = ["ucast_chodce", "ucast_motocyklu", "ucast_cyklisty", "alkohol_ano"]

df = pd.read_parquet(Path("data/processed/ds_matrix.parquet"))
d = df[df["denni_doba"] != "neznámá"].copy()
print(f"matice: {len(df)} nehod, po vyřazení neznámé denní doby {len(d)}, těžkých {int((d['tezky_nasledek'] == 'ano').sum())}")

# převod na prosté řetězce (pořadové kategorie by formula chápala jinak) a příznaky 0/1
for a in REFERENCE:
    d[a] = d[a].astype(str)
for u in BINARNI[:3]:
    d[u] = (d[u] == "ano").astype(int)
d["alkohol_ano"] = (d["alkohol_vinik"] == "ano").astype(int)
d["y"] = (d["tezky_nasledek"] == "ano").astype(int)

tr, te = train_test_split(d, test_size=0.3, stratify=d["y"], random_state=42)
print(f"trénink {len(tr)} nehod ({int(tr['y'].sum())} těžkých), test {len(te)} nehod ({int(te['y'].sum())} těžkých)")


def vzorec(atributy):
    """Vzorec smf.logit: nominální atributy s referenční kategorií + binární příznaky."""
    cleny = [f'C({a}, Treatment(reference="{REFERENCE[a]}"))' for a in atributy] + BINARNI
    return "y ~ " + " + ".join(cleny)


model = smf.logit(vzorec(list(REFERENCE)), data=tr).fit(disp=False, maxiter=200)
konvergence = bool(model.mle_retvals["converged"])

# ---- 1. tabulka koeficientů --------------------------------------------------------------------------------------
ci = np.exp(model.conf_int())
radky = []
for jmeno in model.params.index:
    if jmeno == "Intercept":
        continue
    if jmeno in BINARNI:
        atribut, kategorie, maska = jmeno, "ano", tr[jmeno] == 1
    else:
        atribut = re.match(r"C\((\w+),", jmeno).group(1)
        kategorie = re.search(r"\[T\.(.*)\]$", jmeno).group(1)
        maska = tr[atribut] == kategorie
    radky.append({"atribut": atribut, "kategorie": kategorie, "OR": np.exp(model.params[jmeno]),
                  "OR_dolni": ci.loc[jmeno, 0], "OR_horni": ci.loc[jmeno, 1], "p": model.pvalues[jmeno],
                  "nehod": int(maska.sum()), "tezkych": int(tr.loc[maska, "y"].sum())})
tab = pd.DataFrame(radky)
tab["sirka_ci"] = np.log(tab["OR_horni"] / tab["OR_dolni"])  # šířka intervalu na logaritmické škále
Path("docs").mkdir(exist_ok=True)
tab.round({"OR": 3, "OR_dolni": 3, "OR_horni": 3, "sirka_ci": 2}).to_csv("docs/logit_or.csv", index=False, encoding="utf-8")

pd.set_option("display.width", 250)
pd.set_option("display.max_colwidth", 45)
pd.set_option("display.max_rows", 200)
print("\nReference: " + "; ".join(f"{a} = {r}" for a, r in REFERENCE.items()))
print("\nVšechny koeficienty seřazené podle OR (nehod a těžkých z trénovacích dat):")
print(tab.sort_values("OR", ascending=False)[["atribut", "kategorie", "OR", "OR_dolni", "OR_horni", "p", "nehod", "tezkych"]]
      .to_string(index=False, float_format=lambda v: f"{v:.3g}"))
print("\nJen p < 0,05:")
print(tab[tab["p"] < 0.05].sort_values("OR", ascending=False)[["atribut", "kategorie", "OR", "OR_dolni", "OR_horni", "p", "nehod", "tezkych"]]
      .to_string(index=False, float_format=lambda v: f"{v:.3g}"))

# ---- 2. kvalita modelu a varování --------------------------------------------------------------------------------
print(f"\nPozorování: {int(model.nobs)}, McFaddenovo pseudo R²: {model.prsquared:.4f}, konvergence: {konvergence}")
print("\nUpozornění na extrémní odhady (0 těžkých nehod v kategorii nebo horní/dolní mez OR > 100):")
extremni = tab[(tab["tezkych"] == 0) | (tab["OR_horni"] / tab["OR_dolni"] > 100)]
print(extremni[["atribut", "kategorie", "OR", "OR_dolni", "OR_horni", "nehod", "tezkych"]].to_string(index=False)
      if len(extremni) else "žádné")

# ---- 3. metriky na testu -----------------------------------------------------------------------------------------
p_te = model.predict(te)
prah = tr["y"].mean()
print(f"\nTest: ROC AUC {roc_auc_score(te['y'], p_te):.3f} | balanced accuracy {balanced_accuracy_score(te['y'], (p_te >= prah).astype(int)):.3f}"
      f" (práh = podíl těžkých v tréninku {prah:.4f}) | strom A: 0,784 / 0,713")

# ---- 4. forest plot: 10 největších a 5 nejmenších OR -------------------------------------------------------------
vyber = pd.concat([tab.nlargest(10, "OR"), tab.nsmallest(5, "OR")]).drop_duplicates().sort_values("OR")
popisky = [f"{r.kategorie[:40]} ({r.atribut})" for r in vyber.itertuples()]
fig, ax = plt.subplots(figsize=(11, 7))
pozice = np.arange(len(vyber))
ax.errorbar(vyber["OR"], pozice, xerr=[vyber["OR"] - vyber["OR_dolni"], vyber["OR_horni"] - vyber["OR"]], fmt="o", color="#1f4e79", capsize=3)
ax.axvline(1, color="gray", linestyle="--")
ax.set_xscale("log")
ax.set_yticks(pozice)
ax.set_yticklabels(popisky, fontsize=8)
ax.set_xlabel("odds ratio (logaritmická osa) s 95% intervalem, vztaženo k referenční kategorii")
ax.set_title("Logistická regrese: 10 největších a 5 nejmenších OR pro těžký následek")
fig.tight_layout()
Path("docs/img").mkdir(parents=True, exist_ok=True)
fig.savefig("docs/img/logit_or.png", dpi=150)
print("graf uložen: docs/img/logit_or.png")

# ---- 5. kolinearita lokalita × druh_komunikace -------------------------------------------------------------------
print("\nŠířka 95% intervalu OR na log škále (ln horní/dolní) – průměr za atribut, bez kategorií s 0 těžkých:")
print(tab[tab["tezkych"] > 0].groupby("atribut")["sirka_ci"].mean().round(2).sort_values(ascending=False).to_string())
bez_komunikace = smf.logit(vzorec([a for a in REFERENCE if a != "druh_komunikace"]), data=tr).fit(disp=False, maxiter=200)
jmeno_lok = [j for j in bez_komunikace.params.index if "lokalita" in j][0]
ci2 = np.exp(bez_komunikace.conf_int().loc[jmeno_lok])
print(f"\nOR lokalita (mimo obec) s druh_komunikace: {tab[tab['atribut'] == 'lokalita']['OR'].iloc[0]:.2f}"
      f" ({tab[tab['atribut'] == 'lokalita']['OR_dolni'].iloc[0]:.2f}-{tab[tab['atribut'] == 'lokalita']['OR_horni'].iloc[0]:.2f})")
print(f"OR lokalita (mimo obec) bez druh_komunikace: {np.exp(bez_komunikace.params[jmeno_lok]):.2f} ({ci2[0]:.2f}-{ci2[1]:.2f})")
