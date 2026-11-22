"""Krok 03: načtení tabulek Policie ČR (HTML s příponou .xls) do parquetu.

Vstup:  data/raw/pcr/data2025/{Inehody,IVozidla,Inasledky,Ichodci,IntGPS}.xls
Výstup: data/interim/pcr_{nehody,vozidla,nasledky,chodci,gps}.parquet

Co skript dělá:
- přečte HTML tabulku (<TR>/<TD>) a z každého řádku zahodí poslední prázdnou buňku
  (každý řádek má o jednu buňku navíc oproti hlavičce – ověřeno v průzkumu),
- ořízne mezery kolem hodnot, prázdné buňky nechá jako prázdný text,
- všechny sloupce nechává jako text (typy se řeší až v dalším kroku),
- na konci vypíše kontrolní počty (řádky, duplicity klíče p1, spárování na Inehody).

Spuštění z kořene repozitáře:  python src/03_load_pcr.py
"""
import re
from pathlib import Path

import pandas as pd

from etl_checks import uloz_kontroly  # kontrolní čísla kroku do data/interim/checks_03_load_pcr.json

VSTUP = Path("data/raw/pcr/data2025")
VYSTUP = Path("data/interim")

# soubor -> název výstupu
SOUBORY = {
    "Inehody": "nehody",
    "IVozidla": "vozidla",
    "Inasledky": "nasledky",
    "Ichodci": "chodci",
    "IntGPS": "gps",
}


def nacti_html_tabulku(cesta: Path) -> pd.DataFrame:
    """Přečte HTML tabulku PČR a vrátí ji jako DataFrame s textovými sloupci."""
    syrova = cesta.read_bytes()
    try:
        text = syrova.decode("utf-8")
    except UnicodeDecodeError:
        text = syrova.decode("cp1250")

    radky = re.findall(r"<TR>(.*?)</TR>", text, flags=re.S | re.I)
    hlavicka = re.findall(r"<TH>(.*?)</TH>", radky[0], flags=re.S | re.I)
    data = []
    for radek in radky[1:]:
        bunky = re.findall(r"<TD>(.*?)</TD>", radek, flags=re.S | re.I)
        # řádek má o 1 buňku víc než hlavička -> poslední (prázdnou) zahodíme
        assert len(bunky) == len(hlavicka) + 1 and bunky[-1] == "", "neočekávaná struktura řádku"
        data.append([b.strip() for b in bunky[:-1]])
    df = pd.DataFrame(data, columns=hlavicka)
    df.attrs["radku_zdroj"] = len(radky) - 1  # datových řádků ve zdroji (bez hlavičky)
    return df


VYSTUP.mkdir(parents=True, exist_ok=True)
tabulky = {}
for soubor, nazev in SOUBORY.items():
    df = nacti_html_tabulku(VSTUP / f"{soubor}.xls")
    df.to_parquet(VYSTUP / f"pcr_{nazev}.parquet", index=False)
    tabulky[nazev] = df

# ---------------- kontrolní počty ----------------
print("=== Kontrolní počty ===")
nehody_p1 = set(tabulky["nehody"]["p1"])
for nazev, df in tabulky.items():
    nespar = (~df["p1"].isin(nehody_p1)).sum()
    print(f"{nazev:9} řádků: {len(df):>7} | sloupců: {df.shape[1]:>2} | "
          f"unikátních p1: {df['p1'].nunique():>6} | p1 mimo Inehody: {nespar}")
for nazev in ("nehody", "gps"):
    print(f"duplicitní p1 v {nazev}: {tabulky[nazev]['p1'].duplicated().sum()}")
print("duplicitní (p1, id_vozidla) ve vozidlech:",
      tabulky["vozidla"].duplicated(["p1", "id_vozidla"]).sum())

uloz_kontroly("03_load_pcr", {
    "tabulky": {nazev: {"zdroj": df.attrs["radku_zdroj"], "vystup": len(df), "sloupcu": df.shape[1],
                        "unikatnich_p1": df["p1"].nunique(), "p1_mimo_nehody": int((~df["p1"].isin(nehody_p1)).sum())}
                for nazev, df in tabulky.items()},
    "duplicitni_p1": {nazev: int(tabulky[nazev]["p1"].duplicated().sum()) for nazev in ("nehody", "gps")},
    "duplicitni_p1_id_vozidla_ve_vozidlech": int(tabulky["vozidla"].duplicated(["p1", "id_vozidla"]).sum()),
})