"""Krok 08: přiřazení nehod k okresu (RÚIAN polygony) a připojení počtu obyvatel okresu (ČSÚ).

Vstup:  data/raw/geo/okresy/OKRESY_P.*              (RÚIAN, EPSG:5514; kopie vrstvy z archivu 1.zip, je v gitu)
        data/raw/csu/1300722501.xlsx                (počet obyvatel okresů k 1. 1. 2025)
        data/raw/csu/1300722503.xlsx                (počet obyvatel obcí; jen pro křížovou kontrolu)
        data/interim/pcr_nehody_geo.parquet         (nehody se souřadnicemi, krok 05)
Výstup: data/interim/nehody_uzemi.parquet   (id_nehody, okres_kod, okres, kraj, obyvatele_okres, zpusob_prirazeni)
        data/interim/map_okres_pcr.csv      (ověření: dvojice kraj_kod + okres_kod z PČR -> okres z polygonu)
        data/interim/okresy_ciselnik.parquet (77 okresů: okres_kod, okres, kraj_kod, kraj, obyvatele; pro datový model)

Co skript dělá:
1. Najde vrstvu okresů (77 polygonů, Praha jako jeden okres) a vypíše sloupce a kódy. Jako okres_kod se
   používá LAU1_KOD ("CZ0xxx"), stejný kód používá ČSÚ.
2. Nehody s gps_ok přiřadí k okresu prostorově (sjoin, within, EPSG:5514). Body, které nepadnou do žádného
   polygonu, přiřadí k nejbližšímu okresu do MAX_VZDALENOST_M (sjoin_nearest), ostatní zůstanou NA.
3. Pro každou dvojici (kraj_kod, okres_kod) z PČR zjistí nejčastější okres z polygonu a podíl nehod, které
   do něj padly (map_okres_pcr.csv). Nehodám bez GPS přiřadí okres podle této tabulky (zpusob_prirazeni
   = tabulka_pcr). Dvojice s podílem pod PODIL_MIN vypíše zvlášť.
4. Z ČSÚ načte počet obyvatel okresů (víceřádková hlavička), připojí ho přes kód okresu a ověří 77/77 shod.
   ČSÚ nemá okres Praha pod kódem CZ0100, ale jen jako kraj CZ010, proto je v převodu jediná výjimka;
   součty se křížově ověří proti souboru s obcemi. Názvy krajů se berou z ČSÚ podle NUTS3_KOD okresu
   (vrstva krajů VUSC_P z velkého archivu RÚIAN proto není potřeba).
5. Počty nehod podle kraje (kód p4a) se porovnají s oficiálními počty PČR za rok 2025 (OFICIALNI_KRAJE).

Spuštění z kořene repozitáře:  python src/08_join_territory.py
"""
import re
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from etl_checks import uloz_kontroly  # kontrolní čísla do data/interim/checks_08_join_territory.json

INTERIM = Path("data/interim")
OKRESY_SHP = Path("data/raw/geo/okresy/OKRESY_P.shp")
CSU_OKRESY = Path("data/raw/csu/1300722501.xlsx")
CSU_OBCE = Path("data/raw/csu/1300722503.xlsx")
MAX_VZDALENOST_M = 500   # body za hranicí okresu do této vzdálenosti se přiřadí k nejbližšímu okresu
PODIL_MIN = 0.95         # dvojice (kraj_kod, okres_kod) s nižším podílem se vypíšou zvlášť
POCET_OKRESU = 77        # 76 okresů + Praha jako jeden okres
PRAHA_LAU1 = "CZ0100"    # okres Praha v RÚIAN; ČSÚ ho uvádí jen jako kraj CZ010
PRAHA_CSU = "CZ010"
# Oficiální počty nehod podle krajů za rok 2025 (PČR, informace o nehodovosti, prosinec 2025; převzato ze zadání autora).
# Klíč = název kraje použitý v kroku 04 (p4a_popis, "Hl. m. Praha" se při porovnání sjednotí s "Hlavní město Praha").
OFICIALNI_KRAJE = {
    "Hlavní město Praha": 11014, "Středočeský kraj": 13857, "Jihočeský kraj": 4778, "Plzeňský kraj": 4791,
    "Ústecký kraj": 8559, "Královéhradecký kraj": 4422, "Jihomoravský kraj": 5567, "Moravskoslezský kraj": 9203,
    "Olomoucký kraj": 5524, "Zlínský kraj": 3461, "Kraj Vysočina": 3607, "Pardubický kraj": 3734,
    "Liberecký kraj": 4636, "Karlovarský kraj": 2365,
}


