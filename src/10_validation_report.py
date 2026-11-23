"""Krok 10: validační report celé pipeline (docs/etl_report.md).

Vstup:  data/interim/checks_<krok>.json    (kontrolní čísla, která ukládají kroky 03-09; viz src/etl_checks.py)
        src/weather_params.py              (parametry spojení počasí, jen pro výpis)
Výstup: docs/etl_report.md

Report obsahuje: souhrn kontrol, počty záznamů přes celou pipeline (zdroj -> 03 -> 04 -> 05 -> 06 -> 07 -> 08 -> 09),
úspěšnost spojení (GPS, počasí po prvcích, okresy), kontroly proti oficiálním číslům PČR, AUC z testu časování
počasí a seznam klíčových rozhodnutí s odkazy do docs/data_dictionary.md. Všechna čísla se berou z checks_*.json;
v kódu jsou jen oficiální čísla PČR (OFICIALNI), se kterými se výsledky porovnávají.
Pokud některá kontrola selže, skript report zapíše a skončí s chybou (run_etl.py se tím zastaví).

Spuštění z kořene repozitáře:  python src/10_validation_report.py
"""
import re
import sys
from pathlib import Path

from etl_checks import nacti_kontroly
from weather_params import MAX_VZDALENOST_KM, PROMENNE

REPORT = Path("docs/etl_report.md")
SLOVNIK = Path("docs/data_dictionary.md")
SLOVNIK_TEXT = SLOVNIK.read_text(encoding="utf-8")
# Oficiální čísla PČR za rok 2025 (informace o nehodovosti, prosinec 2025; převzato ze zadání autora)
OFICIALNI = {"nehod": 85_518, "usmrceno": 421, "tezce_zraneno": 1_647, "skoda_mil_kc": 8_346.9}

c03, c04, c05, c06 = (nacti_kontroly(k) for k in ("03_load_pcr", "04_clean_pcr", "05_coordinates", "06_load_chmi"))
c07t, c07j = nacti_kontroly("07_test_weather_timing"), nacti_kontroly("07_join_weather")
c08, c09 = nacti_kontroly("08_join_territory"), nacti_kontroly("09_build_model")


def cislo(x, desetin=0):
    """Číslo s mezerou jako oddělovačem tisíců a desetinnou čárkou; None -> '–'."""
    if x is None:
        return "–"
    text = f"{x:,.{desetin}f}".replace(",", " ").replace(".", ",")
    return text


def pct(x, desetin=2):
    return "–" if x is None else f"{x:.{desetin}f} %".replace(".", ",")


def odkaz(text: str, nadpis: str) -> str:
    """Odkaz na sekci v data_dictionary.md (kotva jako na GitHubu); ověří, že nadpis v dokumentu existuje."""
    assert re.search(rf"^#+ {re.escape(nadpis)}$", SLOVNIK_TEXT, flags=re.M), f"nadpis '{nadpis}' není v {SLOVNIK}"
    kotva = re.sub(r"[^\w\- ]", "", nadpis.lower()).replace(" ", "-")
    return f"[{text}](data_dictionary.md#{kotva})"


def hodnota(kontroly, *cesta):
    """Hodnota z vnořeného slovníku nebo None, pokud cesta neexistuje."""
    for klic in cesta:
        if not isinstance(kontroly, dict) or klic not in kontroly:
            return None
        kontroly = kontroly[klic]
    return kontroly


# ---------------------------------------------------------------- kontroly (jedna sada pro souhrn)
kontroly = []   # (oblast, popis, očekáváno, skutečně, ok)


def over(oblast, popis, ocekavane, skutecne, tolerance=0):
    ok = skutecne == ocekavane if tolerance == 0 else abs(skutecne - ocekavane) <= tolerance
    kontroly.append((oblast, popis, ocekavane, skutecne, bool(ok)))


# počty řádků nehod jsou ve všech krocích stejné
radky_nehod = {"03": c03["tabulky"]["nehody"]["vystup"], "04": c04["tabulky"]["nehody"]["vystup"],
               "05": c05["tabulky"]["nehody"]["vystup"], "07": c07j["tabulky"]["nehody"]["vystup"],
               "08": c08["tabulky"]["nehody"]["vystup"], "09": c09["tabulky"]["fact_nehoda"]["vystup"]}
for krok, n in radky_nehod.items():
    over("Počty řádků", f"krok {krok}: počet nehod", OFICIALNI["nehod"], n)
