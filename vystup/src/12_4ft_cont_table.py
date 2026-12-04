"""Krok 12: úloha 1 – 4ft-Miner (CleverMiner) a úloha 2 – kontingenční tabulka.

Otázka: které kombinace okolností nehody (místo, podmínky, příčina) aspoň zdvojnásobují podíl těžkých následků?

Vstup:  data/processed/ds_matrix.parquet (krok 11)
Výstup: výpis v terminálu (shrnutí úlohy a seznam pravidel)

Nastavení úlohy:
- antecedent: 1-3 atributy, každý s jednou kategorií (subset, maxlen 1): lokalita, druh_komunikace, smerove_pomery,
  viditelnost_kratce, stav_povrchu, denni_doba, pricina_podskupina; alkohol_vinik jen s kategorií "ano" (typ one),
  aby se nepřidávala nejběžnější kategorie "ne" (artefakt: "nezjištěno" = drobná nehoda); vikend je vyřazen (V s cílem 0,004);
  účastníci (ucast_*, druh_nehody) jsou záměrně vynecháni (patří do úlohy 3),
  denni_doba jako subset, ne seq (kategorie "neznámá" je v pořadí poslední a v sekvenci by se lepila k "večer"),
- sukcedent: tezky_nasledek = ano,
- Base >= 200: počet nehod, kde platí antecedent i sukcedent (tj. počet TĚŽKÝCH nehod v pravidle); celkový počet nehod
  v antecedentu je fourfold[0] + fourfold[1],
- aad >= 1.2: podíl těžkých následků je aspoň o 120 % vyšší než průměr (lift = 1 + aad >= 2,2; průměr je 2,1 %);
  conf se nepoužívá, při průměru 2,1 % by nic neříkal.

Úloha 2 (na konci skriptu): kontingenční tabulka a χ² test (scipy.stats.chi2_contingency) ověřují hypotézu o rychlosti:
podíl těžkých následků u nepřiměřené rychlosti podle skupiny povrchu (sucho / mokro / sníh a náledí) zvlášť mimo obec a v obci.

Spuštění z kořene repozitáře:  python src/12_4ft_cont_table.py
"""
from pathlib import Path

import pandas as pd
from scipy.stats import chi2_contingency
from cleverminer import cleverminer

ATRIBUTY = ["lokalita", "druh_komunikace", "smerove_pomery", "viditelnost_kratce", "stav_povrchu",
            "denni_doba", "pricina_podskupina"]

df = pd.read_parquet(Path("data/processed/ds_matrix.parquet"))[ATRIBUTY + ["alkohol_vinik", "tezky_nasledek"]]
print(f"vstup: {len(df)} řádků, {df.shape[1]} sloupců, NaN: {int(df.isna().sum().sum())}")

clm = cleverminer(
    df=df,
    proc="4ftMiner",
    quantifiers={"Base": 200, "aad": 1.2},
    ante={"attributes": [{"name": a, "type": "subset", "minlen": 1, "maxlen": 1} for a in ATRIBUTY]
          + [{"name": "alkohol_vinik", "type": "one", "value": "ano"}],
          "minlen": 1, "maxlen": 3, "type": "con"},
    succ={"attributes": [{"name": "tezky_nasledek", "type": "one", "value": "ano"}],
          "minlen": 1, "maxlen": 1, "type": "con"},
)
clm.print_summary()
clm.print_rulelist()

# Úloha 2 – kontingenční tabulka a χ² test: ověření pravidla z úlohy 1
# Povrchy slučujeme do tří skupin (jemné dělení má buňky s 0-4 těžkými nehodami, kde χ² nelze použít);
# kategorie "jiný stav povrchu" a "jiné" se vynechávají.
def skupina_povrchu(povrch):
    if povrch.startswith("povrch suchý"):
        return "sucho"
    if povrch.startswith("povrch mokrý"):
        return "mokro"
    if povrch.startswith(("na vozovce je náledí", "souvislá sněhová vrstva")):
        return "sníh/náledí"
    return None


sub = df[df["pricina_podskupina"] == "nepřiměřená rychlost jízdy"].copy()
sub["povrch_skupina"] = sub["stav_povrchu"].map(skupina_povrchu)
sub = sub.dropna(subset=["povrch_skupina"])
print(f"\nNepřiměřená rychlost, povrch ve třech skupinách: {len(sub)} nehod (vynechán jiný/jiné povrch)")

for lokalita in ["mimo obec", "v obci"]:
    s_lok = sub[sub["lokalita"] == lokalita]
    tab = pd.crosstab(s_lok["povrch_skupina"], s_lok["tezky_nasledek"]).loc[["sucho", "mokro", "sníh/náledí"]]
    tab["nehod"] = tab.sum(axis=1)
    tab["podil_tezkych_%"] = (100 * tab["ano"] / tab["nehod"]).round(1)
    chi2, p, df_chi, ocekavane = chi2_contingency(tab[["ano", "ne"]])
    print(f"\n{lokalita}:")
    print(tab)
    print(f"χ² = {chi2:.1f}, df = {df_chi}, p = {p:.1e}, min. očekávaná četnost = {ocekavane.min():.0f}"
          f" ({'podmínka > 5 splněna' if ocekavane.min() > 5 else 'POZOR: podmínka > 5 nesplněna'})")
