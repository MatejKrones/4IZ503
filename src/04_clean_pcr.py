"""Krok 04: čištění dat Policie ČR a přejmenování sloupců na čitelné snake_case názvy.

Vstup:  data/interim/pcr_{nehody,vozidla,nasledky,chodci,gps}.parquet   (výstup kroku 03_load_pcr.py)
        data/raw/pcr/Položky_formuláře_WEB_aktualizace.xlsx  (číselník: významy a popisky kódů)
Výstup: data/interim/pcr_{nehody,vozidla,nasledky,chodci,gps}_clean.parquet
        data/interim/column_map.csv                  (mapování názvů: nový název <-> kód PČR)
        docs/data_dictionary.md                      (sekce "Mapování názvů sloupců")

Čištění podle sekce "Rozhodnutí o čištění" v docs/data_dictionary.md:
nehody
- p2b (čas) -> hodina (0-23, jinak NA) a cas_kvalita ("přesný" / "jen hodina" / "neznámý"),
  sloupec p2b se zahodí (minuty se nepoužívají),
- p14*100 -> skoda_kc (hodnota se NEnásobí, už je v Kč),
- škoda na vozidlech se sečte přes vozidla nehody; odvodí se
  skoda_mimo_vozidla_kc = skoda_kc - skoda_vozidla_kc (záporné -> NA)
  a skoda_mimo_vozidla (bool) = skoda_mimo_vozidla_kc > 0,
- sloupec p38 se zahodí (není v číselníku).
vozidla
- p53 (stokoruny) -> skoda_vozidla_kc = p53 * 100, původní p53 se zahodí,
- sloupce p48b, p55b, p56 se zahodí (nejsou v číselníku).
nasledky, chodci
- jen přejmenování sloupců a popisky kódů (osoby nemají v datech vlastní ID, řádky se nemění ani nededuplikují)
gps
- ponechá jen p1, d, e (souřadnice se řeší v kroku 05; h, i, j, k se zahodí).

Přejmenování (df.rename):
- kategoriální sloupec pNN -> <nazev>_kod (původní kód PČR) + nový sloupec <nazev> s popiskem z číselníku
  (kód mimo číselník -> "mimo číselník (<kód>)"; p57 kód 2 a kraje p4a jsou domněnky, viz dokumentace),
- ostatní sloupce dostanou čitelný název (p1 -> id_nehody, p13a -> usmrceno, ...),
- typy sloupců se zatím NEMĚNÍ (všechno z PČR zůstává text),
- do metadat parquetu se ke každému sloupci uloží "description" (význam) a "pcr_column" (původní kód PČR).

Spuštění z kořene repozitáře:  python src/04_clean_pcr.py
"""
import re
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from etl_checks import uloz_kontroly  # kontrolní čísla kroku do data/interim/checks_04_clean_pcr.json

INTERIM = Path("data/interim")
CISELNIK = Path("data/raw/pcr/Položky_formuláře_WEB_aktualizace.xlsx")
MAPA_CSV = INTERIM / "column_map.csv"
DOKUMENTACE = Path("docs/data_dictionary.md")

MAX_NESOULAD_P14 = 5  # kolik nehod s p14 = 0 a součtem škod vozidel > 0 ještě tolerujeme

# Kódy krajů p4a. DOMĚNKA: číselník krajů PČR není v XLSX ani na webu PČR (hledáno).
# Kódy 01, 04, 07, 15 potvrdil autor; ostatní jsou přiřazeny podle mediánu polohy nehod a ověřeny
# polygony okresů v kroku 08 (viz docs/data_dictionary.md, sekce "Kraj p4a").
P4A_KRAJ = {
    "00": "Hl. m. Praha", "01": "Středočeský kraj", "02": "Jihočeský kraj", "03": "Plzeňský kraj",
    "04": "Ústecký kraj", "05": "Královéhradecký kraj", "06": "Jihomoravský kraj",
    "07": "Moravskoslezský kraj", "14": "Olomoucký kraj", "15": "Zlínský kraj",
    "16": "Kraj Vysočina", "17": "Pardubický kraj", "18": "Liberecký kraj", "19": "Karlovarský kraj",
}