over("Počty řádků", "03: řádků nehod ve zdroji", OFICIALNI["nehod"], c03["tabulky"]["nehody"]["zdroj"])
for tabulka in ("nehody", "vozidla", "nasledky", "chodci", "gps"):  # 03 a 04 nesmí řádky měnit
    over("Počty řádků", f"03 a 04: {tabulka} bez ztráty řádků", c03["tabulky"][tabulka]["zdroj"], c04["tabulky"][tabulka]["vystup"])
over("Klíče", "03: duplicitní p1 v nehodách a GPS", 0, sum(c03["duplicitni_p1"].values()))
over("Klíče", "04: duplicitní id_nehody", 0, c04["duplicitni_id_nehody"])
over("Klíče", "05, 07, 08: duplicitní id_nehody", 0, c05["duplicitni_id_nehody"] + c07j["duplicitni_id_nehody"] + c08["duplicitni_id_nehody"])
over("Klíče", "09: primární klíče unikátní (6 tabulek)", 6, sum(t["pk_unikatni"] for t in c09["tabulky"].values()))
over("Klíče", "09: osiřelé cizí klíče", 0, sum(c09["osirele_fk"].values()))
over("Spojení", "05: souřadnice v ČR při pořadí (východ = e, sever = d)", c05["osy"]["bodu_celkem"], c05["osy"]["v_cr_vychod_e_sever_d"])
over("Spojení", "05: souřadnice v ČR při opačném pořadí", 0, c05["osy"]["v_cr_opacne_poradi"])
over("Spojení", "08: nehody bez okresu", 0, c08["nehody_bez_okresu"])
over("Spojení", "08: shoda kódů okresů RÚIAN a ČSÚ", c08["obyvatele"]["okresu"], c08["obyvatele"]["shoda_kodu_okresu_ruian_csu"])
over("Spojení", "08: křížová kontrola součtů obcí a okresů", c08["obyvatele"]["okresu"], c08["obyvatele"]["krizova_kontrola_s_obcemi"])
over("Spojení", "08: Σ obyvatel okresů = Česko (ČSÚ)", c08["obyvatele"]["cesko_csu"], c08["obyvatele"]["soucet_77_okresu"])
over("Počasí", "06: stanice v datech bez záznamu v meta1", 0, c06["stanic_bez_meta1"])
over("Počasí", "06: stanice bez souřadnic", 0, c06["stanic_bez_souradnic"])
over("Počasí", "06: nesmyslné hodnoty (teplota mimo -40..45, záporné srážky/sníh/vítr)", 0, sum(c06["nesmyslne_hodnoty"].values()))
over("Počasí", f"07: nejdál použitá stanice do {MAX_VZDALENOST_KM} km", True,
     all(p["max_km"] <= MAX_VZDALENOST_KM for p in c07j["promenne"]))
for nazev, kategorie in c09["kategorizace"].items():  # kategorizované sloupce: každá nehoda je v právě jedné kategorii
    over("Model", f"kategorizace {nazev}: součet kategorií = počet nehod", OFICIALNI["nehod"], sum(kategorie.values()))
# oficiální čísla PČR
over("Oficiální čísla PČR", "počet nehod", OFICIALNI["nehod"], c09["soucty"]["řádků fact_nehoda"]["skutecne"])
over("Oficiální čísla PČR", "usmrcených", OFICIALNI["usmrceno"], c09["usmrceno"])
over("Oficiální čísla PČR", "těžce zraněných", OFICIALNI["tezce_zraneno"], c09["tezce_zraneno"])
over("Oficiální čísla PČR", "hmotná škoda (mil. Kč, zaokrouhleno na 0,1)", OFICIALNI["skoda_mil_kc"], round(c09["soucet_skoda_kc"] / 1e6, 1))
over("Oficiální čísla PČR", "osob ve vozidlech a chodců (počty řádků zdroje)", 147_686 + 3_171, c09["tabulky"]["fact_osoba"]["vystup"])
over("Oficiální čísla PČR", "počet krajů, ve kterých počet nehod podle p4a = oficiální počet", 14,
     sum(1 for k in c08["kraje"] if k["p4a = oficiálně"]))
selhalo = [k for k in kontroly if not k[4]]

