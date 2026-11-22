"""Krok 04: čištění dat Policie ČR podle sekce "Rozhodnutí o čištění" v docs/data_dictionary.md.

Vstup:  data/interim/pcr_{nehody,vozidla,gps}.parquet   (výstup kroku 03_load_pcr.py)
        data/raw/pcr/Položky_formuláře_WEB_aktualizace.xlsx  (číselník, jen pro popisky kódů)
Výstup: data/interim/pcr_{nehody,vozidla,gps}_clean.parquet

Co skript dělá:
nehody
- p2b (čas) -> hodina (0-23, jinak NA) a cas_kvalita ("přesný" / "jen hodina" / "neznámý"),
  sloupec p2b se zahodí (minuty se nepoužívají),
- p14*100 -> skoda_kc (hodnota se NEnásobí, už je v Kč),
- škoda na vozidlech se sečte přes vozidla nehody (viz vozidla) a odvodí se
  skoda_mimo_vozidla_kc = skoda_kc - skoda_vozidla_kc (záporné -> NA)
  a skoda_mimo_vozidla (bool) = skoda_mimo_vozidla_kc > 0,
- popisky kódů p15, p27 (kód mimo číselník -> "mimo číselník (<kód>)"),
- popisek kraje p4a_popis (přiřazení kódů ke krajům je domněnka, v číselníku PČR není),
- sloupec p38 se zahodí (není v číselníku).
vozidla
- p53 (stokoruny) -> skoda_vozidla_kc = p53 * 100, původní p53 se zahodí,
- popisky kódů p44, p52, p57 (p57 kód 2 = domněnka, viz dokumentace),
- sloupce p48b, p55b, p56 se zahodí (nejsou v číselníku).
gps
- ponechá jen p1, d, e (souřadnice se řeší v dalším kroku; h, i, j, k se zahodí).
parquet
- ke každému sloupci uloží do metadat schématu popis (klíč "description"): význam z číselníku,
  u odvozených sloupců vlastní popis.

Spuštění z kořene repozitáře:  python src/04_clean_pcr.py
"""
import re
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

INTERIM = Path("data/interim")
CISELNIK = Path("data/raw/pcr/Položky_formuláře_WEB_aktualizace.xlsx")

MAX_NESOULAD_P14 = 5  # kolik nehod s p14 = 0 a součtem škod vozidel > 0 ještě tolerujeme

# Kódy krajů p4a. DOMĚNKA: číselník krajů PČR není v XLSX ani na webu PČR (hledáno).
# Kódy 01, 04, 07, 15 potvrdil autor; ostatní jsou přiřazeny podle mediánu polohy nehod
# (viz docs/data_dictionary.md, sekce "Kraj p4a").
P4A_KRAJ = {
    "00": "Hl. m. Praha", "01": "Středočeský kraj", "02": "Jihočeský kraj", "03": "Plzeňský kraj",
    "04": "Ústecký kraj", "05": "Královéhradecký kraj", "06": "Jihomoravský kraj",
    "07": "Moravskoslezský kraj", "14": "Olomoucký kraj", "15": "Zlínský kraj",
    "16": "Kraj Vysočina", "17": "Pardubický kraj", "18": "Liberecký kraj", "19": "Karlovarský kraj",
}


# ---------------------------------------------------------------- číselník (popisky kódů)
def normalizuj(kod: str) -> str:
    """'01' a '1' jsou stejný kód."""
    return str(int(kod)) if kod.isdigit() else kod