# ---------------------------------------------------------------- pojmenování sloupců
# kategoriální sloupce: kód PČR -> základ názvu (vznikne <základ>_kod a <základ> s popiskem)
KATEGORIE_NEHODY = {
    "p4a": "kraj", "p5a": "lokalita", "p6": "druh_nehody", "p7": "druh_srazky",
    "p8": "druh_prekazky", "p8a": "druh_zvere", "p9": "charakter_nehody", "p10": "zavineni",
    "p11": "alkohol_vinik", "p11a": "drogy_vinik", "p12": "hlavni_pricina",
    "p15": "povrch_vozovky", "p16": "stav_povrchu", "p17": "stav_komunikace",
    "p18": "povetrnostni_podminky", "p19": "viditelnost", "p20": "rozhledove_pomery",
    "p21": "deleni_komunikace", "p22": "situovani_nehody", "p23": "rizeni_provozu",
    "p24": "mistni_uprava_prednosti", "p27": "specificke_misto", "p28": "smerove_pomery",
    "p35": "misto_nehody", "p36": "druh_komunikace", "p39": "druh_krizici_komunikace",
}
# kategoriální sloupce bez seznamu kódů v číselníku -> jen <název>_kod
JEN_KOD_NEHODY = {"p4b": "okres_kod", "p4c": "utvar_kod"}  # názvy podle číselníku PČR (okres, útvar)
OSTATNI_NEHODY = {
    "p1": "id_nehody", "p2a": "datum", "p13a": "usmrceno", "p13b": "tezce_zraneno",
    "p13c": "lehce_zraneno", "p34": "pocet_vozidel", "p37": "cislo_komunikace",
}
KATEGORIE_VOZIDLA = {
    "p44": "druh_vozidla", "p45a": "znacka", "p45d": "pohon", "p45f": "pneumatiky",
    "p48a": "charakteristika_vozidla", "p49": "smyk", "p50a": "stav_po_nehode", "p50b": "unik_hmot",
    "p51": "vyprosteni", "p52": "smer_jizdy", "p55a": "kategorie_ridice", "p57": "stav_ridice",
    "p58": "ovlivneni_ridice",
}
OSTATNI_VOZIDLA = {"p1": "id_nehody", "p45b": "udaj_o_vozidle", "p47": "rok_vyroby_dvojcisli"}
KATEGORIE_NASLEDKY = {  # osoby ve vozidlech (tabulka Inasledky, položka p59)
    "p59a": "role_v_vozidle", "p59b": "ochranny_prvek", "p59c": "pohlavi", "p59f": "prvni_pomoc", "p59g": "nasledek",
}
OSTATNI_NASLEDKY = {"p1": "id_nehody", "p59d": "vek", "p59e": "stat_kod"}  # stát: číselník států není v XLSX
ODVOZENE_NASLEDKY = {"id_vozidla": ("id_vozidla", "pořadové číslo vozidla v rámci nehody (v číselníku není), spolu s id_nehody určuje vozidlo")}
KATEGORIE_CHODCI = {  # chodci (tabulka Ichodci, položky p29-p33)
    "p29": "kategorie_chodce", "p29a": "reflexni_prvky", "p29b": "osobni_prepravnik", "p30": "stav_chodce",
    "p30a": "alkohol_chodec", "p30b": "droga_chodec", "p31": "chovani_chodce", "p32": "situace_chodce",
    "p33c": "pohlavi", "p33f": "prvni_pomoc", "p33g": "nasledek",
}
OSTATNI_CHODCI = {"p1": "id_nehody", "p33d": "vek", "p33e": "stat_kod"}
OSTATNI_GPS = {"p1": "id_nehody"}  # d, e zůstávají (surové souřadnice, řeší krok 05)

