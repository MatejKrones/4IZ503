"""Krok 02: průzkum dat Policie ČR a vygenerování datového slovníku.

Vstup:  data/raw/pcr/data2025/*.xls  (ve skutečnosti HTML tabulky)
        data/raw/pcr/Položky_formuláře_WEB_aktualizace.xlsx  (číselník)
Výstup: docs/data_dictionary.md

Co skript dělá (nic neukládá do data/, jen čte):
- přečte všechny tabulky PČR a zjistí kódování a počet řádků/sloupců,
- naparsuje číselník (položka -> podpoložky -> kódy hodnot),
- pro každý sloupec zapíše: kód, význam z číselníku, typ, počet unikátních hodnot,
  % prázdných hodnot a kolik hodnot v datech není v číselníku,
- empiricky ověří vazby mezi tabulkami (klíče, kardinality, nespárované řádky),
- vše zapíše do docs/data_dictionary.md a na konci vypíše kontrolní počty.

Typ sloupce se NEODHADUJE z dat: ID, datum, čas a spojité sloupce jsou vypsány ručně
ve slovníku TYPY níže (podle popisu v číselníku). Ostatní sloupce jsou "kategoriální",
pokud mají v číselníku seznam kódů, jinak "neurčeno".

Spuštění z kořene repozitáře:  python src/02_explore_pcr.py
"""
import re
from pathlib import Path

import pandas as pd

DATA = Path("data/raw/pcr/data2025")
CISELNIK = Path("data/raw/pcr/Položky_formuláře_WEB_aktualizace.xlsx")
VYSTUP = Path("docs/data_dictionary.md")

TABULKY = {  # soubor -> (zkrácený název, popis)
    "Inehody": ("nehody", "jedna řádka = jedna dopravní nehoda"),
    "IVozidla": ("vozidla", "jedna řádka = jedno vozidlo zúčastněné na nehodě"),
    "Inasledky": ("nasledky", "jedna řádka = jedna osoba ve vozidle (následky ve vozidle)"),
    "Ichodci": ("chodci", "jedna řádka = jeden chodec (následky na chodcích)"),
    "IntGPS": ("gps", "jedna řádka = souřadnice a místopis jedné nehody"),
}

# Ruční určení typu tam, kde ho nelze poznat z číselníku (důvod je v poznámce).
TYPY = {
    "p1": ("ID", "identifikační číslo nehody"),
    "id_vozidla": ("ID", "pořadové číslo vozidla v rámci nehody"),
    "p2a": ("datum", "formát dd.mm.rrrr"),
    "p2b": ("čas", "text HHMM; význam případných hodnot pro 'neznámo' není v číselníku"),
    "p4a": ("kategoriální", "kód kraje; číselník krajů není v XLSX"),
    "p4b": ("kategoriální", "kód okresu; číselník okresů není v XLSX"),
    "p4c": ("kategoriální", "kód útvaru; číselník útvarů není v XLSX"),
    "p13a": ("spojitý (počet)", "počet usmrcených osob"),
    "p13b": ("spojitý (počet)", "počet těžce zraněných osob"),
    "p13c": ("spojitý (počet)", "počet lehce zraněných osob"),
    "p14*100": ("spojitý", "hmotná škoda v Kč; v názvu sloupce je '*100', jednotku je nutné ověřit"),
    "p34": ("spojitý (počet)", "počet zúčastněných vozidel"),
    "p37": ("kategoriální", "číslo pozemní komunikace (kód, ne číslo k počítání)"),
    "p45b": ("spojitý", "údaj závisí na druhu vozidla (objem, hmotnost, obsaditelnost)"),
    "p47": ("spojitý", "poslední dvojčíslí roku výroby, 'XX' = nezjištěno"),
    "p53": ("spojitý", "škoda na vozidle ve stokorunách"),
    "p33d": ("spojitý", "věk chodce"),
    "p59d": ("spojitý", "věk osoby"),
    "p33e": ("kategoriální", "státní příslušnost; číselník států není v XLSX"),
    "p59e": ("kategoriální", "státní příslušnost; číselník států není v XLSX"),
    "d": ("spojitý", "souřadnice X (podle číselníku); souřadnicový systém nutno ověřit"),
    "e": ("spojitý", "souřadnice Y (podle číselníku); souřadnicový systém nutno ověřit"),
}


