"""Krok 06: načtení stanic a denních dat ČHMÚ (rok 2025) do parquetu.

Vstup:  data/raw/chmi/meta1.csv                      (metadata stanic; více řádků na stanici = historie)
        data/raw/chmi/daily/<prvek>/dly-<stanice>-<prvek>.csv   (prvky T, TMA, TMI, SRA, SCE, Fmax)
Výstup: data/interim/chmi_stations.parquet  (station_id, nazev, lat, lon, vyska; 1 řádek na stanici)
        data/interim/chmi_daily.parquet     (dlouhý formát: station_id, datum, prvek, hodnota + kvalita, priznak)

Formát vstupu (ověřeno v datech):
- meta1.csv: WSI = id stanice, FULL_NAME = název, GEOGR1 = zeměpisná délka, GEOGR2 = zeměpisná šířka,
  ELEVATION = výška (m), BEGIN_DATE/END_DATE = období, kdy platí daná poloha. Přesunuté stanice mají
  víc řádků; bereme řádek s nejpozdějším BEGIN_DATE (poslední poloha). Sloupec "Unnamed: 8" je prázdný.
- denní soubory: STATION, ELEMENT, TIMEFUNC (typ hodnoty), DT (datum a čas v UTC, např. 2025-01-01T06:00Z),
  VALUE, FLAG, QUALITY. Datum = prvních 10 znaků DT. Poslední sloupec je prázdný.
- T má na den čtyři typy hodnot (AVG, 06:00, 13:00, 20:00); bereme AVG (denní průměr = (06 + 13 + 2·20)/4,
  ověřeno). Ostatní prvky mají jediný typ hodnoty.
- FLAG a QUALITY ukládáme beze změny (význam kódů nemáme v dokumentaci), do hodnoty se nezasahuje.

Kontroly se jen vypisují (nic se nemaže ani neopravuje): počet stanic na prvek, počet dní na stanici,
stanice bez souřadnic, duplicity, nesmyslné hodnoty.

Spuštění z kořene repozitáře:  python src/06_load_chmi.py
"""
import re
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from etl_checks import uloz_kontroly  # kontrolní čísla kroku do data/interim/checks_06_load_chmi.json

RAW = Path("data/raw/chmi")
INTERIM = Path("data/interim")
PRVKY = ["T", "TMA", "TMI", "SRA", "SCE", "Fmax"]
TYP_T = "AVG"  # u prvku T chceme denní průměr
ROK = 2025
POPISY_PRVKU = {  # jen pro výpis; význam prvků podle označení ČHMÚ
    "T": "teplota (denní průměr AVG)", "TMA": "maximální teplota", "TMI": "minimální teplota",
    "SRA": "srážky", "SCE": "sněhová pokrývka", "Fmax": "maximální rychlost větru",
}


def zapis_parquet(df: pd.DataFrame, cesta: Path, popisy: dict) -> None:
    """Uloží parquet a ke každému sloupci přidá metadata 'description'."""
    tabulka = pa.Table.from_pandas(df, preserve_index=False)
    pole = [f.with_metadata({"description": popisy[f.name]}) for f in tabulka.schema]
    pq.write_table(tabulka.cast(pa.schema(pole, metadata=tabulka.schema.metadata)), cesta)


# ---------------------------------------------------------------- denní data
casti = []
radku_zdroj = 0  # všechny řádky všech denních souborů (včetně typů hodnot u T, které se zahodí)
soubory_na_prvek = {}
for prvek in PRVKY:
    soubory = sorted((RAW / "daily" / prvek).glob("*.csv"))
    soubory_na_prvek[prvek] = len(soubory)
    for soubor in soubory:
        df = pd.read_csv(soubor, usecols=["STATION", "ELEMENT", "TIMEFUNC", "DT", "VALUE", "FLAG", "QUALITY"])
        radku_zdroj += len(df)
        id_ze_souboru = re.fullmatch(rf"dly-(.+)-{prvek}\.csv", soubor.name).group(1)
        assert (df["STATION"] == id_ze_souboru).all() and (df["ELEMENT"] == prvek).all(), soubor.name
        if prvek == "T":
            df = df[df["TIMEFUNC"] == TYP_T]          # jen denní průměr
        else:
            assert df["TIMEFUNC"].nunique() == 1, f"{soubor.name}: víc typů hodnot {df['TIMEFUNC'].unique()}"
        casti.append(df)

