"""Krok 09: datový model (hvězdicové schéma) pro Power BI a data science.

Vstup:  data/interim/pcr_nehody_geo.parquet, pcr_vozidla_clean.parquet, pcr_nasledky_clean.parquet,
        pcr_chodci_clean.parquet (kroky 04-05), nehody_pocasi.parquet (07), nehody_uzemi.parquet,
        okresy_ciselnik.parquet (08), chmi_stations.parquet (06)
Výstup: data/processed/<tabulka>.parquet a <tabulka>.csv (UTF-8) pro tabulky
        fact_nehoda, fact_vozidlo, fact_osoba, dim_datum, dim_okres, dim_stanice
        docs/data_model.md (popis tabulek, klíčů a sloupců)

Tabulky:
- fact_nehoda (1 řádek = 1 nehoda, PK id_nehody): čas, FK okres_kod a datum, kategoriální atributy (kód i popisek),
  následky, škoda, počasí (hodnoty, id stanice a vzdálenost), souřadnice, agregace z vozidel a osob a cílové
  proměnné tezky_nasledek a nasledek_kategorie.
- fact_vozidlo (PK klic_vozidla, FK id_nehody), fact_osoba (PK id_osoby, FK id_nehody a klic_vozidla; řidiči,
  spolujezdci a chodci v jedné tabulce).
- dim_datum (rok 2025), dim_okres (77 okresů), dim_stanice (stanice ČHMÚ použité u nehod).
Počet nehod na 100 tisíc obyvatel se tady nepočítá (počítá se v Power BI).

Pravidla odvozených sloupců (zapsána i do docs/data_model.md):
- prázdný text z PČR se v modelu ukládá jako NA,
- vek (osoby): neplatné hodnoty XX, xx a záporné jsou NA,
- rok_vyroby z dvojčíslí p47: 00-25 = 2000-2025, 26-99 = 1926-1999; XX a prázdné = NA; vek_vozidla = 2025 - rok_vyroby,
- alkohol_vinik z p11: kódy 1, 3, 6, 7, 8, 9 = ano; 2 = ne; 4 = odmítl zkoušku; 0 (nezjišťováno) = nezjištěno,
- ucast_motocyklu: druh vozidla 2; ucast_cyklisty: 13 (jízdní kolo); ucast_nakladniho: 5, 6, 7;
  ucast_chodce: nehoda má záznam v tabulce chodců,
- nejmladsi_ridic_jezdec_vek: nejnižší platný věk osoby s rolí řidič/jezdec (p59a = 1; zahrnuje i cyklisty a děti),
- pocet_osob: všechny osoby ve fact_osoba u nehody (ve vozidlech i chodci), pocet_chodcu: jen chodci,
- nasledek_kategorie: nejhorší následek nehody podle usmrceno, tezce_zraneno, lehce_zraneno.

Spuštění z kořene repozitáře:  python src/09_build_model.py
"""
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from etl_checks import uloz_kontroly  # kontrolní čísla do data/interim/checks_09_build_model.json

INTERIM = Path("data/interim")
VYSTUP = Path("data/processed")
DOKUMENT = Path("docs/data_model.md")
ROK = 2025

# ---------------------------------------------------------------- pomocné funkce
def nacti(nazev: str):
    """Načte parquet z data/interim a vrátí (DataFrame, {sloupec: popis z metadat})."""
    cesta = INTERIM / f"{nazev}.parquet"
    popisy = {f.name: f.metadata[b"description"].decode() for f in pq.read_schema(cesta)
              if f.metadata and b"description" in f.metadata}
    return pd.read_parquet(cesta), popisy


def prazdne_na_na(df: pd.DataFrame) -> pd.DataFrame:
    """Prázdný text z PČR -> NA (v modelu nechceme rozlišovat '' a NA)."""
    for sloupec in df.columns:
        if pd.api.types.is_object_dtype(df[sloupec]) or pd.api.types.is_string_dtype(df[sloupec]):  # pandas 2 (object) i 3 (str)
            df[sloupec] = df[sloupec].replace("", pd.NA)
    return df


def typ_sloupce(s: pd.Series) -> str:
    """Stručný název typu pro docs/data_model.md (nezávislý na verzi pandas: object / str se oba vypíšou jako text)."""
    if pd.api.types.is_bool_dtype(s):
        return "bool"
    if pd.api.types.is_integer_dtype(s):
        return "int"
    if pd.api.types.is_float_dtype(s):
        return "float"
    if pd.api.types.is_datetime64_any_dtype(s):
        return "datetime"
    prvni = s.dropna().iloc[0] if s.notna().any() else None
    return "date" if isinstance(prvni, date) else "text"