# ---------------------------------------------------------------- načtení tabulek
def nacti_html_tabulku(cesta: Path):
    """Vrátí (DataFrame s textovými sloupci, kódování, počet buněk navíc oproti hlavičce)."""
    syrova = cesta.read_bytes()
    try:
        text, kodovani = syrova.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        text, kodovani = syrova.decode("cp1250"), "cp1250"
    radky = re.findall(r"<TR>(.*?)</TR>", text, flags=re.S | re.I)
    hlavicka = re.findall(r"<TH>(.*?)</TH>", radky[0], flags=re.S | re.I)
    data = [re.findall(r"<TD>(.*?)</TD>", r, flags=re.S | re.I) for r in radky[1:]]
    navic = {len(r) - len(hlavicka) for r in data}  # kolik buněk navíc mají řádky
    data = [[b.strip() for b in r[: len(hlavicka)]] for r in data]
    return pd.DataFrame(data, columns=hlavicka), kodovani, navic


# ---------------------------------------------------------------- číselník
DUPLICITNI_KODY = []  # kódy, které jsou v číselníku uvedeny víckrát


def nacti_ciselnik(cesta: Path) -> dict:
    """Naparsuje číselník do slovníku: kód položky -> {nazev, popis, hodnoty}.

    Struktura listu: sloupec 0 = číslo položky ve formuláři (jen u hlavní položky),
    sloupec 1 = kód položky/podpoložky (p13a) nebo kód hodnoty (1, 2, 11-18),
    sloupec 2 = význam, sloupec 3 = bližší definice, sloupce 7-9 = poznámka o GPS.
    """
    df = pd.read_excel(cesta, header=None, dtype=str).fillna("")
    df = df.apply(lambda s: s.str.strip())
    polozky, klic = {}, None
    for _, r in df.iloc[1:].iterrows():
        c0, c1, c2, c3 = r[0], r[1], r[2], r[3]
        if c0 != "" or re.fullmatch(r"p\d+[a-z]?", c1):
            # hlavní položka (c0 vyplněno) nebo podpoložka (p13a, p2b, ...)
            klic = c1
            polozky[klic] = {"nazev": c2, "popis": c3, "hodnoty": {}}
        elif c1 != "" and klic:
            # řádek s kódem hodnoty
            kod = c1[:-2] if c1.endswith(".0") else c1
            vyznam = (c2 + (f" ({c3})" if c3 else "")).strip()
            stary = polozky[klic]["hodnoty"].get(kod)
            if stary is not None and stary != vyznam:
                # stejný kód má dva RŮZNÉ významy -> sloučíme a zapamatujeme
                DUPLICITNI_KODY.append(f"{klic}: kód {kod} ({stary} / {vyznam})")
                vyznam = stary + " / " + vyznam
            polozky[klic]["hodnoty"][kod] = vyznam
        elif klic and (c2 or c3):
            # volný popisný řádek bez kódu
            polozky[klic]["popis"] = (polozky[klic]["popis"] + " " + c2 + " " + c3).strip()
    # GPS: sloupce 7-9 říkají, které sloupce v IntGPS jsou souřadnice
    for _, r in df[df[8] != ""].iterrows():
        polozky[r[8]] = {"nazev": r[9], "popis": "GPS", "hodnoty": {}}
    return polozky


def rozbal_kody(kody) -> set:
    """Kódy z číselníku -> množina normalizovaných kódů; rozsah '11-18' se rozbalí."""
    mnozina = set()
    for k in kody:
        m = re.fullmatch(r"(\d+)-(\d+)", k)
        if m:
            mnozina.update(str(i) for i in range(int(m[1]), int(m[2]) + 1))
        else:
            mnozina.add(normalizuj(k))
    return mnozina