def nacti_csu_okresy(cesta: Path) -> pd.DataFrame:
    """Víceřádková hlavička: řádky 0-5 jsou nadpisy a popisky sloupců, data začínají řádkem s kódem CZ0 (Česko).
    Sloupce: 0 = kód území, 1 = název, 2 = počet obyvatel celkem."""
    raw = pd.read_excel(cesta, header=None, dtype=str)
    assert "Počet obyvatel" in " ".join(raw.iloc[2].dropna()), "hlavička ČSÚ je jiná, než se čekalo"
    start = raw.index[raw[0] == "CZ0"][0]
    data = raw.iloc[start:, :3].dropna(subset=[0, 2])
    data.columns = ["kod_csu", "nazev_csu", "obyvatele"]
    data["obyvatele"] = pd.to_numeric(data["obyvatele"])
    return data.reset_index(drop=True)


# ---------------------------------------------------------------- 1) vrstva okresů
assert OKRESY_SHP.exists(), f"{OKRESY_SHP} nenalezen (viz README)"
okresy = gpd.read_file(OKRESY_SHP)
csu = nacti_csu_okresy(CSU_OKRESY)
print(f"=== Vrstva okresů: {OKRESY_SHP} ===")
print(f"sloupce: {list(okresy.columns)} | polygonů: {len(okresy)} | CRS: {okresy.crs.to_string()}")
print("KOD = kód okresu v RÚIAN (4 číslice, Praha 9999), LAU1_KOD = kód LAU 1 'CZ0xxx' (používá ČSÚ), "
      "VUSC_KOD = kód kraje v RÚIAN, NUTS3_KOD = kód kraje NUTS 3")
print("příklad:", okresy.drop(columns="geometry").head(3).to_dict("records"))
assert len(okresy) == POCET_OKRESU, "počet okresů není 77"
assert okresy.crs.to_epsg() == 5514, "vrstva není v EPSG:5514"
assert okresy["LAU1_KOD"].is_unique and okresy["KOD"].is_unique
assert (okresy["LAU1_KOD"] == PRAHA_LAU1).sum() == 1, "Praha není jeden okres"
# kraje: název podle kódu NUTS 3 z ČSÚ (řádky kódu CZ0xx / CZ0xxx s 5 znaky: 14 krajů)
kraje_csu = csu[csu["kod_csu"].str.fullmatch(r"CZ0[0-9A-Z]{2}")].set_index("kod_csu")["nazev_csu"]
kraje_csu = kraje_csu[kraje_csu.index.isin(okresy["NUTS3_KOD"])]
assert len(kraje_csu) == 14 and okresy["NUTS3_KOD"].isin(kraje_csu.index).all(), "kraje podle NUTS3 se nepodařilo spárovat"
okresy["kraj"] = okresy["NUTS3_KOD"].map(kraje_csu)
print(f"77 okresů, 14 krajů (název z ČSÚ podle NUTS3_KOD); Praha: {okresy.loc[okresy['LAU1_KOD'] == PRAHA_LAU1, 'NAZEV'].iat[0]}")
okres_nazev = okresy.set_index("LAU1_KOD")["NAZEV"]
okres_kraj = okresy.set_index("LAU1_KOD")["kraj"]

# ---------------------------------------------------------------- 2) prostorové přiřazení
nehody = pd.read_parquet(INTERIM / "pcr_nehody_geo.parquet",
                         columns=["id_nehody", "kraj_kod", "kraj", "okres_kod", "gps_ok", "sjtsk_vychod_m", "sjtsk_sever_m"])
n = len(nehody)
assert nehody["id_nehody"].is_unique
s_gps = nehody[nehody["gps_ok"]]
body = gpd.GeoDataFrame(s_gps[["id_nehody"]].reset_index(drop=True),
                        geometry=gpd.points_from_xy(s_gps["sjtsk_vychod_m"].astype(float),
                                                    s_gps["sjtsk_sever_m"].astype(float)), crs="EPSG:5514")