def na_cislo(s: pd.Series) -> pd.Series:
    """Text na celé číslo; nečíselné hodnoty (XX, prázdné) -> NA."""
    return pd.to_numeric(s, errors="coerce").astype("Int64")


# ---------------------------------------------------------------- načtení
nehody, p_nehody = nacti("pcr_nehody_geo")
vozidla, p_vozidla = nacti("pcr_vozidla_clean")
nasledky, p_nasledky = nacti("pcr_nasledky_clean")
chodci, p_chodci = nacti("pcr_chodci_clean")
pocasi, p_pocasi = nacti("nehody_pocasi")
uzemi, p_uzemi = nacti("nehody_uzemi")
okresy, p_okresy = nacti("okresy_ciselnik")
stanice, p_stanice = nacti("chmi_stations")
for df in (nehody, vozidla, nasledky, chodci):
    prazdne_na_na(df)
vstup = {"nehody": len(nehody), "vozidla": len(vozidla), "nasledky": len(nasledky), "chodci": len(chodci)}

# ================================================================ fact_vozidlo
fact_vozidlo = vozidla.copy()
fact_vozidlo["klic_vozidla"] = fact_vozidlo["id_nehody"] + "-" + fact_vozidlo["id_vozidla"].str.zfill(2)
yy = na_cislo(fact_vozidlo["rok_vyroby_dvojcisli"])  # 'XX' a prázdné -> NA
fact_vozidlo["rok_vyroby"] = (2000 + yy).where(yy <= 25, 1900 + yy)
fact_vozidlo["vek_vozidla"] = ROK - fact_vozidlo["rok_vyroby"]
assert (fact_vozidlo["vek_vozidla"].dropna() >= 0).all(), "rok výroby v budoucnosti"
fact_vozidlo["id_vozidla"] = na_cislo(fact_vozidlo["id_vozidla"])
fact_vozidlo["skoda_vozidla_kc"] = fact_vozidlo["skoda_vozidla_kc"].round().astype("Int64")
poradi = ["klic_vozidla", "id_nehody", "id_vozidla"]
fact_vozidlo = fact_vozidlo[poradi + [c for c in fact_vozidlo.columns if c not in poradi]]

# ================================================================ fact_osoba
ROLE = {"1": "řidič", "2": "spolujezdec", "3": "spolujezdec", "4": "spolujezdec"}  # p59a
osoby_vozidla = nasledky.copy()
osoby_vozidla["klic_vozidla"] = osoby_vozidla["id_nehody"] + "-" + osoby_vozidla["id_vozidla"].str.zfill(2)
osoby_vozidla["role_osoby"] = osoby_vozidla["role_v_vozidle_kod"].map(ROLE).fillna("neuvedeno")
osoby_chodci = chodci.copy()
osoby_chodci["klic_vozidla"] = pd.NA
osoby_chodci["role_osoby"] = "chodec"
osoby = pd.concat([osoby_vozidla.drop(columns="id_vozidla"), osoby_chodci], ignore_index=True)
osoby["vek"] = na_cislo(osoby["vek"]).where(lambda s: s >= 0)  # neplatné (XX, -1, -7) -> NA
osoby.insert(0, "id_osoby", np.arange(1, len(osoby) + 1))      # umělý klíč, data nemají ID osoby
poradi = ["id_osoby", "id_nehody", "klic_vozidla", "role_osoby"]
fact_osoba = osoby[poradi + [c for c in osoby.columns if c not in poradi]]

# ================================================================ fact_nehoda
base = nehody.copy()
base["datum"] = pd.to_datetime(base["datum"], format="%d.%m.%Y").dt.date
assert base["datum"].map(lambda d: d.year == ROK).all()
for c in ("usmrceno", "tezce_zraneno", "lehce_zraneno", "pocet_vozidel"):
    base[c] = na_cislo(base[c])
# kód i název kraje a okresu z PČR přejmenujeme (okres_kod v modelu = okres RÚIAN, viz nehody_uzemi)
base = base.rename(columns={"kraj_kod": "kraj_pcr_kod", "kraj": "kraj_pcr", "okres_kod": "okres_pcr_kod",
                            "utvar_kod": "utvar_pcr_kod", "alkohol_vinik": "alkohol_vinik_detail"})
p_nehody.update({"kraj_pcr_kod": p_nehody["kraj_kod"], "kraj_pcr": p_nehody["kraj"],
                 "okres_pcr_kod": p_nehody["okres_kod"], "utvar_pcr_kod": p_nehody["utvar_kod"],
                 "alkohol_vinik_detail": p_nehody["alkohol_vinik"]})