def normalizuj(hodnota: str) -> str:
    """'01' a '1' považujeme za stejný kód."""
    return str(int(hodnota)) if hodnota.isdigit() else hodnota


def najdi_polozku(sloupec: str, ciselnik: dict):
    """Najde položku číselníku pro sloupec (p14*100 -> p14)."""
    return ciselnik.get(sloupec) or ciselnik.get(sloupec.split("*")[0])


# ---------------------------------------------------------------- slovník sloupců
def radek_sloupce(df: pd.DataFrame, sloupec: str, ciselnik: dict) -> str:
    s = df[sloupec]
    prazdne = (s.str.strip() == "").mean() * 100
    polozka = najdi_polozku(sloupec, ciselnik)
    vyznam = polozka["nazev"] if polozka else "— (není v číselníku)"
    kody = polozka["hodnoty"] if polozka else {}

    if sloupec in TYPY:
        typ, pozn = TYPY[sloupec]
    elif kody:
        typ, pozn = "kategoriální", ""
    else:
        typ, pozn = "neurčeno", "v číselníku není seznam kódů"

    # kolik hodnot v datech není v číselníku (jen u kategoriálních s úplným seznamem kódů)
    if typ == "kategoriální" and kody:
        znamy = rozbal_kody(kody)
        neznama = s[(s != "") & ~s.map(normalizuj).isin(znamy)]
        if len(neznama):
            ukazka = ", ".join(neznama.value_counts().head(5).index)
            pozn += f" Mimo číselník: {len(neznama)} řádků, např. {ukazka}."
    if kody and len(kody) <= 8:
        pozn += " Kódy: " + "; ".join(f"{k}={v}" for k, v in kody.items()) + "."
    elif kody:
        pozn += f" Kódů v číselníku: {len(kody)}."
    return (f"| `{sloupec}` | {vyznam} | {typ} | {s.nunique()} | {prazdne:.1f} | "
            f"{pozn.strip().replace('|', '/')} |")


# ---------------------------------------------------------------- hlavní běh
ciselnik = nacti_ciselnik(CISELNIK)
tab, info = {}, {}
for soubor, (nazev, _) in TABULKY.items():
    tab[nazev], kodovani, navic = nacti_html_tabulku(DATA / f"{soubor}.xls")
    info[nazev] = (soubor, kodovani, navic)

n, v, nas, ch, g = (tab[k] for k in ("nehody", "vozidla", "nasledky", "chodci", "gps"))
radky = ["# Datový slovník – data Policie ČR 2025", "",
         "Vygenerováno skriptem `src/02_explore_pcr.py`. Nic zde není odhadnuto z dat bez označení: "
         "význam sloupců je z číselníku *Položky formuláře*, typ je buď z popisu v číselníku, "
         "nebo podle toho, zda číselník obsahuje seznam kódů.", "",
         "## Obsah archivu a formát", "",
         "Archiv `data2025` obsahuje 5 souborů s příponou `.xls`, ve skutečnosti jde o **HTML tabulky** "
         "(`<TR>`, `<TH>`, `<TD>`), nikoli o Excel ani CSV. Oddělovač tedy neexistuje; "
         "hodnoty jsou v buňkách `<TD>`. Každý řádek má o jednu prázdnou buňku navíc oproti hlavičce.", "",
         "| Soubor | Tabulka | Kódování | Řádků | Sloupců | Buněk navíc/řádek | Popis |",
         "|---|---|---|---|---|---|---|"]
for soubor, (nazev, popis) in TABULKY.items():
    _, kodovani, navic = info[nazev]
    radky.append(f"| {soubor}.xls | {nazev} | {kodovani} | {len(tab[nazev])} | "
                 f"{tab[nazev].shape[1]} | {sorted(navic)} | {popis} |")