def nacti_ciselnik(cesta: Path) -> dict:
    """Vrátí {kód položky: {"nazev": ..., "hodnoty": {kód: popisek}}}.

    Struktura listu: sloupec 0 = číslo položky (jen u hlavní položky), sloupec 1 = kód položky
    (p15) nebo kód hodnoty (1, 2, 10-99), sloupec 2 = význam, sloupec 3 = bližší definice,
    sloupce 8-9 = název a význam GPS sloupce (d = souřadnice X, e = souřadnice Y).
    """
    df = pd.read_excel(cesta, header=None, dtype=str).fillna("")
    df = df.apply(lambda s: s.str.strip())
    polozky, klic = {}, None
    for _, r in df.iloc[1:].iterrows():
        c0, c1, c2, c3 = r[0], r[1], r[2], r[3]
        if c0 != "" or re.fullmatch(r"p\d+[a-z]?", c1):
            klic = c1
            polozky[klic] = {"nazev": c2, "hodnoty": {}}
        elif c1 != "" and klic:
            hodnoty = polozky[klic]["hodnoty"]
            kod = c1[:-2] if c1.endswith(".0") else c1
            text = (c2 + (f" ({c3})" if c3 else "")).strip()
            if kod in hodnoty and hodnoty[kod] != text:
                text = hodnoty[kod] + " / " + text  # stejný kód, dva významy (p44: 18)
            hodnoty[kod] = text
    for _, r in df[df[8] != ""].iterrows():  # GPS souřadnice
        polozky[r[8]] = {"nazev": r[9], "hodnoty": {}}
    return polozky


def nacti_popisky(ciselnik: dict, sloupce: list[str]) -> dict:
    """Vrátí {sloupec: {kód: popisek}} pro zadané položky číselníku."""
    return {s: ciselnik[s]["hodnoty"] for s in sloupce}


# Popisy sloupců, které nejsou v číselníku (odvozené sloupce a sloupec, který číselník nezná)
VLASTNI_POPISY = {
    "id_vozidla": "pořadové číslo vozidla v rámci nehody (v číselníku není, spolu s p1 tvoří klíč)",
    "hodina": "hodina nehody 0-23 z p2b; NA = čas neznámý (p2b = 2560)",
    "cas_kvalita": "kvalita času z p2b: přesný / jen hodina (minuta 60 = neznámá) / neznámý (hodina 25)",
    "skoda_kc": "celková hmotná škoda v Kč (z p14*100, hodnota už je v Kč, součet = 8 346,9 mil. Kč)",
    "skoda_vozidla_kc": "součet škod na vozidlech nehody v Kč (součet p53 × 100; p53 je ve stokorunách)",
    "skoda_mimo_vozidla_kc": "skoda_kc minus skoda_vozidla_kc v Kč; škoda mimo vozidla, "
                             "obsah p14 nad rámec vozidel číselník neuvádí",
    "skoda_mimo_vozidla": "škoda mimo vozidla; True = skoda_mimo_vozidla_kc > 0",
    "p4a_popis": "kraj podle kódu p4a; přiřazení kódů ke krajům NENÍ v číselníku PČR (domněnka: "
                 "kódy 01, 04, 07, 15 potvrdil autor, ostatní odvozeny z polohy nehod)",
    "p15_popis": "popisek kódu p15 z číselníku; neznámý kód = 'mimo číselník (kód)'",
    "p27_popis": "popisek kódu p27 z číselníku; neznámý kód = 'mimo číselník (kód)'",
    "p44_popis": "popisek kódu p44 z číselníku; neznámý kód = 'mimo číselník (kód)'",
    "p52_popis": "popisek kódu p52 z číselníku; neznámý kód = 'mimo číselník (kód)'",
    "p57_popis": "popisek kódu p57 z číselníku; kód 2 = domněnka (sloučené kódy 21/22); "
                 "neznámý kód = 'mimo číselník (kód)'",
}


def zapis_parquet(df: pd.DataFrame, cesta: Path, ciselnik: dict, navic: dict | None = None) -> None:
    """Uloží DataFrame do parquetu; ke každému sloupci přidá do metadat klíč 'description'.
    `navic` přebíjí popisy pro sloupce, které mají v dané tabulce jiný význam."""
    tabulka = pa.Table.from_pandas(df, preserve_index=False)
    pole = []
    for f in tabulka.schema:
        popis = ((navic or {}).get(f.name) or VLASTNI_POPISY.get(f.name)
                 or (ciselnik.get(f.name) or {}).get("nazev"))
        assert popis, f"chybí popis sloupce {f.name}"
        pole.append(f.with_metadata({"description": popis}))
    pq.write_table(tabulka.cast(pa.schema(pole, metadata=tabulka.schema.metadata)), cesta)