# alkohol viníka: ano / ne / odmítl zkoušku / nezjištěno
ALKOHOL = {"1": "ano", "3": "ano", "6": "ano", "7": "ano", "8": "ano", "9": "ano", "2": "ne", "4": "odmítl zkoušku",
           "0": "nezjištěno"}
assert base["alkohol_vinik_kod"].isin(ALKOHOL).all(), "neznámý kód p11"
base["alkohol_vinik"] = base["alkohol_vinik_kod"].map(ALKOHOL)

# agregace z vozidel a osob
poctu = fact_vozidlo.groupby("id_nehody").size()
druh = fact_vozidlo["druh_vozidla_kod"]
agg = pd.DataFrame({
    "pocet_vozidel_tab": poctu,
    "ucast_motocyklu": (druh == "2").groupby(fact_vozidlo["id_nehody"]).any(),
    "ucast_cyklisty": (druh == "13").groupby(fact_vozidlo["id_nehody"]).any(),
    "ucast_nakladniho": druh.isin(["5", "6", "7"]).groupby(fact_vozidlo["id_nehody"]).any(),
    "max_vek_vozidla": fact_vozidlo.groupby("id_nehody")["vek_vozidla"].max(),
    "pocet_osob": fact_osoba.groupby("id_nehody").size(),
    "pocet_chodcu": fact_osoba[fact_osoba["role_osoby"] == "chodec"].groupby("id_nehody").size(),
    "nejmladsi_ridic_jezdec_vek": fact_osoba[fact_osoba["role_osoby"] == "řidič"].groupby("id_nehody")["vek"].min(),
})
agg.index.name = "id_nehody"
fact_nehoda = base.merge(agg, left_on="id_nehody", right_index=True, how="left", validate="one_to_one")
assert (fact_nehoda["pocet_vozidel"] == fact_nehoda["pocet_vozidel_tab"]).all(), "pocet_vozidel (p34) nesedí s tabulkou vozidel"
fact_nehoda = fact_nehoda.drop(columns="pocet_vozidel_tab")
fact_nehoda["pocet_osob"] = fact_nehoda["pocet_osob"].fillna(0).astype("Int64")
fact_nehoda["pocet_chodcu"] = fact_nehoda["pocet_chodcu"].fillna(0).astype("Int64")
for c in ("ucast_motocyklu", "ucast_cyklisty", "ucast_nakladniho"):
    fact_nehoda[c] = fact_nehoda[c].astype(bool)
fact_nehoda["ucast_chodce"] = fact_nehoda["pocet_chodcu"] > 0
fact_nehoda["max_vek_vozidla"] = fact_nehoda["max_vek_vozidla"].astype("Int64")
fact_nehoda["nejmladsi_ridic_jezdec_vek"] = fact_nehoda["nejmladsi_ridic_jezdec_vek"].astype("Int64")

# okres (RÚIAN) a počasí
fact_nehoda = fact_nehoda.merge(uzemi[["id_nehody", "okres_kod", "zpusob_prirazeni"]].rename(
    columns={"zpusob_prirazeni": "okres_zpusob_prirazeni"}), on="id_nehody", how="left", validate="one_to_one")
fact_nehoda = fact_nehoda.merge(pocasi, on="id_nehody", how="left", validate="one_to_one")
p_nehody.update(p_uzemi); p_nehody.update(p_pocasi)
p_nehody["okres_zpusob_prirazeni"] = p_uzemi["zpusob_prirazeni"]

# cílové proměnné
tezky = fact_nehoda["usmrceno"] + fact_nehoda["tezce_zraneno"] > 0
fact_nehoda["tezky_nasledek"] = tezky.astype(bool)
fact_nehoda["nasledek_kategorie"] = np.select(
    [fact_nehoda["usmrceno"] > 0, fact_nehoda["tezce_zraneno"] > 0, fact_nehoda["lehce_zraneno"] > 0],
    ["usmrcení", "těžké zranění", "lehké zranění"], default="jen hmotná škoda")

# pořadí sloupců: identifikace a čas, území, atributy nehody, následky, škoda, počasí, poloha, agregace, cíl
kod_sloupce = [c for c in fact_nehoda.columns if c.endswith("_kod")
               and c not in ("kraj_pcr_kod", "okres_pcr_kod", "utvar_pcr_kod", "okres_kod")]