okresy_geo = okresy[["LAU1_KOD", "geometry"]]
j = gpd.sjoin(body, okresy_geo, how="left", predicate="within")
assert j["id_nehody"].is_unique, "bod leží ve dvou okresech"
prirazeno = j.set_index("id_nehody")["LAU1_KOD"].to_frame("okres_kod")
prirazeno["zpusob_prirazeni"] = "polygon"
bez_polygonu = j[j["LAU1_KOD"].isna()][["id_nehody", "geometry"]]
if len(bez_polygonu):
    nej = gpd.sjoin_nearest(bez_polygonu, okresy_geo, how="left", max_distance=MAX_VZDALENOST_M,
                            distance_col="vzdalenost_m")
    nej = nej[~nej["id_nehody"].duplicated()]  # při shodě vzdáleností vezmeme první
    nalezeno = nej[nej["LAU1_KOD"].notna()].set_index("id_nehody")
    prirazeno.loc[nalezeno.index, "okres_kod"] = nalezeno["LAU1_KOD"]
    prirazeno.loc[nalezeno.index, "zpusob_prirazeni"] = "polygon_nejblizsi"
    print(f"\nbody mimo polygon: {len(bez_polygonu)} | do {MAX_VZDALENOST_M} m přiřazeno: {len(nalezeno)}")
prirazeno.loc[prirazeno["okres_kod"].isna(), "zpusob_prirazeni"] = pd.NA
print(f"nehody s gps_ok: {len(body)} | polygon: {int((prirazeno['zpusob_prirazeni'] == 'polygon').sum())} | "
      f"polygon_nejblizsi: {int((prirazeno['zpusob_prirazeni'] == 'polygon_nejblizsi').sum())} | "
      f"bez okresu: {int(prirazeno['okres_kod'].isna().sum())}")

# ---------------------------------------------------------------- 3) ověření a tabulka PČR -> okres
vse = nehody[["id_nehody", "kraj_kod", "kraj", "okres_kod"]].rename(columns={"okres_kod": "okres_kod_pcr", "kraj": "kraj_pcr"})
vse = vse.merge(prirazeno["okres_kod"].rename("okres_polygon"), left_on="id_nehody", right_index=True, how="left")
dvojice = ["kraj_kod", "okres_kod_pcr"]
c = (vse.dropna(subset=["okres_polygon"]).groupby(dvojice + ["okres_polygon"]).size().rename("n").reset_index()
     .sort_values(dvojice + ["n"], ascending=[True, True, False]))
c["n_dvojice"] = c.groupby(dvojice)["n"].transform("sum")
c["poradi"] = c.groupby(dvojice).cumcount()
prvni = c[c["poradi"] == 0].drop(columns="poradi")
druhy = c[c["poradi"] == 1].set_index(dvojice)[["okres_polygon", "n", "n_dvojice"]]
mapa = prvni.rename(columns={"okres_polygon": "okres_kod_ruian", "n": "n_v_okrese"}).set_index(dvojice)
mapa["podil"] = mapa["n_v_okrese"] / mapa["n_dvojice"]
mapa["okres"] = mapa["okres_kod_ruian"].map(okres_nazev)
mapa["druhy_okres_kod"] = druhy["okres_polygon"]
mapa["druhy_okres"] = mapa["druhy_okres_kod"].map(okres_nazev)
mapa["druhy_podil"] = druhy["n"] / druhy["n_dvojice"]
mapa["n_nehod"] = vse.groupby(dvojice).size()          # včetně nehod bez GPS
mapa = mapa.reset_index().rename(columns={"okres_kod_pcr": "okres_kod"}).rename(columns={"n_dvojice": "n_s_gps"})
mapa = mapa[["kraj_kod", "okres_kod", "n_nehod", "n_s_gps", "okres_kod_ruian", "okres", "podil",
             "druhy_okres_kod", "druhy_okres", "druhy_podil"]]
mapa.to_csv(INTERIM / "map_okres_pcr.csv", index=False, encoding="utf-8")
print(f"\n=== Ověření dvojic (kraj_kod, okres_kod) z PČR -> okres z polygonu ({len(mapa)} dvojic) ===")
nizke = mapa[mapa["podil"] < PODIL_MIN].sort_values("podil")
print(f"dvojic s podílem >= {PODIL_MIN:.0%}: {int((mapa['podil'] >= PODIL_MIN).sum())} | pod: {len(nizke)}")
pd.set_option("display.width", 230, "display.max_columns", None)
print(nizke.round(3).to_string(index=False))