# ---- vazby (empiricky)
p1_delky = sorted(int(x) for x in n["p1"].str.len().unique())
dup_n = n["p1"].duplicated().sum()
dup_g = g["p1"].duplicated().sum()
dup_v = v.duplicated(["p1", "id_vozidla"]).sum()
voz_na_nehodu = v.groupby("p1").size()
os_na_voz = nas.groupby(["p1", "id_vozidla"]).size()
ch_na_nehodu = ch.groupby("p1").size()
pary_voz = set(zip(v["p1"], v["id_vozidla"]))
nas_bez_voz = sum(1 for p in zip(nas["p1"], nas["id_vozidla"]) if p not in pary_voz)
n_p34 = pd.to_numeric(n.set_index("p1")["p34"], errors="coerce")
shoda_p34 = (voz_na_nehodu.reindex(n_p34.index).fillna(0) == n_p34).mean() * 100
usmrceno_n = pd.to_numeric(n["p13a"]).sum()
usmrceno_os = (nas["p59g"] == "1").sum() + (ch["p33g"] == "1").sum()
tezce_n = pd.to_numeric(n["p13b"]).sum()
tezce_os = (nas["p59g"] == "2").sum() + (ch["p33g"] == "2").sum()

hod = pd.to_numeric(n["p2b"].str[:2], errors="coerce")
minuty = pd.to_numeric(n["p2b"].str[2:], errors="coerce")
spatny_cas = n[(hod > 23) | (minuty > 59)]
radky += ["", "## Nesrovnalosti mezi číselníkem a daty (k ověření, zatím neřešeno)", "",
          f"- `p2b` (čas, 4 znaky HHMM): {len(spatny_cas)} řádků má hodinu > 23 nebo minutu > 59 "
          f"(např. {', '.join(spatny_cas['p2b'].value_counts().head(5).index)}). "
          "Číselník jejich význam neuvádí – nehádat, ověřit.",
          "- Kódy uvedené v číselníku víckrát (sloučeny do jednoho záznamu): "
          + (", ".join(DUPLICITNI_KODY) if DUPLICITNI_KODY else "žádné") + ".",
          "- Kódy, které se vyskytují v datech, ale nejsou v číselníku, jsou uvedeny "
          "v poznámce u příslušného sloupce („Mimo číselník“).",
          "- Souřadnice `d`, `e` jsou záporná celá čísla; souřadnicový systém není v číselníku uveden.",
          "- Sloupce `h`, `i`, `j`, `k` (GPS) a `p38`, `p48b`, `p55b`, `p56` nejsou v číselníku popsány.", "",
          "## Vazby mezi tabulkami", "",
          "Klíčem nehody je sloupec **`p1`** (identifikační číslo, text o "
          f"{p1_delky[0]} znaků). Všechny tabulky se napojují na `nehody.p1`.", "",
          "| Vazba | Kardinalita (ověřeno v datech) | Nespárované |", "|---|---|---|",
          f"| nehody — gps (`p1`) | 1:1 (duplicit `p1`: nehody {dup_n}, gps {dup_g}) | "
          f"nehody bez gps: {len(set(n.p1) - set(g.p1))}; gps bez nehody: {len(set(g.p1) - set(n.p1))} |",
          f"| nehody — vozidla (`p1`) | 1:n, vozidel na nehodu min {voz_na_nehodu.min()}, "
          f"max {voz_na_nehodu.max()}, průměr {voz_na_nehodu.mean():.2f} | "
          f"nehody bez vozidla: {len(set(n.p1) - set(v.p1))}; vozidla bez nehody: {len(set(v.p1) - set(n.p1))} |",
          f"| vozidla: klíč (`p1`, `id_vozidla`) | unikátní (duplicit: {dup_v}) | — |",
          f"| vozidla — nasledky (`p1`, `id_vozidla`) | 1:n, osob na vozidlo min {os_na_voz.min()}, "
          f"max {os_na_voz.max()}, průměr {os_na_voz.mean():.2f}; osoby nemají vlastní ID | "
          f"následky bez vozidla: {nas_bez_voz}; vozidla bez následků: {len(pary_voz - set(os_na_voz.index))} |",
          f"| nehody — chodci (`p1`) | 1:n, chodců na nehodu max {ch_na_nehodu.max()}; "
          f"chodci nemají vlastní ID | chodci bez nehody: {len(set(ch.p1) - set(n.p1))}; "
          f"nehody s chodcem: {ch.p1.nunique()} |", "",
          "Kontroly konzistence:", "",
          f"- Počet vozidel v tabulce `vozidla` odpovídá `nehody.p34` u {shoda_p34:.1f} % nehod.",
          f"- Usmrceno: součet `p13a` = {usmrceno_n}; osoby s kódem 1 v `p59g` + `p33g` = {usmrceno_os}.",
          f"- Těžce zraněno: součet `p13b` = {tezce_n}; osoby s kódem 2 v `p59g` + `p33g` = {tezce_os}.",
          "- Součty " + ("se shodují." if (usmrceno_n, tezce_n) == (usmrceno_os, tezce_os) else
                         "se NESHODUJÍ (číselník uvádí u `p13` „stav do 24 hod.“) – rozdíl je nutné vysvětlit.")
          + " Počty osob v `nehody` (`p13`) tedy " +
          ("lze" if (usmrceno_n, tezce_n) == (usmrceno_os, tezce_os) else "nelze") + " odvodit z tabulek osob.",
          f"- Zcela shodných řádků: nasledky {nas.duplicated().sum()}, chodci {ch.duplicated().sum()} "
          "(u tabulek bez ID osoby nejde jednoznačně říct, zda jde o duplicitu, nebo o dvě osoby se stejnými údaji).",
          "", "## Jak je v číselníku zapsán význam kódů", "",
          "List `POLOŽKY`: sloupec 0 = číslo položky ve formuláři, sloupec 1 = kód položky (`p13`), "
          "podpoložky (`p13a`) nebo kód hodnoty (`1`, `2`; někdy rozsah `11-18`), sloupec 2 = význam, "
          "sloupec 3 = bližší definice. Hodnoty v datech jsou textové a občas zleva doplněné nulou "
          "(`01`), proto se při porovnání s číselníkem `01` a `1` berou jako stejný kód. "
          f"Naparsováno {len(ciselnik)} položek/podpoložek.", ""]