kategorie = []
for c in kod_sloupce:
    # u alkoholu je popisek p11 v alkohol_vinik_detail; sloupec alkohol_vinik (ano/ne/odmítl zkoušku/nezjištěno) je mezi agregacemi
    kategorie += [c] + ([c[:-4] + "_detail"] if c == "alkohol_vinik_kod" else [c[:-4]])
kategorie = [c for c in kategorie if c in fact_nehoda.columns]
pocasi_sloupce = [c for c in pocasi.columns if c != "id_nehody"]
poradi = (["id_nehody", "datum", "hodina", "cas_kvalita", "okres_kod", "okres_zpusob_prirazeni",
           "kraj_pcr_kod", "kraj_pcr", "okres_pcr_kod", "utvar_pcr_kod"] + kategorie
          + ["cislo_komunikace", "usmrceno", "tezce_zraneno", "lehce_zraneno", "skoda_kc", "skoda_vozidla_kc",
             "skoda_mimo_vozidla_kc", "skoda_mimo_vozidla"] + pocasi_sloupce + ["lat", "lon", "gps_ok"]
          + ["pocet_vozidel", "pocet_osob", "pocet_chodcu", "ucast_motocyklu", "ucast_chodce", "ucast_cyklisty",
             "ucast_nakladniho", "max_vek_vozidla", "nejmladsi_ridic_jezdec_vek", "alkohol_vinik",
             "tezky_nasledek", "nasledek_kategorie"])
zbyva = sorted(set(fact_nehoda.columns) - set(poradi))
fact_nehoda = fact_nehoda[poradi]
print("sloupce z pcr_nehody_geo, které model nepřebírá:", zbyva)  # sjtsk_* (souřadnice jsou v lat, lon)

# ================================================================ dimenze
# dim_datum: každý den roku 2025
DNY = ["pondělí", "úterý", "středa", "čtvrtek", "pátek", "sobota", "neděle"]
MESICE = ["leden", "únor", "březen", "duben", "květen", "červen", "červenec", "srpen", "září", "říjen", "listopad", "prosinec"]
SVATKY = {  # dny pracovního klidu v ČR 2025 (zákon č. 245/2000 Sb.; Velikonoce 2025: neděle 20. 4.)
    date(ROK, 1, 1): "Nový rok, Den obnovy samostatného českého státu", date(ROK, 4, 18): "Velký pátek",
    date(ROK, 4, 21): "Velikonoční pondělí", date(ROK, 5, 1): "Svátek práce", date(ROK, 5, 8): "Den vítězství",
    date(ROK, 7, 5): "Den slovanských věrozvěstů Cyrila a Metoděje", date(ROK, 7, 6): "Den upálení mistra Jana Husa",
    date(ROK, 9, 28): "Den české státnosti", date(ROK, 10, 28): "Den vzniku samostatného československého státu",
    date(ROK, 11, 17): "Den boje za svobodu a demokracii", date(ROK, 12, 24): "Štědrý den",
    date(ROK, 12, 25): "1. svátek vánoční", date(ROK, 12, 26): "2. svátek vánoční",
}
assert len(SVATKY) == 13 and date(ROK, 4, 18).weekday() == 4 and date(ROK, 4, 21).weekday() == 0, "kontrola velikonočních svátků"
dny = pd.date_range(f"{ROK}-01-01", f"{ROK}-12-31", freq="D")
dim_datum = pd.DataFrame({"datum": dny.date})
dim_datum["den_v_tydnu_cislo"] = dny.day_of_week + 1
dim_datum["den_v_tydnu"] = [DNY[i] for i in dny.day_of_week]
dim_datum["vikend"] = dny.day_of_week >= 5
dim_datum["mesic"] = dny.month
dim_datum["mesic_nazev"] = [MESICE[m - 1] for m in dny.month]
dim_datum["rocni_obdobi"] = np.select([dny.month.isin([3, 4, 5]), dny.month.isin([6, 7, 8]), dny.month.isin([9, 10, 11])],
                                      ["jaro", "léto", "podzim"], default="zima")  # meteorologická
dim_datum["statni_svatek"] = dim_datum["datum"].isin(SVATKY)
dim_datum["nazev_svatku"] = dim_datum["datum"].map(SVATKY)

dim_okres = okresy.copy()

# dim_stanice: stanice, ze kterých pochází alespoň jedna hodnota počasí (a pro které prvky)
stanice_sloupce = [c for c in pocasi.columns if c.endswith("_stanice")]
pouzite = {}
for c in stanice_sloupce:
    for sid in fact_nehoda[c].dropna().unique():
        pouzite.setdefault(sid, []).append(c[:-len("_stanice")])