# přiřazení nehodám bez GPS podle tabulky (jen pokud okres nemají z polygonu)
chybi = vse["okres_polygon"].isna()
tabulka = mapa.set_index(["kraj_kod", "okres_kod"])
klic = pd.MultiIndex.from_frame(vse.loc[chybi, ["kraj_kod", "okres_kod_pcr"]])
z_tabulky = pd.DataFrame({"okres_kod": tabulka["okres_kod_ruian"].reindex(klic).to_numpy(),
                          "podil": tabulka["podil"].reindex(klic).to_numpy()}, index=vse.index[chybi])
print(f"\nnehod bez okresu z polygonu (bez GPS): {int(chybi.sum())} -> z tabulky PČR přiřazeno "
      f"{int(z_tabulky['okres_kod'].notna().sum())}; podíl dvojice u nich: "
      f"{z_tabulky['podil'].round(3).tolist()}")

# ---------------------------------------------------------------- spojení výsledku
vysledek = vse[["id_nehody"]].copy()
vysledek["okres_kod"] = vse["okres_polygon"]
vysledek["zpusob_prirazeni"] = vse["id_nehody"].map(prirazeno["zpusob_prirazeni"])
vysledek.loc[chybi, "okres_kod"] = z_tabulky["okres_kod"]
vysledek.loc[chybi & vysledek["okres_kod"].notna(), "zpusob_prirazeni"] = "tabulka_pcr"
vysledek["okres"] = vysledek["okres_kod"].map(okres_nazev)
vysledek["kraj"] = vysledek["okres_kod"].map(okres_kraj)

# ---------------------------------------------------------------- 4) obyvatelé okresů (ČSÚ)
cesko = int(csu.loc[csu["kod_csu"] == "CZ0", "obyvatele"].iat[0])
csu_okresy = csu[csu["kod_csu"].str.fullmatch(r"CZ0[0-9A-Z]{3}")]   # okresy mají kód CZ0 + 3 znaky
print(f"\n=== ČSÚ: počet obyvatel okresů k 1. 1. 2025 ({CSU_OKRESY.name}) ===")
print(f"řádků dat: {len(csu)} | řádků s kódem okresu CZ0xxx: {len(csu_okresy)} | Česko celkem: {cesko}")

# převod LAU1_KOD (RÚIAN) -> kód ČSÚ: stejný, jedinou výjimkou je Praha (CZ0100 -> CZ010, kraj = okres)
prevod = pd.DataFrame({"okres_kod": okresy["LAU1_KOD"]})
prevod["kod_csu"] = prevod["okres_kod"].where(prevod["okres_kod"] != PRAHA_LAU1, PRAHA_CSU)
prevod = prevod.merge(csu[["kod_csu", "nazev_csu", "obyvatele"]], on="kod_csu", how="left", validate="one_to_one")
prevod["okres"] = prevod["okres_kod"].map(okres_nazev)
shoda = int(prevod["obyvatele"].notna().sum())
print(f"shoda kódů okresů RÚIAN <-> ČSÚ: {shoda}/{POCET_OKRESU} (z toho převod jen u Prahy: "
      f"{int((prevod['okres_kod'] != prevod['kod_csu']).sum())})")
assert shoda == POCET_OKRESU, "ne všechny okresy mají obyvatele"
assert int(prevod["obyvatele"].sum()) == cesko, "součet obyvatel okresů neodpovídá číslu Česko"
print(f"součet obyvatel 77 okresů: {int(prevod['obyvatele'].sum())} = Česko {cesko}")

# křížová kontrola proti souboru s obcemi: součet obcí okresu = počet obyvatel okresu (tam má Praha kód CZ0100)
obce = pd.read_excel(CSU_OBCE, header=None, dtype=str, usecols=[0, 1, 3])
obce = obce[obce[1].str.fullmatch(r"\d+", na=False)]                      # řádky obcí (kód obce je číslo)
obce_soucet = pd.to_numeric(obce[3]).groupby(obce[0]).sum()
kontrola = prevod.set_index("okres_kod")["obyvatele"].eq(obce_soucet.reindex(prevod["okres_kod"]).to_numpy())
print(f"křížová kontrola se součtem obcí ({CSU_OBCE.name}, {len(obce)} obcí): shoda {int(kontrola.sum())}/{POCET_OKRESU} okresů, "
      f"Σ obcí = {int(obce_soucet.sum())}")