# ---------------------------------------------------------------- report
r = ["# ETL report – validace pipeline", "",
     "Generuje `src/10_validation_report.py` z kontrolních souborů `data/interim/checks_<krok>.json`, které ukládají "
     "kroky 03–09 (viz `src/etl_checks.py`). Čísla se tedy neopisují ručně; v kódu reportu jsou jen oficiální čísla PČR. "
     "Postup zpracování je na diagramu v [`workflow.md`](workflow.md), popis tabulek v [`data_model.md`](data_model.md).", "",
     f"**Souhrn: {len(kontroly) - len(selhalo)} z {len(kontroly)} kontrol v pořádku" + ("." if not selhalo else f", {len(selhalo)} selhalo.**"), ""]
if not selhalo:
    r[-2] = r[-2] + "**"
r += ["| Oblast | Kontrola | Očekáváno | Skutečně | Stav |", "|---|---|---|---|---|"]
for oblast, popis, ocek, skut, ok in kontroly:
    f = (lambda v: cislo(v, 1) if isinstance(v, float) else (cislo(v) if isinstance(v, int) and not isinstance(v, bool) else str(v)))
    r.append(f"| {oblast} | {popis} | {f(ocek)} | {f(skut)} | {'OK' if ok else '**CHYBA**'} |")

# ---- 1. počty záznamů přes pipeline
kroky = ["Zdroj", "03", "04", "05", "06", "07", "08", "09"]
t = c09["tabulky"]
radky = [
    ("Nehody (PČR) → `fact_nehoda`", [c03["tabulky"]["nehody"]["zdroj"], c03["tabulky"]["nehody"]["vystup"], c04["tabulky"]["nehody"]["vystup"],
                                       c05["tabulky"]["nehody"]["vystup"], None, c07j["tabulky"]["nehody"]["vystup"],
                                       c08["tabulky"]["nehody"]["vystup"], t["fact_nehoda"]["vystup"]]),
    ("Vozidla (PČR) → `fact_vozidlo`", [c03["tabulky"]["vozidla"]["zdroj"], c03["tabulky"]["vozidla"]["vystup"], c04["tabulky"]["vozidla"]["vystup"],
                                         None, None, None, None, t["fact_vozidlo"]["vystup"]]),
    ("Následky ve vozidlech (osoby) → `fact_osoba`", [c03["tabulky"]["nasledky"]["zdroj"], c03["tabulky"]["nasledky"]["vystup"],
                                                       c04["tabulky"]["nasledky"]["vystup"], None, None, None, None,
                                                       c09["soucty"]["osob ve vozidlech"]["skutecne"]]),
    ("Chodci (PČR) → `fact_osoba`", [c03["tabulky"]["chodci"]["zdroj"], c03["tabulky"]["chodci"]["vystup"], c04["tabulky"]["chodci"]["vystup"],
                                      None, None, None, None, c09["soucty"]["chodců"]["skutecne"]]),
    ("GPS (PČR) → souřadnice v `fact_nehoda`", [c03["tabulky"]["gps"]["zdroj"], c03["tabulky"]["gps"]["vystup"], c04["tabulky"]["gps"]["vystup"],
                                                 c05["tabulky"]["gps"]["vystup"], None, None, None, None]),
    ("Stanice ČHMÚ: `meta1.csv` → stanice s daty → `dim_stanice`", [c06["tabulky"]["chmi_stanice"]["zdroj"], None, None, None,
                                                                    c06["tabulky"]["chmi_stanice"]["vystup"], None, None, t["dim_stanice"]["vystup"]]),
    ("Denní data ČHMÚ (řádky souborů → vybraný typ hodnoty)", [c06["tabulky"]["chmi_denni"]["zdroj"], None, None, None,
                                                               c06["tabulky"]["chmi_denni"]["vystup"], None, None, None]),
    ("Okresy RÚIAN (polygony) → `dim_okres`", [c08["tabulky"]["okresy_ruian"]["zdroj"], None, None, None, None, None,
                                                c08["tabulky"]["okresy_ruian"]["vystup"], t["dim_okres"]["vystup"]]),
    ("Okresy ČSÚ (76 okresů + Praha jako kraj)", [c08["tabulky"]["csu_okresy"]["zdroj"], None, None, None, None, None,
                                                   c08["tabulky"]["csu_okresy"]["vystup"], t["dim_okres"]["vystup"]]),
    ("`dim_datum` (dny roku 2025)", [None, None, None, None, None, None, None, t["dim_datum"]["vystup"]]),
]
r += ["", "## 1. Počty záznamů přes pipeline", "",
      "Řádky v jednotlivých krocích (sloupec = číslo kroku; „–“ = tabulka se v kroku nezpracovává). Počty nehod, vozidel, osob "
      "a chodců se v krocích 03–09 nemění; ztrácí se jen záznamy při záměrném výběru (stanice ČHMÚ s daty, vybraný typ hodnoty u teploty).", "",
      "| Tabulka | " + " | ".join(kroky) + " |", "|---|" + "---|" * len(kroky)]