dim_stanice = stanice[stanice["station_id"].isin(pouzite)].copy()
dim_stanice["pouzita_pro"] = dim_stanice["station_id"].map(lambda s: ", ".join(pouzite[s]))
dim_stanice = dim_stanice.sort_values("station_id").reset_index(drop=True)

# ================================================================ popisy sloupců (metadata parquetu a docs/data_model.md)
p_vozidla.update({"klic_vozidla": "klíč vozidla: id_nehody-id_vozidla (id_vozidla na 2 místa); primární klíč",
                  "id_vozidla": p_vozidla["id_vozidla"],
                  "rok_vyroby": "rok výroby odvozený z dvojčíslí p47: 00-25 = 2000-2025, 26-99 = 1926-1999; XX a prázdné = NA",
                  "vek_vozidla": f"stáří vozidla v letech: {ROK} - rok_vyroby; NA, pokud rok výroby neznámý"})
sdilene = {  # sloupce, které mají v tabulkách vozidel a chodců jiný kód PČR
    "pohlavi_kod": "kód pohlaví osoby (PČR: p59c u osob ve vozidlech, p33c u chodců)", "pohlavi": "pohlaví osoby (popisek kódu)",
    "vek": "věk osoby (PČR: p59d / p33d); neplatné hodnoty (XX, záporné) = NA", "stat_kod": "kód státní příslušnosti osoby (PČR: p59e / p33e); číselník států není k dispozici",
    "prvni_pomoc_kod": "kód poskytnutí první pomoci (PČR: p59f / p33f)", "prvni_pomoc": "poskytnutí první pomoci (popisek kódu)",
    "nasledek_kod": "kód následku u osoby: 1 usmrcení, 2 těžké zranění, 3 lehké zranění, 4 bez zranění (PČR: p59g / p33g)",
    "nasledek": "následek u osoby (popisek kódu)"}
p_osoba = {**p_nasledky, **p_chodci, **sdilene,
           "id_osoby": "umělý primární klíč osoby (data PČR nemají ID osoby); stabilní jen při stejném pořadí řádků",
           "klic_vozidla": "klíč vozidla (id_nehody-id_vozidla), NA u chodců; cizí klíč do fact_vozidlo",
           "role_osoby": "role osoby: řidič (p59a = 1), spolujezdec (p59a = 2, 3, 4), chodec (tabulka chodců), neuvedeno (p59a prázdné)"}
p_nehody.update({
    "id_nehody": "identifikační číslo nehody; primární klíč", "datum": "datum nehody (PČR p2a); cizí klíč do dim_datum",
    "okres_kod": "kód okresu LAU 1 (CZ0xxx) z polygonu RÚIAN; cizí klíč do dim_okres",
    "alkohol_vinik": "alkohol u viníka: ano (p11 = 1, 3, 6-9), ne (2), odmítl zkoušku (4), nezjištěno (0 nezjišťováno)",
    "pocet_vozidel": "počet zúčastněných vozidel (PČR p34, shoduje se s počtem řádků ve fact_vozidlo)",
    "pocet_osob": "počet osob u nehody ve fact_osoba (osoby ve vozidlech i chodci)", "pocet_chodcu": "počet chodců u nehody",
    "ucast_motocyklu": "účast motocyklu (druh vozidla p44 = 2)", "ucast_chodce": "účast chodce (nehoda má záznam v tabulce chodců)",
    "ucast_cyklisty": "účast jízdního kola (druh vozidla p44 = 13)", "ucast_nakladniho": "účast nákladního vozidla (p44 = 5, 6, 7)",
    "max_vek_vozidla": f"nejvyšší stáří vozidla v nehodě v letech ({ROK} - rok výroby); NA, pokud žádné vozidlo nemá rok výroby",
    "nejmladsi_ridic_jezdec_vek": "nejnižší platný věk osoby s rolí řidič/jezdec (PČR p59a = 1, tj. řidič jakéhokoli vozidla včetně jízdního kola, motocyklu a povozu); zahrnuje cyklisty a děti, nejde tedy o věk držitele řidičského oprávnění; NA, pokud věk neznámý",
    "tezky_nasledek": "cílová proměnná: usmrceno + tezce_zraneno > 0",
    "nasledek_kategorie": "nejhorší následek nehody: usmrcení / těžké zranění / lehké zranění / jen hmotná škoda"})