assert kontrola.all(), "součet obcí nesedí u okresů: " + ", ".join(kontrola[~kontrola].index)

vysledek["obyvatele_okres"] = vysledek["okres_kod"].map(prevod.set_index("okres_kod")["obyvatele"]).astype("Int64")

# ---------------------------------------------------------------- uložení
vysledek = vysledek[["id_nehody", "okres_kod", "okres", "kraj", "obyvatele_okres", "zpusob_prirazeni"]]
popisy = {
    "id_nehody": "identifikační číslo nehody (klíč pro spojení s tabulkou nehod)",
    "okres_kod": "kód okresu LAU 1 (CZ0xxx; Praha CZ0100), shodný s kódem ČSÚ; z polygonu RÚIAN",
    "okres": "název okresu z vrstvy OKRESY_P (RÚIAN); Praha = 'území Hlavního města Prahy'",
    "kraj": "název kraje, do kterého okres patří (ČSÚ podle kódu NUTS 3 okresu z RÚIAN)",
    "obyvatele_okres": "počet obyvatel okresu k 1. 1. 2025 (ČSÚ)",
    "zpusob_prirazeni": "polygon / polygon_nejblizsi (do 500 m za hranicí) / tabulka_pcr (nehoda bez GPS, podle dvojice kraj_kod + okres_kod z PČR)",
}
tabulka_pa = pa.Table.from_pandas(vysledek, preserve_index=False)
pole = [f.with_metadata({"description": popisy[f.name]}) for f in tabulka_pa.schema]
pq.write_table(tabulka_pa.cast(pa.schema(pole, metadata=tabulka_pa.schema.metadata)), INTERIM / "nehody_uzemi.parquet")

# číselník okresů pro datový model (77 řádků, kraj_kod = kód NUTS 3 kraje, např. CZ020)
ciselnik_okresu = prevod[["okres_kod", "okres", "obyvatele"]].merge(
    okresy[["LAU1_KOD", "NUTS3_KOD", "kraj"]].rename(columns={"LAU1_KOD": "okres_kod", "NUTS3_KOD": "kraj_kod"}),
    on="okres_kod", validate="one_to_one")[["okres_kod", "okres", "kraj_kod", "kraj", "obyvatele"]]
ciselnik_okresu["obyvatele"] = ciselnik_okresu["obyvatele"].astype("Int64")
popisy_c = {"okres_kod": popisy["okres_kod"], "okres": popisy["okres"],
            "kraj_kod": "kód kraje NUTS 3 (CZ010 ... CZ080) z vrstvy okresů RÚIAN (NUTS3_KOD)", "kraj": popisy["kraj"],
            "obyvatele": popisy["obyvatele_okres"]}
tc = pa.Table.from_pandas(ciselnik_okresu, preserve_index=False)
pq.write_table(tc.cast(pa.schema([f.with_metadata({"description": popisy_c[f.name]}) for f in tc.schema],
                                 metadata=tc.schema.metadata)), INTERIM / "okresy_ciselnik.parquet")

# ---------------------------------------------------------------- kontroly
print("\n=== Kontrolní počty ===")
print(f"nehody: {n} -> nehody_uzemi: {len(vysledek)} | duplicitní id_nehody: {vysledek['id_nehody'].duplicated().sum()} "
      f"| bez okresu: {int(vysledek['okres_kod'].isna().sum())} | bez obyvatel: {int(vysledek['obyvatele_okres'].isna().sum())}")
assert len(vysledek) == n and vysledek["id_nehody"].is_unique and vysledek["okres_kod"].notna().all()
print("způsob přiřazení:", vysledek["zpusob_prirazeni"].value_counts(dropna=False).to_dict())

