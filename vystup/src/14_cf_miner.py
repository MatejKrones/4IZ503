"""Krok 14: úloha 4 – CF-Miner (CleverMiner): kde se mění rozložení následků nehod?

Otázka: za jakých okolností je zranění častější než nehoda jen s hmotnou škodou (histogram nasledek_kategorie nerostoucí
jen v celých datech: jen škoda 74 % > lehké zranění 23 % > těžké 1,7 % > usmrcení 0,5 %)?

Vstup:  data/processed/ds_matrix.parquet (krok 11)
Výstup: výpis v terminálu (shrnutí úlohy a seznam pravidel s histogramy)

Jak CF-Miner funguje: pro každou podmnožinu nehod (cond) spočítá histogram cílového atributu (target) v pořadí jeho
kategorií a vyhodnotí jeho tvar. Pořadí kategorií je proto důležité: jen škoda < lehké < těžké < usmrcení (od nejlehčího).

Kvantifikátory (ověřeno v kódu CleverMineru 1.2.8):
- Base: počet nehod v podmnožině (zde 500),
- S_Up: nejdelší řada po sobě jdoucích kroků NAHORU v histogramu (krok = další sloupec je vyšší než předchozí);
  S_Up = 1 tedy znamená "histogram aspoň jednou stoupne", tj. je tam aspoň jeden lokální nárůst,
- min_step_size (zde 50 nehod) / min_rel_step_size: nejmenší velikost kroku, který se za krok počítá; bez něj se za stoupání
  počítal i nepatrný rozdíl dvou malých sloupců na konci histogramu (např. 7 těžkých vs. 8 usmrcených nehod), což je šum.

Spuštění z kořene repozitáře:  python src/14_cf_miner.py
"""
from pathlib import Path

import pandas as pd
from cleverminer import cleverminer

PORADI = ["jen hmotná škoda", "lehké zranění", "těžké zranění", "usmrcení"]  # od nejlehčího následku
ATRIBUTY = ["lokalita", "druh_komunikace", "smerove_pomery", "viditelnost_kratce", "stav_povrchu", "pricina_podskupina"]
UCASTNICI = ["ucast_motocyklu", "ucast_cyklisty", "ucast_chodce"]  # jen kategorie "ano" (typ one)

df = pd.read_parquet(Path("data/processed/ds_matrix.parquet"))[ATRIBUTY + UCASTNICI + ["nasledek_kategorie"]]
df["nasledek_kategorie"] = pd.Categorical(df["nasledek_kategorie"], categories=PORADI, ordered=True)
print(f"vstup: {len(df)} řádků, NaN: {int(df.isna().sum().sum())}")
print("celkový histogram:", df["nasledek_kategorie"].value_counts(sort=False).to_dict())

clm = cleverminer(
    df=df, proc="CFMiner", target="nasledek_kategorie",
    quantifiers={"Base": 500, "S_Up": 1, "min_step_size": 50},
    cond={"attributes": [{"name": a, "type": "subset", "minlen": 1, "maxlen": 1} for a in ATRIBUTY]
          + [{"name": u, "type": "one", "value": "ano"} for u in UCASTNICI],
          "minlen": 1, "maxlen": 2, "type": "con"},
)
clm.print_summary()
clm.print_rulelist()