p_datum = {"datum": "datum (primární klíč)", "den_v_tydnu_cislo": "den v týdnu, 1 = pondělí ... 7 = neděle", "den_v_tydnu": "název dne v týdnu",
           "vikend": "sobota nebo neděle", "mesic": "číslo měsíce", "mesic_nazev": "název měsíce",
           "rocni_obdobi": "meteorologické roční období: jaro (3-5), léto (6-8), podzim (9-11), zima (12-2)",
           "statni_svatek": "den pracovního klidu v ČR (13 svátků roku 2025 podle zákona č. 245/2000 Sb.)", "nazev_svatku": "název svátku"}
p_stanice.update({"pouzita_pro": "proměnné počasí ve fact_nehoda, pro které stanice slouží jako zdroj (např. teplota_prum, srazky_mm)"})

# ================================================================ kontroly
def kontrola_pk(df, sloupce, nazev):
    assert not df[sloupce].duplicated().any() and df[sloupce].notna().all().all(), f"PK {nazev} není unikátní"
    return f"{nazev}: PK {sloupce} unikátní"


def osirele(fk, pk, popis):
    n = int((~fk.dropna().isin(pk)).sum())
    assert n == 0, f"osiřelé FK {popis}: {n}"
    return f"{popis}: {n} osiřelých"


print("=== Kontroly ===")
print(kontrola_pk(fact_nehoda, ["id_nehody"], "fact_nehoda"), "|", kontrola_pk(fact_vozidlo, ["klic_vozidla"], "fact_vozidlo"),
      "|", kontrola_pk(fact_osoba, ["id_osoby"], "fact_osoba"))
print(kontrola_pk(dim_datum, ["datum"], "dim_datum"), "|", kontrola_pk(dim_okres, ["okres_kod"], "dim_okres"),
      "|", kontrola_pk(dim_stanice, ["station_id"], "dim_stanice"))
print(osirele(fact_nehoda["okres_kod"], dim_okres["okres_kod"], "fact_nehoda.okres_kod -> dim_okres"))
print(osirele(fact_nehoda["datum"], dim_datum["datum"], "fact_nehoda.datum -> dim_datum"))
for c in stanice_sloupce:
    print(osirele(fact_nehoda[c], dim_stanice["station_id"], f"fact_nehoda.{c} -> dim_stanice"))
print(osirele(fact_vozidlo["id_nehody"], fact_nehoda["id_nehody"], "fact_vozidlo.id_nehody -> fact_nehoda"))
print(osirele(fact_osoba["id_nehody"], fact_nehoda["id_nehody"], "fact_osoba.id_nehody -> fact_nehoda"))
print(osirele(fact_osoba["klic_vozidla"], fact_vozidlo["klic_vozidla"], "fact_osoba.klic_vozidla -> fact_vozidlo"))

soucty = {"řádků fact_nehoda": (len(fact_nehoda), 85_518), "Σ usmrceno": (int(fact_nehoda["usmrceno"].sum()), 421),
          "Σ těžce zraněno": (int(fact_nehoda["tezce_zraneno"].sum()), 1_647),
          "Σ skoda_kc": (int(fact_nehoda["skoda_kc"].sum()), 8_346_912_600),
          "osob ve vozidlech": (int((fact_osoba["role_osoby"] != "chodec").sum()), 147_686),
          "chodců": (int((fact_osoba["role_osoby"] == "chodec").sum()), 3_171),
          "řádků fact_osoba": (len(fact_osoba), 147_686 + 3_171), "řádků fact_vozidlo": (len(fact_vozidlo), 142_709)}
for popis, (skutecne, ocekavane) in soucty.items():
    print(f"{popis:20} {skutecne:>14,} (očekáváno {ocekavane:,}) {'OK' if skutecne == ocekavane else 'CHYBA'}")
    assert skutecne == ocekavane, f"{popis} nesedí"
print("\nvstupní řádky:", vstup)
print("tezky_nasledek:", fact_nehoda["tezky_nasledek"].value_counts().to_dict(),
      "| nasledek_kategorie:", fact_nehoda["nasledek_kategorie"].value_counts().to_dict())
print("alkohol_vinik:", fact_nehoda["alkohol_vinik"].value_counts().to_dict())
print("role_osoby:", fact_osoba["role_osoby"].value_counts().to_dict())
print("NA: max_vek_vozidla", int(fact_nehoda["max_vek_vozidla"].isna().sum()), "| nejmladsi_ridic_jezdec_vek",
      int(fact_nehoda["nejmladsi_ridic_jezdec_vek"].isna().sum()), "| vek osob", int(fact_osoba["vek"].isna().sum()),
      "| vek_vozidla", int(fact_vozidlo["vek_vozidla"].isna().sum()))