# kraj z polygonu vs kraj podle PČR (kraj_kod -> název z kroku 04, doměnka)
porovnani = vse[["id_nehody", "kraj_kod", "kraj_pcr"]].merge(vysledek[["id_nehody", "kraj"]], on="id_nehody")
porovnani["kraj_pcr"] = porovnani["kraj_pcr"].replace({"Hl. m. Praha": "Hlavní město Praha"})  # jen jiný zápis názvu
porovnani["shoda"] = porovnani["kraj_pcr"] == porovnani["kraj"]
t = pd.DataFrame({"nehod_PČR": porovnani.groupby("kraj_pcr").size(),
                  "nehod_polygon": porovnani.groupby("kraj").size()}).fillna(0).astype(int)
t["rozdíl"] = t["nehod_polygon"] - t["nehod_PČR"]
t.index.name = "kraj"
print("\nPočty nehod podle kraje: podle PČR (kraj_kod, název z kroku 04) vs podle polygonu okresu")
print(t.to_string())
print(f"Σ: PČR {t['nehod_PČR'].sum()}, polygon {t['nehod_polygon'].sum()} | nehod s jiným krajem v PČR a v polygonu: "
      f"{int((~porovnani['shoda']).sum())} ({(~porovnani['shoda']).mean():.2%})")
# oficiální počty nehod podle krajů (PČR, prosinec 2025) vs. kraj podle p4a a podle polygonu
of = pd.DataFrame({"oficiálně": pd.Series(OFICIALNI_KRAJE), "p4a (PČR)": t["nehod_PČR"], "polygon": t["nehod_polygon"]})
of["p4a = oficiálně"] = of["p4a (PČR)"] == of["oficiálně"]
print("\nOficiální počty nehod podle krajů 2025 (PČR) vs. kraj podle p4a a podle polygonu okresu:")
print(of.to_string())
print(f"Σ oficiálně {of['oficiálně'].sum()} | shoda p4a s oficiálními počty: {int(of['p4a = oficiálně'].sum())}/14 krajů")
assert of["p4a = oficiálně"].all(), "počty podle p4a neodpovídají oficiálním počtům PČR"
vazba = porovnani.groupby("kraj_kod").agg(kraj_pcr=("kraj_pcr", "first"), nehod=("id_nehody", "size"),
                                         kraj_polygon=("kraj", lambda s: s.value_counts().index[0]),
                                         podil=("shoda", "mean"))
print("\nKód kraje PČR -> nejčastější kraj z polygonu (podíl nehod):")
print(vazba.round(4).to_string())
print("\nObyvatelé okresů: nejmenší {} ({}), největší {} ({})".format(
    prevod.nsmallest(1, "obyvatele")["obyvatele"].iat[0], prevod.nsmallest(1, "obyvatele")["okres"].iat[0],
    prevod.nlargest(1, "obyvatele")["obyvatele"].iat[0], prevod.nlargest(1, "obyvatele")["okres"].iat[0]))

uloz_kontroly("08_join_territory", {
    "tabulky": {"nehody": {"vstup": n, "vystup": len(vysledek), "sloupcu": vysledek.shape[1]},
                "okresy_ruian": {"zdroj": len(okresy), "vystup": len(ciselnik_okresu)},
                "csu_okresy": {"zdroj": len(csu_okresy) + 1, "vystup": len(ciselnik_okresu)}},  # 76 okresů + Praha (kraj CZ010)
    "duplicitni_id_nehody": int(vysledek["id_nehody"].duplicated().sum()),
    "nehody_bez_okresu": int(vysledek["okres_kod"].isna().sum()),
    "zpusob_prirazeni": vysledek["zpusob_prirazeni"].value_counts(dropna=False).to_dict(),
    "dvojice_kraj_okres_pcr": {"celkem": len(mapa), "podil_aspon_95": int((mapa["podil"] >= PODIL_MIN).sum()),
                               "pod_95": mapa[mapa["podil"] < PODIL_MIN][["kraj_kod", "okres_kod", "n_nehod", "okres",
                                                                           "podil", "druhy_okres", "druhy_podil"]]},
    "obyvatele": {"soucet_77_okresu": int(prevod["obyvatele"].sum()), "cesko_csu": cesko,
                  "shoda_kodu_okresu_ruian_csu": shoda, "okresu": POCET_OKRESU,
                  "krizova_kontrola_s_obcemi": int(kontrola.sum()), "obci": len(obce)},
    "kraje": of.reset_index().rename(columns={"index": "kraj"}),
    "nehod_s_jinym_krajem_pcr_vs_polygon": int((~porovnani["shoda"]).sum()),
})