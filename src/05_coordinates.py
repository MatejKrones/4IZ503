"""Krok 05: převod souřadnic nehod ze S-JTSK (EPSG:5514) do WGS84.

Vstup:  data/interim/pcr_nehody_clean.parquet   (výstup kroku 04_clean_pcr.py)
        data/interim/pcr_gps_clean.parquet      (sloupce p1, d, e; výstup kroku 04)
        data/raw/pcr/Položky_formuláře_WEB_aktualizace.xlsx  (jen popisky kódů p36 pro kontrolní výpis)
Výstup: data/interim/pcr_nehody_geo.parquet     (nehody + souřadnice)

Co skript dělá:
- ověří pořadí os: v EPSG:5514 jsou souřadnice (východ x ≈ -430 až -905 tis., sever y ≈ -935 až -1230 tis.)
  a pyproj pro EPSG:5514 očekává pořadí (východ, sever). Z rozsahů v datech plyne, že sloupec e
  je východ (x) a sloupec d je sever (y); číselník je označuje opačně (d = "X", e = "Y"),
  což odpovídá katastrálnímu pojmenování S-JTSK. Skript pořadí zkontroluje počtem bodů v ČR,
- převede souřadnice do WGS84 (sloupce lat, lon),
- bod se nulovou souřadnicí nebo mimo hrubý obdélník ČR dostane gps_ok = False (řádek se NEzahazuje,
  lat a lon jsou u něj NA),
- vypíše 5 náhodných nehod (kraj p4a, druh komunikace p36) k ruční kontrole v mapě.

Spuštění z kořene repozitáře:  python src/05_coordinates.py
"""
import re
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from pyproj import CRS, Transformer

INTERIM = Path("data/interim")
CISELNIK = Path("data/raw/pcr/Položky_formuláře_WEB_aktualizace.xlsx")

# Hrubý obdélník ČR ve WGS84 (zaokrouhleno ven; zahrnuje i malé okraje sousedních států,
# přesnou hranici nepoužíváme, protože nemáme polygon státu)
LAT_MIN, LAT_MAX = 48.5, 51.1
LON_MIN, LON_MAX = 12.0, 18.9
NAHODNY_SEED = 42  # pevné semínko, ať je výběr 5 nehod pokaždé stejný


def v_cr(lat: pd.Series, lon: pd.Series) -> pd.Series:
    """True, pokud bod leží v hrubém obdélníku ČR."""
    return lat.between(LAT_MIN, LAT_MAX) & lon.between(LON_MIN, LON_MAX)


def nacti_hodnoty(cesta: Path, polozka: str) -> dict:
    """Vrátí {kód: popisek} pro jednu položku číselníku (např. p36)."""
    df = pd.read_excel(cesta, header=None, dtype=str).fillna("").apply(lambda s: s.str.strip())
    hodnoty, aktivni = {}, False
    for _, r in df.iloc[1:].iterrows():
        if r[0] != "" or re.fullmatch(r"p\d+[a-z]?", r[1]):
            aktivni = r[1] == polozka
        elif aktivni and r[1] != "":
            hodnoty[r[1]] = (r[2] + (f" ({r[3]})" if r[3] else "")).strip()
    return hodnoty


# ---------------------------------------------------------------- načtení
nehody = pd.read_parquet(INTERIM / "pcr_nehody_clean.parquet")
gps = pd.read_parquet(INTERIM / "pcr_gps_clean.parquet")
popisy_vstup = {f.name: f.metadata[b"description"].decode()
                for f in pq.read_schema(INTERIM / "pcr_nehody_clean.parquet")}
n_vstup = len(nehody)

d = pd.to_numeric(gps["d"])
e = pd.to_numeric(gps["e"])
nula = (d == 0) | (e == 0)

# ---------------------------------------------------------------- osy
print("=== Rozsahy souřadnic (bez nul) ===")
print(f"d: min {d[~nula].min()}, max {d[~nula].max()}, medián {d[~nula].median():.0f}")
print(f"e: min {e[~nula].min()}, max {e[~nula].max()}, medián {e[~nula].median():.0f}")
krovak = CRS.from_epsg(5514)
print("osy EPSG:5514:", [(a.abbrev, a.direction) for a in krovak.axis_info])

# always_xy=True: vstup je (x = východ, y = sever), výstup (lon, lat)
prevod = Transformer.from_crs(krovak, CRS.from_epsg(4326), always_xy=True)
pouzitelne = ~nula
lon_a, lat_a = prevod.transform(e[pouzitelne].to_numpy(), d[pouzitelne].to_numpy())  # e = východ, d = sever
lon_b, lat_b = prevod.transform(d[pouzitelne].to_numpy(), e[pouzitelne].to_numpy())  # opačně (kontrola)
vcr_a = v_cr(pd.Series(lat_a), pd.Series(lon_a)).sum()
vcr_b = v_cr(pd.Series(lat_b), pd.Series(lon_b)).sum()
print(f"\nBodů v obdélníku ČR při pořadí (východ=e, sever=d): {vcr_a} z {pouzitelne.sum()}")
print(f"Bodů v obdélníku ČR při opačném pořadí (východ=d, sever=e): {vcr_b} z {pouzitelne.sum()}")
assert vcr_a > 0.99 * pouzitelne.sum() and vcr_b < 0.01 * pouzitelne.sum(), "pořadí os není jednoznačné"