# ================================================================ uložení
VYSTUP.mkdir(parents=True, exist_ok=True)
tabulky = {"fact_nehoda": (fact_nehoda, "1 řádek = 1 nehoda", "id_nehody", p_nehody),
           "fact_vozidlo": (fact_vozidlo, "1 řádek = 1 vozidlo zúčastněné na nehodě", "klic_vozidla", p_vozidla),
           "fact_osoba": (fact_osoba, "1 řádek = 1 osoba (řidič, spolujezdec nebo chodec)", "id_osoby", p_osoba),
           "dim_datum": (dim_datum, "1 řádek = 1 den roku 2025", "datum", p_datum),
           "dim_okres": (dim_okres, "1 řádek = 1 okres (77, Praha jako jeden okres)", "okres_kod", p_okresy),
           "dim_stanice": (dim_stanice, "1 řádek = 1 stanice ČHMÚ použitá u nějaké nehody", "station_id", p_stanice)}
for nazev, (df, _, _, popisy) in tabulky.items():
    chybi = [c for c in df.columns if c not in popisy]
    assert not chybi, f"{nazev}: chybí popis sloupců {chybi}"
    t = pa.Table.from_pandas(df, preserve_index=False)
    pole = [f.with_metadata({"description": popisy[f.name]}) for f in t.schema]
    pq.write_table(t.cast(pa.schema(pole, metadata=t.schema.metadata)), VYSTUP / f"{nazev}.parquet")
    df.to_csv(VYSTUP / f"{nazev}.csv", index=False, encoding="utf-8")

# docs/data_model.md
FK = {"fact_nehoda": "okres_kod -> dim_okres.okres_kod; datum -> dim_datum.datum; <prvek>_stanice -> dim_stanice.station_id (7 sloupců)",
      "fact_vozidlo": "id_nehody -> fact_nehoda.id_nehody", "fact_osoba": "id_nehody -> fact_nehoda.id_nehody; klic_vozidla -> fact_vozidlo.klic_vozidla (NA u chodců)",
      "dim_datum": "–", "dim_okres": "–", "dim_stanice": "–"}
radky = ["# Datový model (hvězdicové schéma)", "",
         "Generuje `src/09_build_model.py` do `data/processed/` (parquet a CSV v UTF-8). Parquet má u sloupců v metadatech "
         "popis (`description`). Počet nehod na 100 tisíc obyvatel se počítá v Power BI z `dim_okres.obyvatele`.", "",
         "| Tabulka | Význam | Řádků | Sloupců | Primární klíč | Cizí klíče |", "|---|---|---|---|---|---|"]
for nazev, (df, vyznam, pk, _) in tabulky.items():
    radky.append(f"| `{nazev}` | {vyznam} | {len(df)} | {df.shape[1]} | `{pk}` | {FK[nazev]} |")
radky += ["", "Fakta `fact_osoba` obsahují osoby ve vozidlech (147 686) i chodce (3 171). `okres_kod` ve `fact_nehoda` je okres z RÚIAN "
          "(kód LAU 1); kódy z PČR jsou ve sloupcích `kraj_pcr_kod`, `okres_pcr_kod`, `utvar_pcr_kod`. V Power BI jsou "
          "sloupce `<prvek>_stanice` cizí klíče do `dim_stanice` (jen jeden vztah může být aktivní, ostatní se aktivují funkcí `USERELATIONSHIP`).", "",
          "## Pravidla odvozených sloupců", "",
          "- Prázdný text z PČR je v modelu uložen jako NA.",
          "- `vek` (osoby): neplatné hodnoty `XX`, `xx` a záporné jsou NA; věk 0 se ponechává.",
          "- `rok_vyroby` z dvojčíslí `p47`: 00–25 = 2000–2025, 26–99 = 1926–1999 (předpoklad nutný pro určení století); `XX` a prázdné = NA. `vek_vozidla` = 2025 − `rok_vyroby`.",
          "- `alkohol_vinik` z `p11`: kódy 1, 3, 6, 7, 8, 9 = ano; 2 = ne; 4 = odmítl zkoušku (131 nehod); 0 (nezjišťováno) = nezjištěno. Podrobná hladina je v `alkohol_vinik_detail`.",
          "- `ucast_motocyklu`: druh vozidla 2; `ucast_cyklisty`: 13 (jízdní kolo); `ucast_nakladniho`: 5, 6, 7; `ucast_chodce`: záznam v tabulce chodců.",
          "- `nejmladsi_ridic_jezdec_vek`: nejnižší platný věk osoby s rolí řidič/jezdec (`p59a` = 1). PČR označuje jako „řidiče“ osobu řídící jakékoli vozidlo, takže sloupec zahrnuje i cyklisty, motocyklisty a děti (543 osob mladších 15 let); nejde o věk držitele řidičského oprávnění. Pro motorová vozidla by bylo potřeba filtrovat podle druhu vozidla.",
          "- `pocet_osob`: všechny osoby ve `fact_osoba` u nehody (ve vozidlech i chodci); `pocet_chodcu`: jen chodci.",
          "- `role_osoby`: řidič (`p59a` = 1), spolujezdec (2, 3, 4), chodec, neuvedeno (`p59a` prázdné, 18 958 osob).",
          "- `id_osoby` je umělý klíč (osoby nemají v datech PČR ID); je stabilní jen při stejném pořadí vstupních řádků.",
          "- `nasledek_kategorie`: nejhorší následek podle `usmrceno`, `tezce_zraneno`, `lehce_zraneno`; `tezky_nasledek` = usmrceno + těžce zraněno > 0.",
          "- `dim_datum`: `statni_svatek` = 13 dnů pracovního klidu v roce 2025 (zákon č. 245/2000 Sb., ručně sestaveno); roční období meteorologická.", ""]