radky_nacteno = sum(len(c) for c in casti)
surova = pd.concat(casti, ignore_index=True)
daily = pd.DataFrame({
    "station_id": surova["STATION"],
    "datum": pd.to_datetime(surova["DT"].str[:10], format="%Y-%m-%d"),
    "prvek": surova["ELEMENT"],
    "hodnota": surova["VALUE"].astype("float64"),
    "kvalita": surova["QUALITY"],
    "priznak": surova["FLAG"],
})
assert daily["datum"].dt.year.eq(ROK).all(), "v datech je i jiný rok než 2025"

# ---------------------------------------------------------------- stanice
meta = pd.read_csv(RAW / "meta1.csv").drop(columns=["Unnamed: 8"])
meta_stanice_v_datech = meta[meta["WSI"].isin(daily["station_id"].unique())]
# poslední poloha = řádek s nejpozdějším BEGIN_DATE (ISO text, řadí se správně)
posledni = meta_stanice_v_datech.sort_values(["WSI", "BEGIN_DATE", "END_DATE"]).groupby("WSI").tail(1)
assert posledni["WSI"].is_unique
stations = pd.DataFrame({
    "station_id": posledni["WSI"], "nazev": posledni["FULL_NAME"],
    "lat": posledni["GEOGR2"], "lon": posledni["GEOGR1"], "vyska": posledni["ELEVATION"],
}).sort_values("station_id").reset_index(drop=True)
presunute = (meta_stanice_v_datech.groupby("WSI")[["GEOGR1", "GEOGR2"]].nunique().max(axis=1) > 1).sum()

# ---------------------------------------------------------------- uložení
INTERIM.mkdir(parents=True, exist_ok=True)
zapis_parquet(stations, INTERIM / "chmi_stations.parquet", {
    "station_id": "identifikátor stanice (WSI, např. 0-20000-0-11406)", "nazev": "název stanice (FULL_NAME)",
    "lat": "zeměpisná šířka stanice (GEOGR2), poslední známá poloha", "lon": "zeměpisná délka stanice (GEOGR1), poslední známá poloha",
    "vyska": "nadmořská výška stanice v metrech (ELEVATION)"})
daily = daily.sort_values(["prvek", "station_id", "datum"]).reset_index(drop=True)
zapis_parquet(daily, INTERIM / "chmi_daily.parquet", {
    "station_id": "identifikátor stanice (STATION)", "datum": "den měření (první část DT; DT je v UTC)",
    "prvek": "T = denní průměr teploty (AVG), TMA/TMI = max/min teplota, SRA = srážky, SCE = sněhová pokrývka, Fmax = max. rychlost větru",
    "hodnota": "naměřená hodnota (VALUE), beze změny",
    "kvalita": "QUALITY ze zdroje beze změny (význam kódů není v dokumentaci)",
    "priznak": "FLAG ze zdroje beze změny (význam kódů není v dokumentaci)"})

# ---------------------------------------------------------------- kontrolní počty
print("=== Kontrolní počty ===")
print(f"soubory na prvek: {soubory_na_prvek}")
print(f"řádků načteno (po výběru typu hodnoty u T): {radky_nacteno} -> chmi_daily: {len(daily)}")
print(f"duplicitní (station_id, datum, prvek): {daily.duplicated(['station_id', 'datum', 'prvek']).sum()}")
print(f"chybějící hodnota (NaN): {int(daily['hodnota'].isna().sum())}")

print("\nStanice na prvek a dní na stanici (rok 2025 má 365 dní):")
dni = daily.groupby(["prvek", "station_id"]).size().rename("dni").reset_index()
for prvek in PRVKY:
    d = dni[dni["prvek"] == prvek]["dni"]
    print(f"  {prvek:5} stanic {len(d):>3} | dní min {d.min():>3}, max {d.max():>3} | "
          f"stanic s < 365 dny: {int((d < 365).sum()):>3} | s > 365 dny: {int((d > 365).sum())}")
assert (dni["dni"] <= 365).all(), "stanice s víc než 365 dny"

