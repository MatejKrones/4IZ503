"""Krok 07: přiřazení počasí ČHMÚ k nehodám (nejbližší stanice s hodnotou pro příslušný den).

Vstup:  data/interim/pcr_nehody_geo.parquet        (krok 05)
        data/interim/chmi_stations.parquet, data/interim/chmi_daily.parquet   (krok 06)
        data/interim/weather_timing_test.csv       (výsledky testu časování, krok 07_test_weather_timing.py)
        src/weather_params.py                      (posuny dnů, ranní hranice, maximální vzdálenost)
Výstup: data/interim/nehody_pocasi.parquet   (1 řádek = 1 nehoda; id_nehody + pro každou proměnnou
                                              hodnotu, <název>_stanice a <název>_km)
        docs/etl_report_weather.md           (parametry, kontroly, AUC z testu časování)

Co skript dělá:
- pro každou proměnnou z weather_params.PROMENNE (teplota_prum, teplota_min, teplota_max, srazky_mm, snih_cm,
  snih_rano_cm, vitr_max) určí pro každou nehodu den hodnoty D + posun (u nehod s hodinou před ranní hranicí
  o den méně; nehody s neznámým časem hranici nedostanou),
- z nich vezme nejbližší stanici daného prvku, která má pro tento den hodnotu, ale nejvýše MAX_VZDALENOST_KM
  daleko; vzdálenost se počítá v EPSG:5514 (metry, souřadnice nehod ze sloupců sjtsk_*),
- nehody s gps_ok = False (nulové souřadnice) a nehody bez stanice do limitu mají hodnotu NA,
- výstup má stejný počet řádků jako nehody (žádná duplikace), proto jde připojit přes id_nehody.

Spuštění z kořene repozitáře:  python src/07_join_weather.py
(nejdřív musí proběhnout 06_load_chmi.py, 05_coordinates.py a 07_test_weather_timing.py)
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from pyproj import CRS, Transformer

from etl_checks import uloz_kontroly  # kontrolní čísla do data/interim/checks_07_join_weather.json
from weather_params import MAX_VZDALENOST_KM, PROMENNE  # sdílené parametry (src/weather_params.py)

INTERIM = Path("data/interim")
REPORT = Path("docs/etl_report_weather.md")


def auc(skore: np.ndarray, poz: np.ndarray) -> float:
    """AUC přes pořadí (Mann-Whitney): pravděpodobnost, že skóre z 'poz' je vyšší než z 'neg' (remízy půl)."""
    poradi = pd.Series(skore).rank(method="average").to_numpy()
    n1, n0 = poz.sum(), (~poz).sum()
    return (poradi[poz].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


# ---------------------------------------------------------------- načtení
nehody = pd.read_parquet(INTERIM / "pcr_nehody_geo.parquet",
                         columns=["id_nehody", "datum", "hodina", "gps_ok", "sjtsk_vychod_m", "sjtsk_sever_m",
                                  "povetrnostni_podminky_kod", "stav_povrchu_kod"])
stanice = pd.read_parquet(INTERIM / "chmi_stations.parquet")
denni = pd.read_parquet(INTERIM / "chmi_daily.parquet")
n = len(nehody)
assert nehody["id_nehody"].is_unique

prevod = Transformer.from_crs(CRS.from_epsg(4326), CRS.from_epsg(5514), always_xy=True)
stanice["x"], stanice["y"] = prevod.transform(stanice["lon"].to_numpy(), stanice["lat"].to_numpy())

den = pd.to_datetime(nehody["datum"], format="%d.%m.%Y")
ok = nehody["gps_ok"].to_numpy()
xy = nehody[["sjtsk_vychod_m", "sjtsk_sever_m"]].astype(float).to_numpy()
hodina = nehody["hodina"].astype("float64").to_numpy()  # NaN = neznámý čas

# ---------------------------------------------------------------- spojení po proměnných
vystup = pd.DataFrame({"id_nehody": nehody["id_nehody"].to_numpy()})
popisy = {"id_nehody": "identifikační číslo nehody (klíč pro spojení s tabulkou nehod)"}
pouzite_posuny = {}
for nazev, prvek, posun, hranice, popis in PROMENNE:
    # posun dne pro každou nehodu: základní, u nehod před ranní hranicí o 1 menší
    posun_nehody = np.full(n, posun)
    if hranice is not None:
        posun_nehody = posun_nehody - (hodina < hranice).astype(int)  # NaN < hranice je False
    cil = den + pd.to_timedelta(posun_nehody, unit="D")
    pouzite_posuny[nazev] = pd.Series(posun_nehody).value_counts().sort_index().to_dict()

    # hodnoty prvku po dnech (jen řádky s hodnotou) a souřadnice jejich stanic
    h = denni[(denni["prvek"] == prvek) & denni["hodnota"].notna()].merge(
        stanice[["station_id", "x", "y"]], on="station_id", how="inner")
    po_dnech = {d: g for d, g in h.groupby("datum")}

    hodnota = np.full(n, np.nan)
    stanice_id = np.full(n, None, dtype=object)
    km = np.full(n, np.nan)
    for datum_hodnoty, radky in pd.Series(np.arange(n)[ok]).groupby(cil.to_numpy()[ok]):
        g = po_dnech.get(pd.Timestamp(datum_hodnoty))
        if g is None:
            continue  # pro tento den nemá hodnotu žádná stanice
        idx = radky.to_numpy()
        d2 = ((xy[idx, None, :] - g[["x", "y"]].to_numpy()[None, :, :]) ** 2).sum(axis=2)
        nejblizsi = d2.argmin(axis=1)
        vzdalenost_km = np.sqrt(d2.min(axis=1)) / 1000
        blizko = vzdalenost_km <= MAX_VZDALENOST_KM
        hodnota[idx[blizko]] = g["hodnota"].to_numpy()[nejblizsi[blizko]]
        stanice_id[idx[blizko]] = g["station_id"].to_numpy()[nejblizsi[blizko]]
        km[idx[blizko]] = vzdalenost_km[blizko]
    vystup[nazev], vystup[f"{nazev}_stanice"], vystup[f"{nazev}_km"] = hodnota, stanice_id, km
    popisy[nazev] = f"{popis} (ČHMÚ {prvek})"
    popisy[f"{nazev}_stanice"] = f"id stanice ČHMÚ (station_id), ze které pochází hodnota {nazev}"
    popisy[f"{nazev}_km"] = f"vzdálenost nehody od stanice u {nazev} v km (EPSG:5514)"

# ---------------------------------------------------------------- uložení
tabulka = pa.Table.from_pandas(vystup, preserve_index=False)
pole = [f.with_metadata({"description": popisy[f.name]}) for f in tabulka.schema]
pq.write_table(tabulka.cast(pa.schema(pole, metadata=tabulka.schema.metadata)), INTERIM / "nehody_pocasi.parquet")

# ---------------------------------------------------------------- kontroly
print("=== Kontrolní počty ===")
print(f"nehody (řádky vstupu): {n} -> nehody_pocasi: {len(vystup)} | duplicitní id_nehody: "
      f"{vystup['id_nehody'].duplicated().sum()} | gps_ok True: {int(ok.sum())}, False: {int((~ok).sum())}")
kontroly = []
for nazev, prvek, posun, hranice, popis in PROMENNE:
    ma = vystup[nazev].notna()
    kmv = vystup.loc[ma, f"{nazev}_km"]
    kontroly.append(dict(sloupec=nazev, prvek=prvek, s_hodnotou=int(ma.sum()), pct_vsech=ma.mean() * 100,
                         pct_gps_ok=ma[ok].mean() * 100, median_km=kmv.median(), p95_km=kmv.quantile(0.95),
                         max_km=kmv.max(), stanic=vystup.loc[ma, f"{nazev}_stanice"].nunique(),
                         min=vystup.loc[ma, nazev].min(), max=vystup.loc[ma, nazev].max()))
kontroly = pd.DataFrame(kontroly)
pd.set_option("display.width", 220, "display.max_columns", None)
print(kontroly.round(2).to_string(index=False))
assert len(vystup) == n and vystup["id_nehody"].is_unique
assert (vystup[[f"{p[0]}_km" for p in PROMENNE]].max() <= MAX_VZDALENOST_KM).all()
print("posun dne použitý u nehod (posun: počet nehod):", pouzite_posuny)

# kontrola výsledných proměnných: jak dobře odliší hlášené počasí (stejné skupiny jako v testu časování)
p18 = pd.to_numeric(nehody["povetrnostni_podminky_kod"]).to_numpy()
p16 = pd.to_numeric(nehody["stav_povrchu_kod"]).to_numpy()
KONTROLY_AUC = [  # (sloupec, skóre = smer * hodnota, skupina 1, skupina 2, popis)
    ("srazky_mm", +1, np.isin(p18, [3, 4]), p18 == 1, "déšť (p18 = 3, 4) vs neztížené (p18 = 1)"),
    ("snih_cm", +1, p18 == 5, p18 == 1, "sněžení (p18 = 5) vs neztížené (p18 = 1)"),
    ("snih_rano_cm", +1, p18 == 5, p18 == 1, "sněžení (p18 = 5) vs neztížené (p18 = 1)"),
    ("teplota_min", -1, np.isin(p16, [5, 6, 9]), np.isin(p16, [1, 2, 3]), "náledí/námraza (p16 = 5, 6, 9) vs suchý/mokrý (p16 = 1, 2, 3)"),
]
radky_auc = []
for sloupec, smer, skupina1, skupina2, popis in KONTROLY_AUC:
    m = (skupina1 | skupina2) & vystup[sloupec].notna().to_numpy()
    radky_auc.append((sloupec, popis, int((skupina1 & m).sum()), int((skupina2 & m).sum()),
                      auc(smer * vystup[sloupec].to_numpy()[m], skupina1[m])))
print("\nKontrola výsledných proměnných (AUC):")
for r in radky_auc:
    print(f"  {r[0]:13} {r[1]}: n = {r[2]} + {r[3]}, AUC {r[4]:.3f}")

# ---------------------------------------------------------------- zpráva
test = pd.read_csv(INTERIM / "weather_timing_test.csv")


def c(x, d=3):
    return f"{x:.{d}f}".replace(".", ",")


zprava = ["# ETL report – počasí ČHMÚ k nehodám", "",
          "Generuje `src/07_join_weather.py` (vstupy: `pcr_nehody_geo`, `chmi_stations`, `chmi_daily`, "
          "`weather_timing_test.csv`). Výstup: `data/interim/nehody_pocasi.parquet`, 1 řádek = 1 nehoda "
          "(včetně nehod s `gps_ok = False`, které mají hodnoty NA), spojuje se s tabulkou nehod přes `id_nehody`.", "",
          "## Parametry", "",
          f"Nejbližší stanice daného prvku, která má hodnotu pro příslušný den, nejvýše **{MAX_VZDALENOST_KM} km** "
          "(vzdálenost v EPSG:5514). Parametry jsou v `src/weather_params.py`.", "",
          "| Sloupec | Prvek ČHMÚ | Posun dne | Ranní hranice | Popis |", "|---|---|---|---|---|"]
for nazev, prvek, posun, hranice, popis in PROMENNE:
    zprava.append(f"| `{nazev}` | {prvek} | D{posun:+d} | {'před ' + str(hranice) + ':00 posun −1' if hranice else '–'} | {popis} |")
zprava += ["", "U nehod s neznámým časem (`hodina` = NA) se ranní hranice neuplatní. Pro každou proměnnou jsou ve výstupu "
           "i sloupce `<název>_stanice` (id stanice) a `<název>_km` (vzdálenost v km).", "",
           "## Kontroly", "",
           f"- Řádků: nehody {n} → `nehody_pocasi` {len(vystup)}; duplicitní `id_nehody`: 0.",
           f"- Nehody s `gps_ok = True`: {int(ok.sum())}; `gps_ok = False`: {int((~ok).sum())} (nulové souřadnice, "
           "všechny hodnoty počasí NA).", "",
           "| Sloupec | Nehod s hodnotou | % všech nehod | % nehod s gps_ok | Medián km | P95 km | Max km | Použitých stanic | Rozsah hodnot |",
           "|---|---|---|---|---|---|---|---|---|"]
for r in kontroly.itertuples():
    zprava.append(f"| `{r.sloupec}` | {r.s_hodnotou} | {c(r.pct_vsech, 2)} % | {c(r.pct_gps_ok, 2)} % | {c(r.median_km, 1)} | "
                  f"{c(r.p95_km, 1)} | {c(r.max_km, 1)} | {r.stanic} | {c(r.min, 1)} až {c(r.max, 1)} |")
zprava += ["", "Kontrola výsledných proměnných (stejné skupiny nehod jako v testu časování, AUC 0,5 = žádný rozdíl):", "",
           "| Sloupec | Skupiny | Nehod (skup. 1 + skup. 2) | AUC |", "|---|---|---|---|"]
zprava += [f"| `{r[0]}` | {r[1]} | {r[2]} + {r[3]} | {c(r[4])} |" for r in radky_auc]
zprava += ["", "## AUC z testu časování (`07_test_weather_timing.py`)", "",
           "AUC, jak dobře hodnota prvku s datem D-1, D a D+1 odliší nehody s hlášeným počasím (skupina 1) od nehod "
           "bez něj (skupina 2); nejlepší varianta je tučně. Podrobnosti v `docs/data_dictionary.md`, sekce "
           "„Rozhodnutí – časování počasí ČHMÚ“.", "",
           "| Test | Skupina 1 / 2 (nehod) | AUC D-1 | AUC D | AUC D+1 |", "|---|---|---|---|---|"]
for nazev_testu, g in test.groupby("test", sort=False):
    g = g.set_index("posun")
    nej = g["auc"].idxmax()
    bunky = [f"**{c(g.loc[k, 'auc'])}**" if k == nej else c(g.loc[k, "auc"]) for k in (-1, 0, 1)]
    zprava.append(f"| {nazev_testu} | {g['poz'].iloc[0]} / {g['neg'].iloc[0]} | " + " | ".join(bunky) + " |")
zprava += ["", "## Poznámky k použití", "",
           "- `vitr_max` (Fmax) je **slabě ověřený**: posun D se opírá o test jen se 70 nehodami nárazového větru.",
           "- `snih_cm` (D+1) je ranní měření po nehodě a hodí se k popisné analýze. Pro predikci je určen `snih_rano_cm` "
           "(poslední ranní měření před nehodou: D, u nehod před 8:00 D-1). U nehod s neznámým časem se použije D, "
           "které může být měřeno až po nehodě (nejvýše několik hodin).",
           "- Denní prvky `srazky_mm`, `teplota_*` a `vitr_max` jsou denní souhrny, které zčásti pokrývají i dobu po nehodě; "
           "pro predikci je proto nutné s tím počítat.",
           "- `srazky_mm` se před 8:00 bere z předchozího dne (hodnota ČHMÚ s datem D platí od rána D do rána D+1).",
           "- Hodnota nemusí pocházet z nejbližší stanice vůbec, ale z nejbližší stanice s hodnotou pro daný den; "
           "vzdálenost je proto uložena ke každé hodnotě.", ""]
REPORT.write_text("\n".join(zprava), encoding="utf-8")
print(f"\nZpráva zapsána do {REPORT}")

uloz_kontroly("07_join_weather", {
    "tabulky": {"nehody": {"vstup": n, "vystup": len(vystup), "sloupcu": vystup.shape[1]}},
    "duplicitni_id_nehody": int(vystup["id_nehody"].duplicated().sum()),
    "gps_ok": int(ok.sum()), "gps_ne": int((~ok).sum()), "max_vzdalenost_km": MAX_VZDALENOST_KM,
    "promenne": kontroly,
    "posun_dne_nehod": pouzite_posuny,
    "auc_kontrola": [{"sloupec": r[0], "skupiny": r[1], "n_skupina1": r[2], "n_skupina2": r[3], "auc": r[4]} for r in radky_auc],
})