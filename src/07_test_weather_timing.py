"""Krok 07: empirický test časování denních prvků ČHMÚ (posun dne D-1 / D / D+1).

Vstup:  data/interim/pcr_nehody_geo.parquet  (nehody, souřadnice v EPSG:5514, gps_ok)
        data/interim/chmi_stations.parquet, data/interim/chmi_daily.parquet  (krok 06)
Výstup: výpis, sekce "Rozhodnutí – časování počasí ČHMÚ" v docs/data_dictionary.md
        a data/interim/weather_timing_test.csv (tabulka výsledků testu; čte ji 07_join_weather.py).
        Nic se nespojuje, žádný datový soubor s nehodami nevzniká.
        Parametry časování (POSUN, ranní hranice) jsou v src/weather_params.py.

Princip testu: dokumentace ČHMÚ neuvádí, ke kterému dni patří hodnota prvku (SRA a SCE se měří v 06:00 UTC,
TMA/TMI ve 20:00 UTC, T a Fmax v 00:00 UTC). Pro každou nehodu (gps_ok) se vezme nejbližší stanice daného
prvku do 30 km (vzdálenost v EPSG:5514) a její hodnota s datem D-1, D a D+1 (D = datum nehody). Pak se
spočítá, jak dobře daná varianta odliší nehody, u kterých policie hlásí příslušné počasí (např. déšť,
p18 = 3 nebo 4), od nehod bez něj (např. p18 = 1 "neztížené"):
- podíl nehod s ukazatelem (např. SRA > 1 mm) v obou skupinách,
- AUC (pravděpodobnost, že náhodná nehoda z první skupiny má "víc počasí" než náhodná z druhé;
  0,5 = žádný rozdíl) a bodově-biseriální korelace.
Porovnání je vždy na stejném souboru nehod (taková, které mají hodnotu ve všech třech variantách).
Nejlepší varianta = nejvyšší AUC; pokud se první dvě liší o méně než 0,005, je výsledek označen jako nejednoznačný.

Spuštění z kořene repozitáře:  python src/07_test_weather_timing.py
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd
from pyproj import CRS, Transformer

from etl_checks import uloz_kontroly  # kontrolní čísla do data/interim/checks_07_test_weather_timing.json
from weather_params import MAX_VZDALENOST_KM, PROMENNE  # sdílené parametry (src/weather_params.py)

INTERIM = Path("data/interim")
DOKUMENTACE = Path("docs/data_dictionary.md")
MAX_VZDALENOST_M = MAX_VZDALENOST_KM * 1000  # nejbližší stanice musí být do 30 km
POSUNY = (-1, 0, 1)        # varianty: hodnota s datem D-1, D, D+1
MIN_ROZDIL_AUC = 0.005     # menší rozdíl mezi první a druhou variantou = nejednoznačné

# Testy: skupina "poz" (hlášené počasí) vs skupina "neg" (bez něj); sloupec a množina kódů z PČR.
# smer = +1: "víc počasí" = vyšší hodnota; smer = -1: "víc počasí" = nižší hodnota (mráz).
TESTY = [
    dict(nazev="SRA × déšť", prvek="SRA", smer=+1, prah=1.0, ukazatel="SRA > 1 mm",
         poz=("povetrnostni_podminky_kod", {3, 4}), neg=("povetrnostni_podminky_kod", {1}),
         skupiny="p18 = 3, 4 (déšť) vs p18 = 1 (neztížené)", hlavni=True, hodiny=True),
    dict(nazev="SCE × sněžení", prvek="SCE", smer=+1, prah=0.0, ukazatel="SCE > 0 cm",
         poz=("povetrnostni_podminky_kod", {5}), neg=("povetrnostni_podminky_kod", {1}),
         skupiny="p18 = 5 (sněžení) vs p18 = 1 (neztížené)", hlavni=True, hodiny=True),
    dict(nazev="SCE × sníh na vozovce", prvek="SCE", smer=+1, prah=0.0, ukazatel="SCE > 0 cm",
         poz=("stav_povrchu_kod", {5, 6, 8}), neg=("stav_povrchu_kod", {1, 2, 3}),
         skupiny="p16 = 5, 6, 8 (náledí/ujetý sníh, sněhová vrstva) vs p16 = 1, 2, 3 (suchý, mokrý)", hlavni=True),
    dict(nazev="TMI × náledí/námraza", prvek="TMI", smer=-1, prah=0.0, ukazatel="TMI < 0 °C",
         poz=("stav_povrchu_kod", {5, 6, 9}), neg=("stav_povrchu_kod", {1, 2, 3}),
         skupiny="p16 = 5, 6, 9 (náledí, ujetý sníh, námraza) vs p16 = 1, 2, 3 (suchý, mokrý)", hlavni=True),
    # doplňující testy pro prvky, které zadání nezmiňuje (aby se posun nemusel odhadovat)
    dict(nazev="T × náledí/námraza", prvek="T", smer=-1, prah=0.0, ukazatel="T < 0 °C",
         poz=("stav_povrchu_kod", {5, 6, 9}), neg=("stav_povrchu_kod", {1, 2, 3}),
         skupiny="p16 = 5, 6, 9 vs p16 = 1, 2, 3", hlavni=False),
    dict(nazev="TMA × náledí/námraza", prvek="TMA", smer=-1, prah=0.0, ukazatel="TMA < 0 °C",
         poz=("stav_povrchu_kod", {5, 6, 9}), neg=("stav_povrchu_kod", {1, 2, 3}),
         skupiny="p16 = 5, 6, 9 vs p16 = 1, 2, 3", hlavni=False),
    dict(nazev="Fmax × nárazový vítr", prvek="Fmax", smer=+1, prah=None, ukazatel="(jen AUC)",
         poz=("povetrnostni_podminky_kod", {7}), neg=("povetrnostni_podminky_kod", {1}),
         skupiny="p18 = 7 (nárazový vítr) vs p18 = 1 (neztížené)", hlavni=False),
]


def auc(skore: np.ndarray, poz: np.ndarray) -> float:
    """AUC přes pořadí (Mann-Whitney): pravděpodobnost, že skóre z 'poz' je vyšší než z 'neg' (remízy půl)."""
    poradi = pd.Series(skore).rank(method="average").to_numpy()
    n1, n0 = poz.sum(), (~poz).sum()
    return (poradi[poz].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def nejblizsi_stanice(xy_nehod: np.ndarray, xy_stanic: np.ndarray):
    """Pro každou nehodu index nejbližší stanice a vzdálenost v metrech (po dávkách, bez dalších knihoven)."""
    idx, vzd = np.empty(len(xy_nehod), dtype=int), np.empty(len(xy_nehod))
    for i in range(0, len(xy_nehod), 5000):
        d2 = ((xy_nehod[i:i + 5000, None, :] - xy_stanic[None, :, :]) ** 2).sum(axis=2)
        idx[i:i + 5000] = d2.argmin(axis=1)
        vzd[i:i + 5000] = np.sqrt(d2.min(axis=1))
    return idx, vzd


# ---------------------------------------------------------------- načtení
nehody = pd.read_parquet(INTERIM / "pcr_nehody_geo.parquet")
nehody = nehody[nehody["gps_ok"]].copy()
nehody["den"] = pd.to_datetime(nehody["datum"], format="%d.%m.%Y")
nehody["p18"] = pd.to_numeric(nehody["povetrnostni_podminky_kod"])
nehody["p16"] = pd.to_numeric(nehody["stav_povrchu_kod"])
stanice = pd.read_parquet(INTERIM / "chmi_stations.parquet")
denni = pd.read_parquet(INTERIM / "chmi_daily.parquet")

# souřadnice stanic do EPSG:5514 (stejné jako nehody: x = východ, y = sever)
prevod = Transformer.from_crs(CRS.from_epsg(4326), CRS.from_epsg(5514), always_xy=True)
x, y = prevod.transform(stanice["lon"].to_numpy(), stanice["lat"].to_numpy())
stanice["x"], stanice["y"] = x, y
xy_nehod = nehody[["sjtsk_vychod_m", "sjtsk_sever_m"]].astype(float).to_numpy()
print(f"Nehod s gps_ok: {len(nehody)} | stanic: {len(stanice)} | denních řádků: {len(denni)}")

# ---------------------------------------------------------------- testy
vysledky = []   # jeden řádek na (test, varianta)
pokryti = []    # pokrytí na test
hodinove = {}   # doplňující analýza podle hodiny nehody (jen testy s hodiny=True)
BLOKY_HODIN = [("0–5", 0, 5), ("6–11", 6, 11), ("12–17", 12, 17), ("18–23", 18, 23)]
HRANICE_ZKOUSENE = (6, 7, 8, 9)  # hranice hodiny, před kterou se použije o den dřívější hodnota
for t in TESTY:
    prvek = t["prvek"]
    st = stanice[stanice["station_id"].isin(denni.loc[denni["prvek"] == prvek, "station_id"])].reset_index(drop=True)
    idx, vzd = nejblizsi_stanice(xy_nehod, st[["x", "y"]].to_numpy())
    n = nehody.assign(stanice=st["station_id"].to_numpy()[idx], vzdalenost_m=vzd)
    hodnoty = denni[denni["prvek"] == prvek].set_index(["station_id", "datum"])["hodnota"]
    for posun in POSUNY:
        klic = pd.MultiIndex.from_arrays([n["stanice"], n["den"] + pd.Timedelta(days=posun)])
        n[f"v{posun}"] = hodnoty.reindex(klic).to_numpy()
    # skupiny a společný soubor nehod (hodnota ve všech třech variantách, stanice do 30 km)
    poz = n[t["poz"][0].replace("_kod", "").replace("povetrnostni_podminky", "p18").replace("stav_povrchu", "p16")].isin(t["poz"][1])
    neg = n[t["neg"][0].replace("_kod", "").replace("povetrnostni_podminky", "p18").replace("stav_povrchu", "p16")].isin(t["neg"][1])
    ve_skupine = poz | neg
    maji_hodnotu = n[[f"v{p}" for p in POSUNY]].notna().all(axis=1) & (n["vzdalenost_m"] <= MAX_VZDALENOST_M)
    pouzite = n[ve_skupine & maji_hodnotu]
    je_poz = poz[pouzite.index].to_numpy()
    pokryti.append(dict(test=t["nazev"], skupiny_nehod=int(ve_skupine.sum()), do_30km_s_hodnotou=len(pouzite),
                        poz=int(je_poz.sum()), neg=int((~je_poz).sum()),
                        medián_vzdalenosti_km=round(pouzite["vzdalenost_m"].median() / 1000, 1)))
    for posun in POSUNY:
        h = pouzite[f"v{posun}"].to_numpy()
        skore = t["smer"] * h
        if t["prah"] is None:
            podil_poz = podil_neg = np.nan
        else:
            ukaz = skore > t["smer"] * t["prah"]
            podil_poz, podil_neg = ukaz[je_poz].mean(), ukaz[~je_poz].mean()
        vysledky.append(dict(test=t["nazev"], prvek=prvek, posun=posun, podil_poz=podil_poz, podil_neg=podil_neg,
                             auc=auc(skore, je_poz), r=np.corrcoef(skore, je_poz.astype(float))[0, 1]))

    if t.get("hodiny"):
        # Doplňující analýza: je nejlepší varianta stejná pro nehody v noci/ráno a přes den?
        # Hodina nehody je lokální čas (hodina), DT ve zdroji je v UTC. Nehody s neznámým časem se vynechají.
        mh = pouzite["hodina"].notna().to_numpy()
        hod = pouzite["hodina"].astype("float64").to_numpy()[mh]
        poz_h = je_poz[mh]
        v = {p: pouzite[f"v{p}"].to_numpy()[mh] for p in POSUNY}
        bloky = []
        for nazev_bloku, od, do in BLOKY_HODIN:
            m = (hod >= od) & (hod <= do)
            bloky.append([nazev_bloku, int(m.sum()), int(poz_h[m].sum())]
                         + [auc(t["smer"] * v[p][m], poz_h[m]) for p in POSUNY])
        # pravidlo: před hranicí H použít o den dřívější hodnotu než v noci/ráno nejlepší celkový posun
        nej = max((r for r in vysledky if r["test"] == t["nazev"]), key=lambda r: r["auc"])["posun"]
        hranice = [("bez hranice (vždy D" + f"{nej:+d})", auc(t["smer"] * v[nej], poz_h))]
        for H in HRANICE_ZKOUSENE:
            hranice.append((f"před {H}:00 D{nej - 1:+d}, jinak D{nej:+d}",
                            auc(t["smer"] * np.where(hod < H, v[nej - 1], v[nej]), poz_h)))
        hodinove[t["nazev"]] = (pd.DataFrame(bloky, columns=["hodiny", "n", "n_poz", "AUC D-1", "AUC D", "AUC D+1"]),
                                pd.DataFrame(hranice, columns=["pravidlo", "AUC"]), int(mh.sum()))

vysl = pd.DataFrame(vysledky)
pok = pd.DataFrame(pokryti)
vysl.merge(pok[["test", "poz", "neg"]], on="test").to_csv(INTERIM / "weather_timing_test.csv", index=False)
pd.set_option("display.width", 220, "display.max_columns", None)
print("\n=== Pokrytí testů (nehody s gps_ok, stanice do 30 km, hodnota ve všech 3 variantách) ===")
print(pok.to_string(index=False))

# ---------------------------------------------------------------- vyhodnocení
doporuceni = {}
for t in TESTY:
    v = vysl[vysl["test"] == t["nazev"]].sort_values("auc", ascending=False)
    nejlepsi, druha = v.iloc[0], v.iloc[1]
    jednoznacne = (nejlepsi["auc"] - druha["auc"]) >= MIN_ROZDIL_AUC
    doporuceni[t["nazev"]] = (int(nejlepsi["posun"]), jednoznacne, nejlepsi["auc"], druha["auc"])
    print(f"\n--- {t['nazev']}  ({t['ukazatel']}; {t['skupiny']}) ---")
    print(vysl[vysl["test"] == t["nazev"]][["posun", "podil_poz", "podil_neg", "auc", "r"]]
          .round(3).rename(columns={"posun": "den (D+posun)", "podil_poz": "podíl poz.", "podil_neg": "podíl neg."})
          .to_string(index=False))
    print(f"nejlepší AUC: D{nejlepsi['posun']:+d} ({nejlepsi['auc']:.3f}), druhá {druha['auc']:.3f} -> "
          f"{'jednoznačné' if jednoznacne else 'NEJEDNOZNAČNÉ'}")
    if t["nazev"] in hodinove:
        bl, hr, n_h = hodinove[t["nazev"]]
        print(f"podle hodiny nehody (lokální čas; {n_h} nehod se známým časem):")
        print(bl.round(3).to_string(index=False)); print(hr.round(3).to_string(index=False))

print("\nNejlepší posun podle testu:", {t["nazev"]: f"D{doporuceni[t['nazev']][0]:+d}" for t in TESTY})

# ---------------------------------------------------------------- dokumentace
def f(x, pct=False):
    return "–" if pd.isna(x) else (f"{x * 100:.1f} %" if pct else f"{x:.3f}").replace(".", ",")


radky = ["## Rozhodnutí – časování počasí ČHMÚ", "",
         "Dokumentace ČHMÚ neuvádí, ke kterému dni patří hodnota denního prvku; časy v `DT` se liší "
         "(SRA, SCE 06:00 UTC; TMA, TMI 20:00 UTC; T, Fmax 00:00 UTC). Proto bylo časování ověřeno empiricky "
         "skriptem `src/07_test_weather_timing.py`:", "",
         f"- Každé nehodě s `gps_ok` je přiřazena nejbližší stanice daného prvku do 30 km (vzdálenost v EPSG:5514). "
         f"Použita je hodnota stanice s datem D-1, D a D+1 (D = datum nehody; 'D+1' = řádek `chmi_daily` s datem D+1).",
         "- Měří se, jak dobře varianta odliší nehody s hlášeným počasím (skupina 1) od nehod bez něj (skupina 2): "
         "podíl nehod s ukazatelem v obou skupinách, AUC (0,5 = žádný rozdíl, 1 = dokonalé rozlišení) "
         "a bodově-biseriální korelace *r*.",
         "- Všechny tři varianty se porovnávají na stejném souboru nehod (hodnota existuje ve všech třech). "
         "Nejlepší varianta má nejvyšší AUC; při rozdílu prvních dvou pod 0,005 je výsledek nejednoznačný.", ""]
for t in TESTY:
    v = vysl[vysl["test"] == t["nazev"]]
    p = pok[pok["test"] == t["nazev"]].iloc[0]
    radky += [f"### {t['nazev']}" + ("" if t["hlavni"] else " (doplňující test)"), "",
              f"Ukazatel: {t['ukazatel']}. Skupiny: {t['skupiny']}. Nehod ve skupinách: {p['poz']} + {p['neg']} "
              f"(z {p['skupiny_nehod']} nehod ve skupinách má {p['do_30km_s_hodnotou']} stanici do 30 km a hodnotu "
              f"ve všech třech variantách; medián vzdálenosti {str(p['medián_vzdalenosti_km']).replace('.', ',')} km).", "",
              "| Den hodnoty | Podíl s ukazatelem – skupina 1 | Podíl s ukazatelem – skupina 2 | AUC | r |",
              "|---|---|---|---|---|"]
    for r in v.itertuples():
        radky.append(f"| D{r.posun:+d} | {f(r.podil_poz, True)} | {f(r.podil_neg, True)} | {f(r.auc)} | {f(r.r)} |")
    nej = doporuceni[t["nazev"]]
    radky += ["", f"Nejlepší varianta: **D{nej[0]:+d}** (AUC {f(nej[2])}, druhá {f(nej[3])}) – "
              f"{'jednoznačné' if nej[1] else 'nejednoznačné'}.", ""]
    if t["nazev"] in hodinove:
        bl, hr, n_h = hodinove[t["nazev"]]
        radky += [f"Podle hodiny nehody (lokální čas; {n_h} nehod se známým časem; AUC jednotlivých variant):", "",
                  "| Hodiny | Nehod | z toho skupina 1 | AUC D-1 | AUC D | AUC D+1 |", "|---|---|---|---|---|---|"]
        radky += [f"| {r.hodiny} | {r.n} | {r.n_poz} | {f(r[4])} | {f(r[5])} | {f(r[6])} |" for r in bl.itertuples()]
        radky += ["", "Pravidlo „před hranicí o den dřívější hodnota“ (AUC celkem):", "",
                  "| Pravidlo | AUC |", "|---|---|"]
        radky += [f"| {r.pravidlo} | {f(r.AUC)} |" for r in hr.itertuples()] + [""]
radky += ["### Rozhodnutí o posunu dne", "",
          "Parametry (`PROMENNE` v `src/weather_params.py`): k nehodě ze dne D se přiřadí hodnota ČHMÚ s datem D + posun; "
          "u proměnné s ranní hranicí a nehody s hodinou (lokální čas) menší než hranice se posun sníží o 1. "
          "Nehody s neznámým časem (`hodina` = NA, 13 433) hranici nedostanou (platí základní posun).", "",
          "| Sloupec | Prvek | Posun | Ranní hranice | Podklad testu |", "|---|---|---|---|---|"]
for nazev, prvek, posun, hranice, popis in PROMENNE:
    podklad = "; ".join(f"{t['nazev']}: nejlepší D{doporuceni[t['nazev']][0]:+d}"
                        f"{'' if doporuceni[t['nazev']][1] else ' (nejednoznačné)'}"
                        f"{'' if t['hlavni'] else ' (doplňující test)'}" for t in TESTY if t["prvek"] == prvek)
    radky.append(f"| `{nazev}` | {prvek} | D{posun:+d} | {'před ' + str(hranice) + ':00 posun −1' if hranice else '–'} | {podklad} |")
radky += ["",
          "Závěry z testu:", "",
          "- **SRA:** očekávání, že nejlépe odliší varianta D+1, se nepotvrdilo. Nejlepší je D (AUC 0,830), D+1 je téměř "
          "bez účinku (0,575). Rozdělení podle hodiny ukazuje, že hodnota s datem D platí pro období od rána dne D "
          "do rána dne D+1: u nehod po 8. hodině vychází nejlépe D, u nehod v noci a brzy ráno D-1. To odpovídá měření "
          "v 06:00 UTC (7:00 v zimě, 8:00 v létě). Hodnota je tedy úhrn za den D, ale nese datum začátku intervalu, "
          "ne jeho konce (to je výklad z dat, dokumentace ČHMÚ to neuvádí).",
          "- **SCE:** stav sněhové pokrývky při ranním měření. Nejlépe odliší D+1 (ranní měření po nehodě; AUC 0,905 "
          "u sněžení, 0,830 u sněhu na vozovce), D je horší (0,816, 0,800). U nehod 0–5 hodin je naopak lepší D "
          "(měření ráno téhož dne je už po nehodě). Pro sníh se ukládají dvě proměnné: `snih_cm` (D+1, pro popisnou analýzu) "
          "a `snih_rano_cm` (D, před 8:00 D-1; poslední ranní měření před nehodou, bez informace z budoucnosti, pro predikci). "
          "Hranice podle hodiny u D+1 by zlepšila AUC jen o 0,005, proto se u `snih_cm` nezavádí.",
          "- **TMI, TMA, T:** nejlepší je D, ale rozdíly mezi variantami jsou malé (AUC 0,89–0,93), protože "
          "teplota v sousedních dnech silně koreluje; test tedy potvrzuje D, nerozlišuje ho ostře od D-1 a D+1.",
          "- **Fmax (slabě ověřený):** nejlepší je D (AUC 0,929), ale skupina nárazového větru má jen 70 nehod, závěr je jen orientační.",
          "- Hodnoty D+1 u SCE a D-1 u nočních SRA používají měření po nehodě, resp. z období před ní; při využití "
          "pro predikci (ne pro popis) je nutné s tím počítat.",
          "- Nic se zatím nespojuje: výsledek je jen doporučení pro krok spojení nehod s počasím.", ""]

puvodni = DOKUMENTACE.read_text(encoding="utf-8")
puvodni = re.sub(r"\n## Rozhodnutí – časování počasí ČHMÚ.*?(?=\n## |\Z)", "", puvodni, flags=re.S).rstrip()
pozice = puvodni.find("\n## Mapování názvů sloupců")  # sekci vložíme před mapování, ať zůstane na konci
sekce = "\n".join(radky).rstrip() + "\n"
# mezi sekcemi vždy jeden prázdný řádek (bez rstrip by se při každém běhu přidal další)
nova = (puvodni[:pozice].rstrip() + "\n\n" + sekce + puvodni[pozice:] if pozice >= 0
        else puvodni.rstrip() + "\n\n" + sekce)
DOKUMENTACE.write_text(nova.rstrip() + "\n", encoding="utf-8")
print(f"\nSekce zapsána do {DOKUMENTACE}")

uloz_kontroly("07_test_weather_timing", {
    "max_vzdalenost_km": MAX_VZDALENOST_KM,
    "vysledky": vysl.merge(pok[["test", "poz", "neg"]], on="test"),
    "pokryti": pok,
    "nejlepsi_posun": {t["nazev"]: {"posun": doporuceni[t["nazev"]][0], "jednoznacne": bool(doporuceni[t["nazev"]][1]),
                                    "auc": doporuceni[t["nazev"]][2], "auc_druha": doporuceni[t["nazev"]][3],
                                    "hlavni_test": t["hlavni"]} for t in TESTY},
    "podle_hodiny": {nazev: {"nehod_se_zname_hodinou": n_h, "bloky": bl, "pravidla": hr}
                     for nazev, (bl, hr, n_h) in hodinove.items()},
})