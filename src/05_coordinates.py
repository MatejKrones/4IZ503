"""Krok 05: převod souřadnic nehod ze S-JTSK (EPSG:5514) do WGS84.

Vstup:  data/interim/pcr_nehody_clean.parquet   (výstup kroku 04_clean_pcr.py)
        data/interim/pcr_gps_clean.parquet      (sloupce id_nehody, d, e; výstup kroku 04)
Výstup: data/interim/pcr_nehody_geo.parquet     (nehody + souřadnice)
        data/interim/column_map.csv             (doplní řádky tabulky nehody_geo)
        docs/data_dictionary.md                 (přepíše sekci "Mapování názvů sloupců")

Co skript dělá:
- ověří pořadí os: v EPSG:5514 jsou souřadnice (východ x ≈ -430 až -905 tis., sever y ≈ -935 až -1230 tis.)
  a pyproj pro EPSG:5514 očekává pořadí (východ, sever). Z rozsahů v datech plyne, že sloupec e
  je východ (x) a sloupec d je sever (y); číselník je označuje opačně (d = "X", e = "Y"),
  což odpovídá katastrálnímu pojmenování S-JTSK. Skript pořadí zkontroluje počtem bodů v ČR,
- převede souřadnice do WGS84 (sloupce lat, lon),
- bod se nulovou souřadnicí nebo mimo hrubý obdélník ČR dostane gps_ok = False (řádek se NEzahazuje,
  lat a lon jsou u něj NA),
- vypíše 5 náhodných nehod (kraj, druh komunikace) k ruční kontrole v mapě.

Spuštění z kořene repozitáře:  python src/05_coordinates.py
"""
import re
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from pyproj import CRS, Transformer

from etl_checks import uloz_kontroly  # kontrolní čísla kroku do data/interim/checks_05_coordinates.json

INTERIM = Path("data/interim")
MAPA_CSV = INTERIM / "column_map.csv"
DOKUMENTACE = Path("docs/data_dictionary.md")

# Hrubý obdélník ČR ve WGS84 (zaokrouhleno ven; zahrnuje i malé okraje sousedních států,
# přesnou hranici nepoužíváme, protože nemáme polygon státu)
LAT_MIN, LAT_MAX = 48.5, 51.1
LON_MIN, LON_MAX = 12.0, 18.9
NAHODNY_SEED = 42  # pevné semínko, ať je výběr 5 nehod pokaždé stejný

# Nové sloupce: název -> (kód PČR, popis)
NOVE_SLOUPCE = {
    "sjtsk_vychod_m": ("e", "souřadnice S-JTSK (EPSG:5514), osa východ (x) v metrech; "
                            "číselník ji označuje jako 'souřadnice Y'"),
    "sjtsk_sever_m": ("d", "souřadnice S-JTSK (EPSG:5514), osa sever (y) v metrech; "
                           "číselník ji označuje jako 'souřadnice X'"),
    "lat": ("d, e", "zeměpisná šířka WGS84 (stupně); NA = gps_ok False"),
    "lon": ("d, e", "zeměpisná délka WGS84 (stupně); NA = gps_ok False"),
    "gps_ok": ("d, e", "True = souřadnice nenulové a v hrubém obdélníku ČR (lat 48,5-51,1; lon 12,0-18,9)"),
}


def v_cr(lat: pd.Series, lon: pd.Series) -> pd.Series:
    """True, pokud bod leží v hrubém obdélníku ČR."""
    return lat.between(LAT_MIN, LAT_MAX) & lon.between(LON_MIN, LON_MAX)


def zapis_sekci_mapovani(csv: Path, dokument: Path) -> None:
    """Přepíše v dokumentaci sekci 'Mapování názvů sloupců' podle column_map.csv (stejná jako v kroku 04)."""
    mapa = pd.read_csv(csv, dtype=str, keep_default_na=False)
    text = ["## Mapování názvů sloupců", "",
            "Vygenerováno skripty `src/04_clean_pcr.py` a `src/05_coordinates.py` ze souboru "
            "`data/interim/column_map.csv`. Názvy sloupců ve výstupech jsou čitelné (snake_case); kód PČR "
            "zůstává jen v sloupcích `<název>_kod` a v metadatech parquetu (`pcr_column`, `description`). "
            "Typy sloupců se zatím nemění (z PČR je všechno text).", ""]
    for tabulka, cast in mapa.groupby("tabulka", sort=False):
        text += [f"### Tabulka `{tabulka}`", "", "| Nový název | Kód PČR | Role | Popis |", "|---|---|---|---|"]
        for r in cast.itertuples():
            text.append(f"| `{r.novy_nazev}` | `{r.kod_pcr}` | {r.role} | {r.popis.replace('|', '/')} |")
        text.append("")
    puvodni = dokument.read_text(encoding="utf-8")
    puvodni = re.sub(r"\n## Mapování názvů sloupců.*?(?=\n## |\Z)", "", puvodni, flags=re.S).rstrip()
    dokument.write_text(puvodni + "\n\n" + "\n".join(text), encoding="utf-8")