# ---- slovník sloupců po tabulkách
for soubor, (nazev, popis) in TABULKY.items():
    df = tab[nazev]
    radky += [f"## Tabulka `{nazev}` ({soubor}.xls)", "",
              f"{popis}. Řádků: {len(df)}, sloupců: {df.shape[1]}.", "",
              "| Sloupec | Význam (číselník) | Typ | Unikátních | % prázdných | Poznámka |",
              "|---|---|---|---|---|---|"]
    radky += [radek_sloupce(df, c, ciselnik) for c in df.columns]
    radky.append("")

VYSTUP.parent.mkdir(exist_ok=True)
# ruční sekci "Rozhodnutí o čištění" (na konci dokumentu) při přegenerování zachováme
puvodni = VYSTUP.read_text(encoding="utf-8") if VYSTUP.exists() else ""
poz = puvodni.find("## Rozhodnutí o čištění")
rozhodnuti = ("\n\n" + puvodni[poz:]) if poz >= 0 else ""
VYSTUP.write_text("\n".join(radky).rstrip() + rozhodnuti, encoding="utf-8")

# ---------------- kontrolní počty ----------------
print("=== Kontrolní počty ===")
for nazev, df in tab.items():
    print(f"{nazev:9} řádků {len(df):>7} | sloupců {df.shape[1]:>2} | kódování {info[nazev][1]}")
print(f"Položek v číselníku: {len(ciselnik)}; duplicitní kódy: {DUPLICITNI_KODY}")
print(f"Řádků p2b s hodinou > 23 nebo minutou > 59: {len(spatny_cas)}")
print(f"Duplicity p1: nehody {dup_n}, gps {dup_g}; duplicity (p1,id_vozidla): {dup_v}")
print(f"Nespárované: nasledky bez vozidla {nas_bez_voz}, chodci bez nehody {len(set(ch.p1) - set(n.p1))}")
print(f"Zapsáno: {VYSTUP}")