for popis, hodnoty in radky:
    r.append(f"| {popis} | " + " | ".join(cislo(h) for h in hodnoty) + " |")
r += ["", f"Poznámky: u ČHMÚ je „zdroj“ počet řádků `meta1.csv` (historie stanic včetně zahraničních; {cislo(c06['stanic_v_meta1'])} stanic) "
      f"a součet řádků všech denních souborů včetně typů hodnot u teploty `T`, které se zahodí (zůstává jen denní průměr `AVG`). "
      f"Do `dim_stanice` se dostanou jen stanice, které jsou zdrojem počasí alespoň u jedné nehody ({t['dim_stanice']['vystup']} z {c06['tabulky']['chmi_stanice']['vystup']}).", ""]

# ---- 2. úspěšnost spojení
r += ["## 2. Úspěšnost spojení", "", "### Souřadnice (krok 05)", "",
      f"- `gps_ok = True`: **{cislo(c05['gps_ok'])}** nehod, `False`: **{cislo(c05['gps_ne'])}** (nulové souřadnice: {c05['nulova_souradnice']}, "
      f"mimo obdélník ČR: {c05['mimo_obdelnik_cr']}). Řádky se nezahazují.",
      f"- Ověření pořadí os: při pořadí (východ = `e`, sever = `d`) leží v ČR {cislo(c05['osy']['v_cr_vychod_e_sever_d'])} z "
      f"{cislo(c05['osy']['bodu_celkem'])} bodů, při opačném pořadí {c05['osy']['v_cr_opacne_poradi']}.",
      f"- Rozsah po převodu: lat {c05['rozsah_lat'][0]:.4f} až {c05['rozsah_lat'][1]:.4f}, lon {c05['rozsah_lon'][0]:.4f} až {c05['rozsah_lon'][1]:.4f}.".replace(".", ","), "",
      f"### Počasí ČHMÚ (krok 07; nejbližší stanice s hodnotou do {MAX_VZDALENOST_KM} km)", "",
      "| Sloupec | Prvek ČHMÚ | Posun dne | Nehod s hodnotou | % nehod s `gps_ok` | Medián km | P95 km | Max km | Použitých stanic |",
      "|---|---|---|---|---|---|---|---|---|"]
posun = {n: (p, h) for n, _, p, h, _ in PROMENNE}
for p in c07j["promenne"]:
    d, h = posun[p["sloupec"]]
    r.append(f"| `{p['sloupec']}` | {p['prvek']} | D{d:+d}{f', před {h}:00 −1' if h else ''} | {cislo(p['s_hodnotou'])} | "
             f"{pct(p['pct_gps_ok'])} | {cislo(p['median_km'], 1)} | {cislo(p['p95_km'], 1)} | {cislo(p['max_km'], 1)} | {p['stanic']} |")
r += ["", "Chybějící hodnoty vznikají u nehod s nulovými souřadnicemi (4) a na okraji roku, kde chybí sousední den (D-1 pro 1. 1., D+1 pro 31. 12.). "
      "Slabě ověřený je posun u `vitr_max` (test jen se 70 nehodami nárazového větru).", "",
      "### Okresy a obyvatelé (krok 08)", "",
      "| Způsob přiřazení okresu | Nehod |", "|---|---|"]
for zpusob, n in c08["zpusob_prirazeni"].items():
    r.append(f"| {zpusob} | {cislo(n)} |")