# Odvozené / nové sloupce: název -> (z čeho vznikl, popis). Mají už čitelný název.
ODVOZENE_NEHODY = {
    "hodina": ("p2b", "hodina nehody 0-23 z p2b; NA = čas neznámý (p2b = 2560)"),
    "cas_kvalita": ("p2b", "kvalita času z p2b: přesný / jen hodina (minuta 60 = neznámá) / neznámý (hodina 25)"),
    "skoda_kc": ("p14*100", "celková hmotná škoda v Kč (z p14*100, hodnota už je v Kč, součet = 8 346,9 mil. Kč)"),
    "skoda_vozidla_kc": ("p53", "součet škod na vozidlech nehody v Kč (součet p53 × 100; p53 je ve stokorunách)"),
    "skoda_mimo_vozidla_kc": ("p14*100, p53", "skoda_kc minus skoda_vozidla_kc v Kč; škoda mimo vozidla, "
                                              "obsah p14 nad rámec vozidel číselník neuvádí"),
    "skoda_mimo_vozidla": ("p14*100, p53", "škoda mimo vozidla; True = skoda_mimo_vozidla_kc > 0"),
}
ODVOZENE_VOZIDLA = {
    "id_vozidla": ("id_vozidla", "pořadové číslo vozidla v rámci nehody (v číselníku není, spolu s id_nehody tvoří klíč)"),
    "skoda_vozidla_kc": ("p53", "škoda na vozidle v Kč (p53 × 100; p53 je ve stokorunách)"),
}
# Doplňující poznámky k popiskům, které jsou domněnkou
POZNAMKY_POPISKU = {
    "p4a": "přiřazení kódů ke krajům NENÍ v číselníku PČR (kódy 01, 04, 07, 15 potvrdil autor, ostatní odvozeny "
           "z polohy nehod; ověřeno polygony okresů RÚIAN v kroku 08: 99,4-100 % nehod každého kódu leží v daném kraji)",
    "p57": "kód 2 = domněnka (pravděpodobně sloučené kódy 21/22)",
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
            # bližší definice připojíme v závorce (pokud už v závorce není)
            text = (c2 + (f" {c3}" if c3.startswith("(") else f" ({c3})" if c3 else "")).strip()
            if kod in hodnoty and hodnoty[kod] != text:
                text = hodnoty[kod] + " / " + text  # stejný kód, dva významy (p44: 18)
            hodnoty[kod] = text
    for _, r in df[df[8] != ""].iterrows():  # GPS souřadnice
        polozky[r[8]] = {"nazev": r[9], "hodnoty": {}}
    return polozky


def popisek_kodu(hodnota: str, slovnik: dict):
    """Popisek kódu; prázdná hodnota -> NA, neznámý kód -> 'mimo číselník (kód)'."""
    if hodnota == "":
        return pd.NA
    return slovnik.get(normalizuj(hodnota), f"mimo číselník ({hodnota})")


def slovnik_kodu(popisky: dict, vlastni: dict | None = None) -> dict:
    """{normalizovaný kód: popisek}; rozsah kódů '10-99' se rozbalí."""
    slovnik = {}
    for kod, text in popisky.items():
        m = re.fullmatch(r"(\d+)-(\d+)", kod)
        if m:
            slovnik.update({str(i): text for i in range(int(m[1]), int(m[2]) + 1)})
        else:
            slovnik[normalizuj(kod)] = text
    slovnik.update(vlastni or {})
    return slovnik


# ---------------------------------------------------------------- přejmenování + mapování
def prejmenuj(df, tabulka, kategorie, jen_kod, ostatni, odvozene, ciselnik, kraje=None):
    """Přidá popisky, přejmenuje sloupce (df.rename) a vrátí (df, řádky mapování názvů).

    Pořadí sloupců: <nazev>_kod je hned před popiskem <nazev>, odvozené sloupce jsou na konci.
    """
    radky = []  # (tabulka, novy_nazev, kod_pcr, role, popis)

    def vyznam(pcr):
        return ciselnik[pcr]["nazev"]

    # 1) popisky ke kategoriálním sloupcům (počítají se z původního kódu)
    popisky = {}
    for pcr, nazev in kategorie.items():
        hodnoty = kraje if pcr == "p4a" else ciselnik[pcr]["hodnoty"]
        assert hodnoty, f"{pcr}: v číselníku není seznam kódů"
        vlastni = {"2": "unaven, usnul / náhlá fyzická indispozice (pravděpodobně sloučené kódy 21/22)"} \
            if pcr == "p57" else None
        slovnik = slovnik_kodu(hodnoty, vlastni)
        popisky[nazev] = df[pcr].map(lambda h, s=slovnik: popisek_kodu(h, s))

    # 2) přejmenování (df.rename) kódových a ostatních sloupců
    prejmenovani = {pcr: nazev + "_kod" for pcr, nazev in kategorie.items()}
    prejmenovani.update(jen_kod)
    prejmenovani.update(ostatni)
    df = df.rename(columns=prejmenovani)

    # 3) popisky vložit hned za příslušný _kod sloupec
    for pcr, nazev in kategorie.items():
        df.insert(df.columns.get_loc(nazev + "_kod") + 1, nazev, popisky[nazev])

    # 4) mapování názvů (v pořadí sloupců výsledné tabulky)
    zpet = {nove: pcr for pcr, nove in prejmenovani.items()}
    nazvy_popisku = {n: pcr for pcr, n in kategorie.items()}
    for sl in df.columns:
        if sl in zpet:
            pcr = zpet[sl]
            role = "klíč" if sl == "id_nehody" else ("kód" if sl.endswith("_kod") else "hodnota")
            radky.append((tabulka, sl, pcr, role, vyznam(pcr)))
        elif sl in nazvy_popisku:
            pcr = nazvy_popisku[sl]
            poznamka = POZNAMKY_POPISKU.get(pcr)
            popis = f"popisek kódu {pcr} z číselníku ({vyznam(pcr)}); neznámý kód = 'mimo číselník (kód)'"
            radky.append((tabulka, sl, pcr, "popisek", popis + (f"; {poznamka}" if poznamka else "")))
        elif sl in odvozene:
            zdroj, popis = odvozene[sl]
            radky.append((tabulka, sl, zdroj, "odvozeno" if sl != "id_vozidla" else "klíč", popis))
        elif sl in ("d", "e"):
            radky.append((tabulka, sl, sl, "hodnota", vyznam(sl) + " (surová hodnota, převádí krok 05)"))
        else:
            raise AssertionError(f"sloupec {sl} nemá mapování")
    assert not [c for c in df.columns if re.fullmatch(r"p\d+[a-z]?\*?\d*", c)], "zůstal sloupec s kódem PČR"
    return df, radky


def zapis_parquet(df: pd.DataFrame, cesta: Path, radky: list) -> None:
    """Uloží parquet; ke každému sloupci přidá metadata 'description' a 'pcr_column' (původní kód PČR)."""
    meta = {nazev: (kod, popis) for (_, nazev, kod, _, popis) in radky}
    tabulka = pa.Table.from_pandas(df, preserve_index=False)
    pole = []
    for f in tabulka.schema:
        kod, popis = meta[f.name]
        pole.append(f.with_metadata({"description": f"{popis} (PČR: {kod})", "pcr_column": kod}))
    pq.write_table(tabulka.cast(pa.schema(pole, metadata=tabulka.schema.metadata)), cesta)


def zapis_sekci_mapovani(csv: Path, dokument: Path) -> None:
    """Přepíše v dokumentaci sekci 'Mapování názvů sloupců' podle column_map.csv."""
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
nehody = pd.read_parquet(INTERIM / "pcr_nehody.parquet")
vozidla = pd.read_parquet(INTERIM / "pcr_vozidla.parquet")
gps = pd.read_parquet(INTERIM / "pcr_gps.parquet")
nasledky = pd.read_parquet(INTERIM / "pcr_nasledky.parquet")
chodci = pd.read_parquet(INTERIM / "pcr_chodci.parquet")
vstup = {"nehody": len(nehody), "vozidla": len(vozidla), "nasledky": len(nasledky), "chodci": len(chodci),
         "gps": len(gps)}
ciselnik = nacti_ciselnik(CISELNIK)

# ---------------------------------------------------------------- vozidla
# p53 je ve stokorunách (číselník) -> × 100 = Kč; test proti p14 je v dokumentaci
vozidla["skoda_vozidla_kc"] = pd.to_numeric(vozidla["p53"], errors="raise") * 100
vozidla = vozidla.drop(columns=["p53", "p48b", "p55b", "p56"])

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

# ---------------------------------------------------------------- gps
gps = gps[["p1", "d", "e"]]  # h, i, j, k nejsou v číselníku

# ---------------------------------------------------------------- přejmenování, popisky, mapování
nehody, mapa_n = prejmenuj(nehody, "nehody", KATEGORIE_NEHODY, JEN_KOD_NEHODY, OSTATNI_NEHODY,
                           ODVOZENE_NEHODY, ciselnik, kraje=P4A_KRAJ)
vozidla, mapa_v = prejmenuj(vozidla, "vozidla", KATEGORIE_VOZIDLA, {}, OSTATNI_VOZIDLA,
                            ODVOZENE_VOZIDLA, ciselnik)
nasledky, mapa_o = prejmenuj(nasledky, "nasledky", KATEGORIE_NASLEDKY, {}, OSTATNI_NASLEDKY,
                             ODVOZENE_NASLEDKY, ciselnik)
chodci, mapa_c = prejmenuj(chodci, "chodci", KATEGORIE_CHODCI, {}, OSTATNI_CHODCI, {}, ciselnik)
gps, mapa_g = prejmenuj(gps, "gps", {}, {}, OSTATNI_GPS, {}, ciselnik)

# ---------------------------------------------------------------- uložení
zapis_parquet(nehody, INTERIM / "pcr_nehody_clean.parquet", mapa_n)
zapis_parquet(vozidla, INTERIM / "pcr_vozidla_clean.parquet", mapa_v)
zapis_parquet(nasledky, INTERIM / "pcr_nasledky_clean.parquet", mapa_o)
zapis_parquet(chodci, INTERIM / "pcr_chodci_clean.parquet", mapa_c)
zapis_parquet(gps, INTERIM / "pcr_gps_clean.parquet", mapa_g)

mapa = pd.DataFrame(mapa_n + mapa_v + mapa_o + mapa_c + mapa_g,
                    columns=["tabulka", "novy_nazev", "kod_pcr", "role", "popis"])
mapa.to_csv(MAPA_CSV, index=False, encoding="utf-8")
zapis_sekci_mapovani(MAPA_CSV, DOKUMENTACE)

# ---------------------------------------------------------------- kontrolní počty
print("=== Kontrolní počty ===")
for nazev, df in (("nehody", nehody), ("vozidla", vozidla), ("nasledky", nasledky), ("chodci", chodci), ("gps", gps)):
    print(f"{nazev:8} řádků na vstupu {vstup[nazev]:>7} -> na výstupu {len(df):>7} | sloupců {df.shape[1]}")
print("duplicitní id_nehody v nehody:", nehody["id_nehody"].duplicated().sum(),
      "| duplicitní (id_nehody, id_vozidla) ve vozidla:", vozidla.duplicated(["id_nehody", "id_vozidla"]).sum())
print("nehody bez vozidla:", len(set(nehody["id_nehody"]) - set(vozidla["id_nehody"])),
      "| vozidla bez nehody:", len(set(vozidla["id_nehody"]) - set(nehody["id_nehody"])),
      "| gps bez nehody:", len(set(gps["id_nehody"]) - set(nehody["id_nehody"])))
print("\ncas_kvalita:", nehody["cas_kvalita"].value_counts().to_dict())
print("hodina NA:", nehody["hodina"].isna().sum())
print(f"\nΣ skoda_kc = {nehody['skoda_kc'].sum():,} Kč (očekáváno 8 346 912 600 = 8 346,9 mil. Kč)")
assert nehody["skoda_kc"].sum() == 8_346_912_600, "součet škody nesedí s údajem PČR"
print(f"Σ skoda_vozidla_kc = {nehody['skoda_vozidla_kc'].sum():,} Kč")
print("nehod s p14 = 0 a škodou vozidel > 0:", int(nesoulad.sum()),
      "(skoda_kc NA)" if nesoulad.sum() > MAX_NESOULAD_P14 else "(ponecháno)")
print("záporný rozdíl (skoda_mimo_vozidla_kc = NA):", int((rozdil < 0).sum()))
print("skoda_mimo_vozidla:", {bool(k): int(v) for k, v in nehody["skoda_mimo_vozidla"].value_counts().items()})

print("\nKódy mimo číselník (sloupec: počet řádků, kódy):")
for tabulka, df, kategorie in (("nehody", nehody, KATEGORIE_NEHODY), ("vozidla", vozidla, KATEGORIE_VOZIDLA),
                               ("nasledky", nasledky, KATEGORIE_NASLEDKY), ("chodci", chodci, KATEGORIE_CHODCI)):
    for pcr, nazev in kategorie.items():
        mimo = df[nazev].dropna().loc[lambda x: x.str.startswith("mimo číselník")]
        if len(mimo):
            print(f"  {tabulka}.{nazev} ({pcr}): {len(mimo)} řádků", mimo.value_counts().to_dict())
print("p57 kód 2:", (vozidla["stav_ridice_kod"] == "2").sum(), "řádků ->",
      vozidla.loc[vozidla["stav_ridice_kod"] == "2", "stav_ridice"].iat[0])
print("p44 kód 18:", vozidla.loc[vozidla["druh_vozidla_kod"] == "18", "druh_vozidla"].iat[0])
print("popisky bez hodnoty (NA) u kategoriálních sloupců, kde kód je vyplněn:",
      {n: int((nehody[n + "_kod"].ne("") & nehody[n].isna()).sum()) for n in KATEGORIE_NEHODY.values()
       if (nehody[n + "_kod"].ne("") & nehody[n].isna()).any()} or "žádné")

print("\nPopisy sloupců v metadatech parquetu:")
for nazev in ("nehody", "vozidla", "nasledky", "chodci", "gps"):
    schema = pq.read_schema(INTERIM / f"pcr_{nazev}_clean.parquet")
    bez = [f.name for f in schema if not (f.metadata or {}).get(b"description")]
    print(f"{nazev:8} sloupců {len(schema)}, bez popisu {len(bez)}")
print(f"column_map.csv: {len(mapa)} řádků; sekce 'Mapování názvů sloupců' zapsána do {DOKUMENTACE}")

mimo_ciselnik = {}
for tab, df, kategorie in (("nehody", nehody, KATEGORIE_NEHODY), ("vozidla", vozidla, KATEGORIE_VOZIDLA),
                           ("nasledky", nasledky, KATEGORIE_NASLEDKY), ("chodci", chodci, KATEGORIE_CHODCI)):
    for pcr, nazev in kategorie.items():
        m = df[nazev].dropna().loc[lambda x: x.str.startswith("mimo číselník")]
        if len(m):
            mimo_ciselnik[f"{tab}.{nazev}"] = {"kod_pcr": pcr, "radku": len(m), "kody": m.value_counts().to_dict()}
uloz_kontroly("04_clean_pcr", {
    "tabulky": {nazev: {"vstup": vstup[nazev], "vystup": len(df), "sloupcu": df.shape[1]}
                for nazev, df in (("nehody", nehody), ("vozidla", vozidla), ("nasledky", nasledky),
                                  ("chodci", chodci), ("gps", gps))},
    "duplicitni_id_nehody": int(nehody["id_nehody"].duplicated().sum()),
    "duplicitni_vozidla": int(vozidla.duplicated(["id_nehody", "id_vozidla"]).sum()),
    "nehody_bez_vozidla": len(set(nehody["id_nehody"]) - set(vozidla["id_nehody"])),
    "cas_kvalita": nehody["cas_kvalita"].value_counts().to_dict(),
    "hodina_na": int(nehody["hodina"].isna().sum()),
    "soucet_skoda_kc": int(nehody["skoda_kc"].sum()),
    "soucet_skoda_vozidla_kc": int(nehody["skoda_vozidla_kc"].sum()),
    "nehod_p14_nula_a_skoda_vozidel": int(nesoulad.sum()),
    "zaporny_rozdil_skody": int((rozdil < 0).sum()),
    "skoda_mimo_vozidla": {str(bool(k)): int(v) for k, v in nehody["skoda_mimo_vozidla"].value_counts().items()},
    "kody_mimo_ciselnik": mimo_ciselnik,
    "radku_mapovani_nazvu": len(mapa),
})