print(f"\nstanice v datech: {daily['station_id'].nunique()} | ve výstupu chmi_stations: {len(stations)} "
      f"| v meta1 celkem (včetně historických a zahraničních): {meta['WSI'].nunique()}")
bez_meta = sorted(set(daily["station_id"]) - set(meta["WSI"]))
print(f"stanice v datech bez záznamu v meta1: {len(bez_meta)} {bez_meta[:5]}")
print(f"stanice bez souřadnic: {int(stations[['lat', 'lon']].isna().any(axis=1).sum())} | "
      f"bez výšky: {int(stations['vyska'].isna().sum())} | přesunuté (víc poloh v meta1): {int(presunute)}")
konec = posledni[~posledni["END_DATE"].str.startswith("3999")]
print(f"stanice, jejichž poslední řádek v meta1 skončil (END_DATE není 3999): {len(konec)} "
      f"{konec[['WSI', 'END_DATE']].head(5).values.tolist()}")
print(f"lat {stations['lat'].min():.3f}–{stations['lat'].max():.3f}, lon {stations['lon'].min():.3f}–{stations['lon'].max():.3f}")

print("\nRozsah hodnot a nesmyslné hodnoty (jen výpis, nic se neupravuje):")
for prvek in PRVKY:
    h = daily.loc[daily["prvek"] == prvek, "hodnota"]
    print(f"  {prvek:5} min {h.min():>7.1f}, max {h.max():>7.1f}")
mimo_teplota = daily[daily["prvek"].isin(["T", "TMA", "TMI"]) & ~daily["hodnota"].between(-40, 45)]
zaporne = daily[daily["prvek"].isin(["SRA", "SCE"]) & (daily["hodnota"] < 0)]
zaporny_vitr = daily[(daily["prvek"] == "Fmax") & (daily["hodnota"] < 0)]
print(f"teplota mimo -40..45 °C: {len(mimo_teplota)} | záporné srážky/sníh: {len(zaporne)} | záporný vítr: {len(zaporny_vitr)}")
for nazev, df in (("teplota mimo rozsah", mimo_teplota), ("záporné srážky/sníh", zaporne), ("záporný vítr", zaporny_vitr)):
    if len(df):
        print(f"  {nazev}:"); print(df.head(5).to_string(index=False))
print("\nPoužití FLAG a QUALITY (význam kódů neznáme, jen četnosti):")
print("  QUALITY:", daily["kvalita"].value_counts(dropna=False).to_dict())
print("  FLAG podle prvku:", {p: daily.loc[daily["prvek"] == p, "priznak"].value_counts().to_dict() for p in PRVKY})

uloz_kontroly("06_load_chmi", {
    "tabulky": {"chmi_stanice": {"zdroj": len(meta), "vystup": len(stations), "sloupcu": stations.shape[1]},
                "chmi_denni": {"zdroj": radku_zdroj, "vystup": len(daily), "sloupcu": daily.shape[1]}},
    "soubory_na_prvek": soubory_na_prvek,
    "stanic_v_meta1": int(meta["WSI"].nunique()), "stanic_v_datech": int(daily["station_id"].nunique()),
    "stanic_bez_meta1": len(bez_meta), "stanic_bez_souradnic": int(stations[["lat", "lon"]].isna().any(axis=1).sum()),
    "duplicity_station_datum_prvek": int(daily.duplicated(["station_id", "datum", "prvek"]).sum()),
    "hodnota_nan": int(daily["hodnota"].isna().sum()),
    "prvky": {prvek: {"stanic": int(len(dni[dni["prvek"] == prvek])), "dni_min": int(dni.loc[dni["prvek"] == prvek, "dni"].min()),
                      "dni_max": int(dni.loc[dni["prvek"] == prvek, "dni"].max()),
                      "min": float(daily.loc[daily["prvek"] == prvek, "hodnota"].min()),
                      "max": float(daily.loc[daily["prvek"] == prvek, "hodnota"].max())} for prvek in PRVKY},
    "nesmyslne_hodnoty": {"teplota_mimo_rozsah": len(mimo_teplota), "zaporne_srazky_snih": len(zaporne),
                          "zaporny_vitr": len(zaporny_vitr)},
})