dv = c08["dvojice_kraj_okres_pcr"]
r += ["", f"- Dvojic (`kraj_kod`, `okres_kod`) z PČR: {dv['celkem']}, z toho s podílem nejčastějšího okresu z polygonu ≥ 95 %: {dv['podil_aspon_95']}, "
      f"pod 95 %: {len(dv['pod_95'])} (kód okresu PČR pravděpodobně odpovídá policejnímu územnímu odboru, viz `data_dictionary.md`).",
      f"- Okresy RÚIAN ↔ ČSÚ: shoda kódů {c08['obyvatele']['shoda_kodu_okresu_ruian_csu']}/{c08['obyvatele']['okresu']} "
      f"(převod jen u Prahy), Σ obyvatel okresů {cislo(c08['obyvatele']['soucet_77_okresu'])} = Česko {cislo(c08['obyvatele']['cesko_csu'])}; "
      f"křížová kontrola se součtem {cislo(c08['obyvatele']['obci'])} obcí: {c08['obyvatele']['krizova_kontrola_s_obcemi']}/{c08['obyvatele']['okresu']} okresů.",
      f"- Nehod s jiným krajem podle kódu PČR a podle polygonu okresu: {c08['nehod_s_jinym_krajem_pcr_vs_polygon']} "
      f"({pct(100 * c08['nehod_s_jinym_krajem_pcr_vs_polygon'] / radky_nehod['08'])}).", ""]

# ---- 3. oficiální čísla
r += ["## 3. Kontroly proti oficiálním číslům PČR za rok 2025", "",
      "| Ukazatel | Oficiálně | Z pipeline | Shoda |", "|---|---|---|---|",
      f"| Počet nehod | {cislo(OFICIALNI['nehod'])} | {cislo(c09['soucty']['řádků fact_nehoda']['skutecne'])} | {'OK' if c09['soucty']['řádků fact_nehoda']['skutecne'] == OFICIALNI['nehod'] else 'CHYBA'} |",
      f"| Usmrcených | {cislo(OFICIALNI['usmrceno'])} | {cislo(c09['usmrceno'])} | {'OK' if c09['usmrceno'] == OFICIALNI['usmrceno'] else 'CHYBA'} |",
      f"| Těžce zraněných | {cislo(OFICIALNI['tezce_zraneno'])} | {cislo(c09['tezce_zraneno'])} | {'OK' if c09['tezce_zraneno'] == OFICIALNI['tezce_zraneno'] else 'CHYBA'} |",
      f"| Hmotná škoda (mil. Kč) | {cislo(OFICIALNI['skoda_mil_kc'], 1)} | {cislo(c09['soucet_skoda_kc'] / 1e6, 1)} | {'OK' if round(c09['soucet_skoda_kc'] / 1e6, 1) == OFICIALNI['skoda_mil_kc'] else 'CHYBA'} |",
      "", "Počty nehod podle krajů (oficiální čísla PČR, prosinec 2025, proti kódu `p4a` a proti kraji z polygonu okresu):", "",
      "| Kraj | Oficiálně | Podle `p4a` | Podle polygonu | `p4a` = oficiálně |", "|---|---|---|---|---|"]
for k in sorted(c08["kraje"], key=lambda k: -k["oficiálně"]):
    r.append(f"| {k['kraj']} | {cislo(k['oficiálně'])} | {cislo(k['p4a (PČR)'])} | {cislo(k['polygon'])} | {'OK' if k['p4a = oficiálně'] else 'CHYBA'} |")
r += ["", "Následky nehod (cíl modelu): " + ", ".join(f"{k} {cislo(v)}" for k, v in c09["nasledek_kategorie"].items())
      + f"; `tezky_nasledek = True` u {cislo(c09['tezky_nasledek']['True'])} nehod ({pct(100 * c09['tezky_nasledek']['True'] / radky_nehod['09'], 1)}).", ""]

# ---- 4. AUC
r += ["## 4. Test časování počasí ČHMÚ (AUC)", "",
      "Jak dobře hodnota prvku s datem D-1, D a D+1 odliší nehody s hlášeným počasím od nehod bez něj (AUC 0,5 = žádný rozdíl); "
      "nejlepší varianta je tučně. Podrobně v `data_dictionary.md`, sekce „Rozhodnutí – časování počasí ČHMÚ“.", "",
      "| Test | Nehod ve skupinách | AUC D-1 | AUC D | AUC D+1 | Nejlepší |", "|---|---|---|---|---|---|"]
testy = {}
for v in c07t["vysledky"]:
    testy.setdefault(v["test"], {})[v["posun"]] = v
for nazev, podle in testy.items():
    nej = c07t["nejlepsi_posun"][nazev]
    bunky = [f"**{cislo(podle[k]['auc'], 3)}**" if k == nej["posun"] else cislo(podle[k]["auc"], 3) for k in (-1, 0, 1)]
    r.append(f"| {nazev}{'' if nej['hlavni_test'] else ' (doplňující)'} | {cislo(podle[0]['poz'])} / {cislo(podle[0]['neg'])} | "
             + " | ".join(bunky) + f" | D{nej['posun']:+d}{'' if nej['jednoznacne'] else ' (nejednoznačné)'} |")