# ---------------------------------------------------------------- načtení
nehody = pd.read_parquet(INTERIM / "pcr_nehody_clean.parquet")
gps = pd.read_parquet(INTERIM / "pcr_gps_clean.parquet")
# metadata sloupců z kroku 04 (description + pcr_column) přenášíme beze změny
meta_vstup = {f.name: dict(f.metadata) for f in pq.read_schema(INTERIM / "pcr_nehody_clean.parquet")}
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

geo = nehody.merge(gps[["id_nehody", *NOVE_SLOUPCE]], on="id_nehody", how="left", validate="one_to_one")

# ---------------------------------------------------------------- uložení (s metadaty sloupců)
tabulka = pa.Table.from_pandas(geo, preserve_index=False)
pole = []
for f in tabulka.schema:
    if f.name in NOVE_SLOUPCE:
        kod, popis = NOVE_SLOUPCE[f.name]
        pole.append(f.with_metadata({"description": f"{popis} (PČR: {kod})", "pcr_column": kod}))
    else:
        pole.append(f.with_metadata(meta_vstup[f.name]))
pq.write_table(tabulka.cast(pa.schema(pole, metadata=tabulka.schema.metadata)),
               INTERIM / "pcr_nehody_geo.parquet")

# mapování názvů: řádky tabulky nehody_geo (nové sloupce; ostatní jsou stejné jako v tabulce nehody)
mapa = pd.read_csv(MAPA_CSV, dtype=str, keep_default_na=False)
mapa = mapa[mapa["tabulka"] != "nehody_geo"]
nove = pd.DataFrame([("nehody_geo", n, kod, "odvozeno" if n.startswith(("lat", "lon", "gps")) else "hodnota", popis)
                     for n, (kod, popis) in NOVE_SLOUPCE.items()], columns=mapa.columns)
nove["popis"] = nove["popis"] + " (nové sloupce nad rámec tabulky nehody; ostatní sloupce viz tabulka nehody)"
pd.concat([mapa, nove]).to_csv(MAPA_CSV, index=False, encoding="utf-8")
zapis_sekci_mapovani(MAPA_CSV, DOKUMENTACE)

# ---------------------------------------------------------------- kontrolní počty
print("\n=== Kontrolní počty ===")
print(f"nehody: {n_vstup} řádků na vstupu -> {len(geo)} na výstupu | sloupců {geo.shape[1]}")
print(f"duplicitní id_nehody: {geo['id_nehody'].duplicated().sum()} | nehody bez řádku v gps: "
      f"{len(set(nehody['id_nehody']) - set(gps['id_nehody']))} | gps bez nehody: "
      f"{len(set(gps['id_nehody']) - set(nehody['id_nehody']))}")
print(f"gps_ok True: {int(geo['gps_ok'].sum())} | False: {int((~geo['gps_ok']).sum())} "
      f"(z toho s nulovou souřadnicí: {int(nula.sum())}, mimo obdélník ČR: "
      f"{int((~nula & ~gps['gps_ok']).sum())})")
ok = geo[geo["gps_ok"]]
print(f"lat {ok['lat'].min():.4f} až {ok['lat'].max():.4f} | lon {ok['lon'].min():.4f} až {ok['lon'].max():.4f}")
if (~geo["gps_ok"]).any():
    print("nehody s gps_ok False (id_nehody, d, e):")
    print(geo.loc[~geo["gps_ok"], ["id_nehody", "sjtsk_sever_m", "sjtsk_vychod_m"]].head(10).to_string(index=False))

# ---------------------------------------------------------------- 5 náhodných nehod k ověření v mapě
vzorek = ok.sample(5, random_state=NAHODNY_SEED)
print(f"\n=== 5 náhodných nehod k ověření v mapě (seed {NAHODNY_SEED}) ===")
print("Kraj podle kódu PČR je domněnka (číselník krajů PČR chybí), viz dokumentace.")
for _, r in vzorek.iterrows():
    cislo = r["cislo_komunikace"] if r["cislo_komunikace"] else "-"
    print(f"{r['id_nehody']} | {r['datum']} | lat, lon: {r['lat']:.6f}, {r['lon']:.6f} | kraj: {r['kraj']} "
          f"({r['kraj_kod']}) | komunikace: {r['druh_komunikace']}, číslo {cislo}")

uloz_kontroly("05_coordinates", {
    "tabulky": {"nehody": {"vstup": n_vstup, "vystup": len(geo), "sloupcu": geo.shape[1]},
                "gps": {"vstup": len(gps), "vystup": len(gps)}},
    "duplicitni_id_nehody": int(geo["id_nehody"].duplicated().sum()),
    "gps_ok": int(geo["gps_ok"].sum()), "gps_ne": int((~geo["gps_ok"]).sum()),
    "nulova_souradnice": int(nula.sum()), "mimo_obdelnik_cr": int((~nula & ~gps["gps_ok"]).sum()),
    "osy": {"v_cr_vychod_e_sever_d": int(vcr_a), "v_cr_opacne_poradi": int(vcr_b), "bodu_celkem": int(pouzitelne.sum())},
    "rozsah_lat": [float(ok["lat"].min()), float(ok["lat"].max())],
    "rozsah_lon": [float(ok["lon"].min()), float(ok["lon"].max())],
})