# ---------------------------------------------------------------- převod
gps = gps.assign(
    sjtsk_vychod_m=e.astype("Int64"),   # EPSG:5514, osa x (východ)
    sjtsk_sever_m=d.astype("Int64"),    # EPSG:5514, osa y (sever)
    lon=float("nan"), lat=float("nan"),  # nejdřív prázdné (NaN), vyplní se u nenulových bodů
)
gps.loc[pouzitelne, "lon"] = lon_a
gps.loc[pouzitelne, "lat"] = lat_a
gps["gps_ok"] = (~nula) & v_cr(gps["lat"], gps["lon"])
gps.loc[~gps["gps_ok"], ["lat", "lon"]] = float("nan")  # špatné body nezahazujeme, jen bez lat/lon

geo = nehody.merge(gps[["p1", "sjtsk_vychod_m", "sjtsk_sever_m", "lat", "lon", "gps_ok"]],
                   on="p1", how="left", validate="one_to_one")

# ---------------------------------------------------------------- uložení (s popisy sloupců)
NOVE_POPISY = {
    "sjtsk_vychod_m": "souřadnice S-JTSK (EPSG:5514), osa východ (x) v metrech, ze sloupce e; "
                      "číselník ji označuje jako 'souřadnice Y'",
    "sjtsk_sever_m": "souřadnice S-JTSK (EPSG:5514), osa sever (y) v metrech, ze sloupce d; "
                     "číselník ji označuje jako 'souřadnice X'",
    "lat": "zeměpisná šířka WGS84 (stupně); NA = gps_ok False",
    "lon": "zeměpisná délka WGS84 (stupně); NA = gps_ok False",
    "gps_ok": "True = souřadnice nenulové a v hrubém obdélníku ČR (lat 48,5-51,1; lon 12,0-18,9)",
}
tabulka = pa.Table.from_pandas(geo, preserve_index=False)
pole = [f.with_metadata({"description": NOVE_POPISY.get(f.name) or popisy_vstup[f.name]})
        for f in tabulka.schema]
pq.write_table(tabulka.cast(pa.schema(pole, metadata=tabulka.schema.metadata)),
               INTERIM / "pcr_nehody_geo.parquet")

# ---------------------------------------------------------------- kontrolní počty
print("\n=== Kontrolní počty ===")
print(f"nehody: {n_vstup} řádků na vstupu -> {len(geo)} na výstupu | sloupců {geo.shape[1]}")
print(f"duplicitní p1: {geo['p1'].duplicated().sum()} | nehody bez řádku v gps: "
      f"{len(set(nehody['p1']) - set(gps['p1']))} | gps bez nehody: {len(set(gps['p1']) - set(nehody['p1']))}")
print(f"gps_ok True: {int(geo['gps_ok'].sum())} | False: {int((~geo['gps_ok']).sum())} "
      f"(z toho s nulovou souřadnicí: {int(nula.sum())}, mimo obdélník ČR: "
      f"{int((~nula & ~gps['gps_ok']).sum())})")
ok = geo[geo["gps_ok"]]
print(f"lat {ok['lat'].min():.4f} až {ok['lat'].max():.4f} | lon {ok['lon'].min():.4f} až {ok['lon'].max():.4f}")
if (~geo["gps_ok"]).any():
    print("nehody s gps_ok False (p1, d, e):")
    print(geo.loc[~geo["gps_ok"], ["p1", "sjtsk_sever_m", "sjtsk_vychod_m"]].head(10).to_string(index=False))

# ---------------------------------------------------------------- 5 náhodných nehod k ověření v mapě
p36 = nacti_hodnoty(CISELNIK, "p36")
vzorek = ok.sample(5, random_state=NAHODNY_SEED)
print(f"\n=== 5 náhodných nehod k ověření v mapě (seed {NAHODNY_SEED}) ===")
print("Kraj je kód p4a; číselník krajů není v XLSX, tak se vypisuje jen kód.")
for _, r in vzorek.iterrows():
    druh = p36.get(str(int(r["p36"])), "?") if r["p36"].isdigit() else r["p36"]
    cislo = r["p37"] if r["p37"] else "-"
    print(f"p1 {r['p1']} | {r['p2a']} | lat, lon: {r['lat']:.6f}, {r['lon']:.6f} | kraj p4a: {r['p4a']} "
          f"| komunikace p36: {r['p36']} ({druh}), číslo p37: {cislo}")