r += ["", "Kontrola výsledných proměnných po spojení (stejné skupiny nehod jako v testu):", "",
      "| Sloupec | Skupiny | Nehod | AUC |", "|---|---|---|---|"]
for a in c07j["auc_kontrola"]:
    r.append(f"| `{a['sloupec']}` | {a['skupiny']} | {cislo(a['n_skupina1'])} + {cislo(a['n_skupina2'])} | {cislo(a['auc'], 3)} |")
r += ["", "`snih_rano_cm` (poslední ranní měření před nehodou, bez informace z budoucnosti) má záměrně nižší AUC než `snih_cm` (D+1).", ""]

# ---- 5. rozhodnutí
n_neznamy = c04["cas_kvalita"].get("neznámý")
r += ["## 5. Klíčová rozhodnutí", "",
      "Podrobně s důkazy v [`data_dictionary.md`](data_dictionary.md); každé rozhodnutí je zapsáno u příslušné sekce.", "",
      f"- **Čas nehody `p2b`**: hodina 25 / minuta 60 jsou kódy neznámého času ({cislo(n_neznamy)} nehod s neznámou hodinou, "
      f"{cislo(c04['cas_kvalita'].get('jen hodina'))} jen s hodinou). {odkaz('Rozhodnutí o čištění', 'Rozhodnutí o čištění')}",
      f"- **Škoda**: `p14*100` je v Kč bez násobení (Σ {cislo(c09['soucet_skoda_kc'] / 1e6, 1)} mil. Kč), `p53` je ve stokorunách; "
      f"`skoda_mimo_vozidla` je True u {cislo(c04['skoda_mimo_vozidla']['True'])} nehod. {odkaz('Hmotná škoda', 'Hmotná škoda')}",
      f"- **Souřadnice**: sloupec `e` je osa východ a `d` osa sever v EPSG:5514 (číselník je označuje opačně). "
      f"{odkaz('Souřadnice', 'Souřadnice (krok 05, `src/05_coordinates.py`)')}",
      f"- **Kraj `p4a`**: číselník krajů PČR chybí; přiřazení kódů ke krajům je odvozeno z dat a potvrzeno polygony okresů i oficiálními počty. "
      f"{odkaz('Kraj p4a', 'Kraj (`p4a`) – domněnka, číselník krajů PČR chybí')}",
      f"- **Kódy mimo číselník** ({len(c04['kody_mimo_ciselnik'])} sloupců, např. `p27` 51/52, `p44` 19, `p52` 0) se ponechávají s popiskem „mimo číselník (kód)“; "
      "`p57` kód 2 je označen jako domněnka (sloučené kódy 21/22).",
      f"- **Počasí**: posun dne podle empirického testu; `srazky_mm` se před 8:00 bere z předchozího dne, sníh je ve dvou verzích "
      f"(`snih_cm` pro popis, `snih_rano_cm` pro predikci), `vitr_max` je slabě ověřený (70 nehod). "
      f"{odkaz('Časování počasí', 'Rozhodnutí – časování počasí ČHMÚ')}",
      f"- **Okresy**: kód okresu = `LAU1_KOD` z RÚIAN (shodný s ČSÚ), okres nehody se určuje podle polygonu; kód okresu PČR nejspíš označuje "
      f"policejní územní odbor. {odkaz('Okres a obyvatelé', 'Okres a obyvatelé okresu (krok 08, `src/08_join_territory.py`)')}",
      "- **Model**: `nejmladsi_ridic_jezdec_vek` zahrnuje cyklisty a děti; `alkohol_vinik` má samostatnou kategorii „odmítl zkoušku“. "
      "[Datový model](data_model.md)", "",
      "Další reporty: [`etl_report_weather.md`](etl_report_weather.md) (spojení počasí), [`workflow.md`](workflow.md) (diagram), "
      "[`data_model.md`](data_model.md) (tabulky a sloupce).", ""]
REPORT.write_text("\n".join(r), encoding="utf-8")

print(f"Kontroly: {len(kontroly) - len(selhalo)}/{len(kontroly)} v pořádku | report: {REPORT}")
for oblast, popis, ocek, skut, ok in selhalo:
    print(f"  CHYBA [{oblast}] {popis}: očekáváno {ocek}, skutečně {skut}")
sys.exit(1 if selhalo else 0)
