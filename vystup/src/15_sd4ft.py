"""Krok 15: úloha 5 – SD4ft-Miner (CleverMiner): za jakých okolností Praha bezpečnější není?

Otázka: BI ukázalo, že Praha má nejnižší podíl těžkých následků (v datech 1,6 % nehod proti 2,2 % mimo Prahu).
SD4ft-Miner porovná dvě skupiny nehod (Praha vs. zbytek ČR) a najde okolnosti, kde je podíl těžkých následků v Praze
aspoň stejný jako jinde, tedy výjimky z "Praha je bezpečnější".

Vstup:  data/processed/ds_matrix.parquet (krok 11)
Výstup: výpis v terminálu (shrnutí úlohy a seznam pravidel)

Nastavení úlohy (kvantifikátory ověřeny v kódu CleverMineru 1.2.8):
- frst / scnd: porovnávané skupiny, praha = ano (Praha) a praha = ne (zbytek ČR),
- ante: 1-2 atributy (druh_komunikace, smerove_pomery, viditelnost_kratce, denni_doba, pricina_podskupina jako subset;
  ucast_chodce, ucast_motocyklu, ucast_cyklisty jen s hodnotou "ano"); lokalita záměrně chybí (Praha je skoro celá "v obci"),
- succ: tezky_nasledek = ano,
- Base1, Base2: počet TĚŽKÝCH nehod v pravidle v 1. skupině (Praha) a ve 2. skupině (zbytek); v Praze je těžkých nehod
  jen 175, proto nízký práh 20; pravidla s 20-30 těžkými nehodami je třeba brát opatrně,
- Ratioconf >= 1.0: podíl těžkých následků v Praze děleno podílem mimo Prahu (conf1 / conf2) je aspoň 1,
  tj. v Praze není bezpečněji (v celku je poměr 1,59 / 2,22 = 0,72).

Spuštění z kořene repozitáře:  python src/15_sd4ft.py
"""
from pathlib import Path

import pandas as pd
from cleverminer import cleverminer

ATRIBUTY = ["druh_komunikace", "smerove_pomery", "viditelnost_kratce", "denni_doba", "pricina_podskupina"]
UCASTNICI = ["ucast_chodce", "ucast_motocyklu", "ucast_cyklisty"]

df = pd.read_parquet(Path("data/processed/ds_matrix.parquet"))[["kraj"] + ATRIBUTY + UCASTNICI + ["tezky_nasledek"]]
df["praha"] = (df["kraj"] == "Hlavní město Praha").map({True: "ano", False: "ne"})
df = df.drop(columns="kraj")
for skupina, x in df.groupby("praha"):
    print(f"praha = {skupina}: {len(x)} nehod, těžkých {int((x['tezky_nasledek'] == 'ano').sum())} "
          f"({100 * (x['tezky_nasledek'] == 'ano').mean():.2f} %)")

clm = cleverminer(
    df=df, proc="SD4ftMiner",
    quantifiers={"Base1": 20, "Base2": 20, "Ratioconf": 1.0},
    ante={"attributes": [{"name": a, "type": "subset", "minlen": 1, "maxlen": 1} for a in ATRIBUTY]
          + [{"name": u, "type": "one", "value": "ano"} for u in UCASTNICI],
          "minlen": 1, "maxlen": 2, "type": "con"},
    succ={"attributes": [{"name": "tezky_nasledek", "type": "one", "value": "ano"}], "minlen": 1, "maxlen": 1, "type": "con"},
    frst={"attributes": [{"name": "praha", "type": "one", "value": "ano"}], "minlen": 1, "maxlen": 1, "type": "con"},
    scnd={"attributes": [{"name": "praha", "type": "one", "value": "ne"}], "minlen": 1, "maxlen": 1, "type": "con"},
)
clm.print_summary()
clm.print_rulelist()