def pridej_popisek(df: pd.DataFrame, sloupec: str, popisky: dict, vlastni: dict | None = None):
    """Přidá sloupec <sloupec>_popis. Prázdná hodnota -> NA, neznámý kód -> 'mimo číselník (kód)'."""
    slovnik = {}
    for kod, text in popisky.items():
        m = re.fullmatch(r"(\d+)-(\d+)", kod)  # rozsah kódů (p52: 10-99)
        if m:
            slovnik.update({str(i): text for i in range(int(m[1]), int(m[2]) + 1)})
        else:
            slovnik[normalizuj(kod)] = text
    slovnik.update(vlastni or {})

    def popis(hodnota):
        if hodnota == "":
            return pd.NA
        return slovnik.get(normalizuj(hodnota), f"mimo číselník ({hodnota})")

    df[f"{sloupec}_popis"] = df[sloupec].map(popis)


# ---------------------------------------------------------------- načtení
nehody = pd.read_parquet(INTERIM / "pcr_nehody.parquet")
vozidla = pd.read_parquet(INTERIM / "pcr_vozidla.parquet")
gps = pd.read_parquet(INTERIM / "pcr_gps.parquet")
vstup = {"nehody": len(nehody), "vozidla": len(vozidla), "gps": len(gps)}

ciselnik = nacti_ciselnik(CISELNIK)
popisky = nacti_popisky(ciselnik, ["p15", "p27", "p44", "p52", "p57"])

# ---------------------------------------------------------------- vozidla
# p53 je ve stokorunách (číselník) -> × 100 = Kč; test proti p14 je v dokumentaci
vozidla["skoda_vozidla_kc"] = pd.to_numeric(vozidla["p53"], errors="raise") * 100
vozidla = vozidla.drop(columns=["p53", "p48b", "p55b", "p56"])

pridej_popisek(vozidla, "p44", popisky["p44"])
pridej_popisek(vozidla, "p52", popisky["p52"])
# p57 kód 2: domněnka odvozená z dat (21 a 22 se v datech nevyskytují), viz dokumentace
pridej_popisek(vozidla, "p57", popisky["p57"],
               vlastni={"2": "unaven, usnul / náhlá fyzická indispozice (pravděpodobně sloučené kódy 21/22)"})

# ---------------------------------------------------------------- nehody: čas
# ověření dvou známých vzorů; jiný vzor = zastavit (rozhodnutí v dokumentaci platí jen pro ně)
assert nehody["p2b"].str.fullmatch(r"\d{4}").all(), "p2b není ve tvaru HHMM"
hh = pd.to_numeric(nehody["p2b"].str[:2])
mm = pd.to_numeric(nehody["p2b"].str[2:])
assert (hh.between(0, 23) | (hh == 25)).all(), "neočekávaná hodina v p2b"
assert (mm.between(0, 59) | (mm == 60)).all(), "neočekávaná minuta v p2b"
assert (mm[hh == 25] == 60).all(), "hodina 25 bez minuty 60"

nehody["hodina"] = hh.where(hh <= 23).astype("Int64")
nehody["cas_kvalita"] = "přesný"
nehody.loc[(hh <= 23) & (mm == 60), "cas_kvalita"] = "jen hodina"
nehody.loc[hh > 23, "cas_kvalita"] = "neznámý"
nehody = nehody.drop(columns=["p2b", "p38"])

# ---------------------------------------------------------------- nehody: škoda
# p14*100 je už v Kč (součet = 8 346,9 mil. Kč = údaj PČR), proto bez násobení
p14 = pd.to_numeric(nehody["p14*100"].str.replace(",", "."))
assert (p14 % 1 == 0).all() and (p14 >= 0).all()
nehody["skoda_kc"] = p14.astype("Int64")
nehody = nehody.drop(columns=["p14*100"])

soucet_vozidel = vozidla.groupby("p1")["skoda_vozidla_kc"].sum().rename("skoda_vozidla_kc")
nehody = nehody.merge(soucet_vozidel, on="p1", how="left", validate="one_to_one")
assert nehody["skoda_vozidla_kc"].notna().all(), "nehoda bez vozidla"
nehody["skoda_vozidla_kc"] = nehody["skoda_vozidla_kc"].astype("Int64")

# nehody s p14 = 0, ale škodou na vozidlech > 0: kdyby jich bylo víc než pár, škodu dáme na NA
nesoulad = (nehody["skoda_kc"] == 0) & (nehody["skoda_vozidla_kc"] > 0)
if nesoulad.sum() > MAX_NESOULAD_P14:
    nehody.loc[nesoulad, "skoda_kc"] = pd.NA

