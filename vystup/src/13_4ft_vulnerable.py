"""Krok 13: úloha 3 – 4ft-Miner pro zranitelné účastníky (motocykl, chodec, cyklista).

Otázka: za jakých okolností končí těžce nehody, kterých se účastní motocykl, chodec nebo cyklista?
Tito účastníci mají těžký následek už sami o sobě mnohem častěji než průměr (2,1 %).

Vstup:  data/processed/ds_matrix.parquet (krok 11)
Výstup: výpis v terminálu (shrnutí úlohy a seznam pravidel pro každou podmínku)

Nastavení úlohy (liší se od úlohy 1):
- cond (podmínka): úloha běží jen na nehodách s daným účastníkem (ucast_motocyklu / ucast_chodce / ucast_cyklisty = ano).
  Kvantifikátory se počítají uvnitř této podmnožiny, tedy aad je vůči průměru v ní (10,4 % / 12,9 % / 7,3 %), ne vůči 2,1 %.
- ante: 1-2 atributy (subset, maxlen 1) z místa, podmínek, příčiny, věku nejmladšího řidiče a měsíce; ucast_* a druh_nehody
  se nepoužívají (druh_nehody je s ucast_chodce téměř totožný, V = 0,97),
- succ: tezky_nasledek = ano,
- Base: počet TĚŽKÝCH nehod v pravidle; podmnožiny jsou malé (299-411 těžkých nehod), proto prah 50 (u cyklistů 40) místo 200,
- aad >= 0.5: podíl těžkých následků je aspoň o 50 % vyšší než průměr podmnožiny (lift >= 1,5; jinak by se pravidla
  vůči už tak vysokému průměru nedala rozlišit); conf se nepoužívá.

Spuštění z kořene repozitáře:  python src/13_4ft_vulnerable.py
"""
from pathlib import Path

import pandas as pd
from cleverminer import cleverminer

ATRIBUTY = ["lokalita", "druh_komunikace", "smerove_pomery", "viditelnost_kratce", "denni_doba",
            "pricina_podskupina", "nejmladsi_ridic_jezdec_kat", "mesic"]
PODMINKY = [("ucast_motocyklu", 50), ("ucast_chodce", 50), ("ucast_cyklisty", 40)]  # (podmínka, Base)
AAD = 0.5

df = pd.read_parquet(Path("data/processed/ds_matrix.parquet"))
df = df[ATRIBUTY + [p for p, _ in PODMINKY] + ["tezky_nasledek"]]
print(f"vstup: {len(df)} řádků, NaN: {int(df.isna().sum().sum())}")

for podminka, base in PODMINKY:
    sub = df[df[podminka] == "ano"]
    prumer = (sub["tezky_nasledek"] == "ano").mean()
    print(f"\n{'=' * 100}\nPodmínka {podminka} = ano: {len(sub)} nehod, těžký následek {100 * prumer:.1f} %, "
          f"těžkých nehod {int((sub['tezky_nasledek'] == 'ano').sum())}; Base >= {base}, aad >= {AAD}")
    clm = cleverminer(
        df=df, proc="4ftMiner",
        quantifiers={"Base": base, "aad": AAD},
        cond={"attributes": [{"name": podminka, "type": "one", "value": "ano"}], "minlen": 1, "maxlen": 1, "type": "con"},
        ante={"attributes": [{"name": a, "type": "subset", "minlen": 1, "maxlen": 1} for a in ATRIBUTY],
              "minlen": 1, "maxlen": 2, "type": "con"},
        succ={"attributes": [{"name": "tezky_nasledek", "type": "one", "value": "ano"}], "minlen": 1, "maxlen": 1, "type": "con"},
    )
    clm.print_summary()
    clm.print_rulelist()