for nazev, (df, vyznam, pk, popisy) in tabulky.items():
    radky += [f"## `{nazev}`", "", f"{vyznam}. Řádků: {len(df)}.", "", "| Sloupec | Typ | Popis |", "|---|---|---|"]
    radky += [f"| `{c}` | {typ_sloupce(df[c])} | {popisy[c].replace('|', '/')} |" for c in df.columns]
    radky.append("")
DOKUMENT.write_text("\n".join(radky), encoding="utf-8")

print("\n=== Tabulky v data/processed/ ===")
for nazev, (df, _, _, _) in tabulky.items():
    print(f"{nazev:13} řádků {len(df):>7} | sloupců {df.shape[1]:>3}")
print(f"popis modelu: {DOKUMENT}")

FK_KONTROLY = [("fact_nehoda.okres_kod -> dim_okres", fact_nehoda["okres_kod"], dim_okres["okres_kod"]),
               ("fact_nehoda.datum -> dim_datum", fact_nehoda["datum"], dim_datum["datum"]),
               ("fact_vozidlo.id_nehody -> fact_nehoda", fact_vozidlo["id_nehody"], fact_nehoda["id_nehody"]),
               ("fact_osoba.id_nehody -> fact_nehoda", fact_osoba["id_nehody"], fact_nehoda["id_nehody"]),
               ("fact_osoba.klic_vozidla -> fact_vozidlo", fact_osoba["klic_vozidla"], fact_vozidlo["klic_vozidla"])]
FK_KONTROLY += [(f"fact_nehoda.{c} -> dim_stanice", fact_nehoda[c], dim_stanice["station_id"]) for c in stanice_sloupce]
uloz_kontroly("09_build_model", {
    "tabulky": {nazev: {"vystup": len(df), "sloupcu": df.shape[1], "pk": pk, "pk_unikatni": bool(not df[pk].duplicated().any())}
                for nazev, (df, _, pk, _) in tabulky.items()},
    "vstup": vstup,
    "osirele_fk": {popis: int((~fk.dropna().isin(pk)).sum()) for popis, fk, pk in FK_KONTROLY},
    "soucty": {popis: {"skutecne": skutecne, "ocekavane": ocekavane} for popis, (skutecne, ocekavane) in soucty.items()},
    "soucet_skoda_kc": int(fact_nehoda["skoda_kc"].sum()),
    "usmrceno": int(fact_nehoda["usmrceno"].sum()), "tezce_zraneno": int(fact_nehoda["tezce_zraneno"].sum()),
    "lehce_zraneno": int(fact_nehoda["lehce_zraneno"].sum()),
    "tezky_nasledek": fact_nehoda["tezky_nasledek"].value_counts().to_dict(),
    "nasledek_kategorie": fact_nehoda["nasledek_kategorie"].value_counts().to_dict(),
    "alkohol_vinik": fact_nehoda["alkohol_vinik"].value_counts().to_dict(),
    "role_osoby": fact_osoba["role_osoby"].value_counts().to_dict(),
    "na": {"max_vek_vozidla": int(fact_nehoda["max_vek_vozidla"].isna().sum()),
           "nejmladsi_ridic_jezdec_vek": int(fact_nehoda["nejmladsi_ridic_jezdec_vek"].isna().sum()),
           "vek_osob": int(fact_osoba["vek"].isna().sum()), "vek_vozidla": int(fact_vozidlo["vek_vozidla"].isna().sum())},
})