# škoda mimo vozidla; záporný rozdíl -> NA
rozdil = nehody["skoda_kc"] - nehody["skoda_vozidla_kc"]
nehody["skoda_mimo_vozidla_kc"] = rozdil.where(rozdil >= 0)
nehody["skoda_mimo_vozidla"] = (nehody["skoda_mimo_vozidla_kc"] > 0).astype("boolean")

pridej_popisek(nehody, "p4a", P4A_KRAJ)
pridej_popisek(nehody, "p15", popisky["p15"])
pridej_popisek(nehody, "p27", popisky["p27"])

# ---------------------------------------------------------------- gps
gps = gps[["p1", "d", "e"]]  # h, i, j, k nejsou v číselníku

# ---------------------------------------------------------------- uložení
zapis_parquet(nehody, INTERIM / "pcr_nehody_clean.parquet", ciselnik)
zapis_parquet(vozidla, INTERIM / "pcr_vozidla_clean.parquet", ciselnik,
              navic={"skoda_vozidla_kc": "škoda na vozidle v Kč (p53 × 100; p53 je ve stokorunách)"})
zapis_parquet(gps, INTERIM / "pcr_gps_clean.parquet", ciselnik)

# ---------------------------------------------------------------- kontrolní počty
print("=== Kontrolní počty ===")
for nazev, df in (("nehody", nehody), ("vozidla", vozidla), ("gps", gps)):
    print(f"{nazev:8} řádků na vstupu {vstup[nazev]:>7} -> na výstupu {len(df):>7} | sloupců {df.shape[1]}")
print("duplicitní p1 v nehody:", nehody["p1"].duplicated().sum(),
      "| duplicitní (p1, id_vozidla) ve vozidla:", vozidla.duplicated(["p1", "id_vozidla"]).sum())
print("nehody bez vozidla:", len(set(nehody["p1"]) - set(vozidla["p1"])),
      "| vozidla bez nehody:", len(set(vozidla["p1"]) - set(nehody["p1"])))
print("\ncas_kvalita:", nehody["cas_kvalita"].value_counts().to_dict())
print("hodina NA:", nehody["hodina"].isna().sum())
print(f"\nΣ skoda_kc = {nehody['skoda_kc'].sum():,} Kč (očekáváno 8 346 912 600 = 8 346,9 mil. Kč)")
assert nehody["skoda_kc"].sum() == 8_346_912_600, "součet škody nesedí s údajem PČR"
print(f"Σ skoda_vozidla_kc = {nehody['skoda_vozidla_kc'].sum():,} Kč")
print("nehod s p14 = 0 a škodou vozidel > 0:", int(nesoulad.sum()),
      "(skoda_kc NA)" if nesoulad.sum() > MAX_NESOULAD_P14 else "(ponecháno)")
print("záporný rozdíl (skoda_mimo_vozidla_kc = NA):", int((rozdil < 0).sum()))
print("skoda_mimo_vozidla:", {bool(k): int(v) for k, v in nehody["skoda_mimo_vozidla"].value_counts().items()})
for df, sl in ((nehody, ["p15", "p27"]), (vozidla, ["p44", "p52", "p57"])):
    for s in sl:
        mimo = df[f"{s}_popis"].dropna().loc[lambda x: x.str.startswith("mimo číselník")]
        print(f"{s}: mimo číselník {len(mimo)} řádků", mimo.value_counts().to_dict())
print("p57 kód 2:", (vozidla["p57"] == "2").sum(), "řádků ->", vozidla.loc[vozidla["p57"] == "2", "p57_popis"].iat[0])
print("p44 kód 18:", vozidla.loc[vozidla["p44"] == "18", "p44_popis"].iat[0])

# kontrola metadat: každý sloupec v uložených parquetech má popis
print("\nPopisy sloupců v metadatech parquetu:")
for nazev in ("nehody", "vozidla", "gps"):
    schema = pq.read_schema(INTERIM / f"pcr_{nazev}_clean.parquet")
    bez = [f.name for f in schema if not (f.metadata or {}).get(b"description")]
    print(f"{nazev:8} sloupců {len(schema)}, bez popisu {len(bez)}")
