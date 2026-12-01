"""Krok 11: datová matice pro data science (CleverMiner) a její profil.

Vstup:
  data/processed/fact_nehoda.parquet, dim_datum.parquet (přes datum), dim_okres.parquet (přes okres_kod)
Výstup:
  data/processed/ds_matrix.parquet, ds_matrix.csv (UTF-8)  - 1 řádek = 1 nehoda, jen kategoriální sloupce
  docs/ds_profile.md                                       - profil atributů a první zhodnocení
  data/interim/checks_11_ds_matrix.json                    - kontrolní čísla

Co skript dělá:
- z tabulek modelu vybere atributy (místo, čas, podmínky, příčina a viník, účastníci, cíl); názvy sloupců jsou
  převzaté z docs/data_model.md (nic se nedomýšlí),
- dopočítá pocet_vozidel_kat (1 / 2 / 3+) a nejmladsi_ridic_jezdec_kat (do 17 / 18–24 / 25–44 / 45–64 / 65+ / neznámý),
- bool převede na "ano" / "ne", chybějící hodnoty jsou kategorie "neznámá" / "neznámý" (nic se neimputuje),
- nominální atributy: kategorie pod 0,5 % nehod sloučí do "jiné" (je-li řídká jen jedna kategorie, zůstane pod původním názvem; neznámé hodnoty a cílové sloupce se neslučují;
  co se sloučilo, se vypíše a je v profilu),
- pořadové atributy uloží jako pandas Categorical(ordered=True) se správným pořadím (neznámá je poslední),
- sestaví profil (četnosti, podíl neznámých, podíl těžkých následků, závislost atributů přes Cramérovo V).

Spuštění z kořene repozitáře:  python src/11_ds_matrix.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from etl_checks import uloz_kontroly  # noqa: E402

ZDROJ = Path("data/processed")
VYSTUP_PARQUET = ZDROJ / "ds_matrix.parquet"
VYSTUP_CSV = ZDROJ / "ds_matrix.csv"
PROFIL = Path("docs/ds_profile.md")

PRAH_JINE = 0.5  # kategorie pod tímto podílem nehod (v %) se slučují do "jiné"
NEZNAME = {"neznámá", "neznámý", "nezjištěno", "nezjišťováno"}  # kategorie "není známo", nikdy se neslučují
OCEKAVANO = {"nehod": 85_518, "tezkych": 1_827}  # kontrolní čísla zadání / validačního reportu

# ---------- 1) načtení a spojení tabulek ----------
nehody = pd.read_parquet(ZDROJ / "fact_nehoda.parquet")
datum = pd.read_parquet(ZDROJ / "dim_datum.parquet")
okres = pd.read_parquet(ZDROJ / "dim_okres.parquet")
print(f"fact_nehoda: {len(nehody)} řádků, dim_datum: {len(datum)}, dim_okres: {len(okres)}")

n_vstup = len(nehody)
df = nehody.merge(datum[["datum", "den_v_tydnu_cislo", "den_v_tydnu", "vikend", "mesic", "mesic_nazev"]],
                  on="datum", how="left", validate="many_to_one")
df = df.merge(okres[["okres_kod", "kraj"]], on="okres_kod", how="left", validate="many_to_one")
print(f"po spojení: {len(df)} řádků (očekáváno {n_vstup}); bez data {df['mesic'].isna().sum()}, bez kraje {df['kraj'].isna().sum()}")
assert len(df) == n_vstup

# ---------- 2) sestavení atributů ----------
matice = pd.DataFrame(index=df.index)
typ = {}  # atribut -> "nominální" / "pořadový"


def ano_ne(s):
    """bool -> "ano" / "ne"."""
    return s.map({True: "ano", False: "ne"}).astype("object")


def nominalni(nazev, serie):
    """Nominální atribut: text, chybějící hodnota = "neznámá"."""
    matice[nazev] = serie.astype("object").where(serie.notna(), "neznámá").astype(str)
    typ[nazev] = "nominální"


def poradovy(nazev, serie, poradi):
    """Pořadový atribut: ordered Categorical; poradi = seznam kategorií od nejnižší po nejvyšší."""
    chybi = set(serie.dropna().unique()) - set(poradi)
    assert not chybi, f"{nazev}: kategorie mimo pořadí {chybi}"
    matice[nazev] = pd.Categorical(serie, categories=[k for k in poradi if k in set(serie)], ordered=True)
    typ[nazev] = "pořadový"


def poradi_z_sloupce(sloupec_poradi):
    """Kategorie seřazené podle sloupce <název>_poradi z fact_nehoda (neznámá je poslední)."""
    return df[[sloupec_poradi.replace("_poradi", ""), sloupec_poradi]].drop_duplicates().sort_values(sloupec_poradi).iloc[:, 0].tolist()


# místo
nominalni("kraj", df["kraj"])
nominalni("lokalita", df["lokalita"])
nominalni("druh_komunikace", df["druh_komunikace"])
nominalni("smerove_pomery", df["smerove_pomery"])
nominalni("druh_nehody", df["druh_nehody"])
# čas
poradovy("mesic", df["mesic_nazev"], df[["mesic", "mesic_nazev"]].drop_duplicates().sort_values("mesic")["mesic_nazev"].tolist())
poradovy("den_v_tydnu", df["den_v_tydnu"], df[["den_v_tydnu_cislo", "den_v_tydnu"]].drop_duplicates().sort_values("den_v_tydnu_cislo")["den_v_tydnu"].tolist())
nominalni("vikend", ano_ne(df["vikend"]))
poradovy("denni_doba", df["denni_doba"], poradi_z_sloupce("denni_doba_poradi"))
# podmínky
nominalni("viditelnost_kratce", df["viditelnost_kratce"])
nominalni("stav_povrchu", df["stav_povrchu"])
poradovy("teplota_kat", df["teplota_kat"], poradi_z_sloupce("teplota_kat_poradi"))
poradovy("srazky_kat", df["srazky_kat"], poradi_z_sloupce("srazky_kat_poradi"))
nominalni("snih_kat", df["snih_kat"])
nominalni("snih_rano_kat", df["snih_rano_kat"])
# příčina a viník
nominalni("pricina_skupina", df["pricina_skupina"])
nominalni("pricina_podskupina", df["pricina_podskupina"])
nominalni("alkohol_vinik", df["alkohol_vinik"])
nominalni("drogy_vinik", df["drogy_vinik"])
# účastníci
for sloupec in ("ucast_chodce", "ucast_motocyklu", "ucast_cyklisty", "ucast_nakladniho"):
    nominalni(sloupec, ano_ne(df[sloupec]))
poradovy("vek_nejstarsiho_vozidla_kat", df["vek_nejstarsiho_vozidla_kat"], poradi_z_sloupce("vek_nejstarsiho_vozidla_kat_poradi"))
pv = df["pocet_vozidel"].astype("float64")
pocet_vozidel_kat = pd.Series(np.select([pv == 1, pv == 2, pv >= 3], ["1", "2", "3+"], default="neznámý"), index=df.index)
poradovy("pocet_vozidel_kat", pocet_vozidel_kat, ["1", "2", "3+", "neznámý"])
vek = df["nejmladsi_ridic_jezdec_vek"].astype("float64")
vek_kat = pd.Series(np.select([vek <= 17, vek <= 24, vek <= 44, vek <= 64, vek >= 65],
                              ["do 17", "18–24", "25–44", "45–64", "65+"], default="neznámý"), index=df.index)
poradovy("nejmladsi_ridic_jezdec_kat", vek_kat, ["do 17", "18–24", "25–44", "45–64", "65+", "neznámý"])
# cíl
nominalni("tezky_nasledek", ano_ne(df["tezky_nasledek"]))
nominalni("nasledek_kategorie", df["nasledek_kategorie"])
CIL = ["tezky_nasledek", "nasledek_kategorie"]

# ---------- 3) slučování řídkých kategorií nominálních atributů ----------
slouceno = {}  # atribut -> {původní kategorie: počet nehod}
for nazev in matice.columns:
    if typ[nazev] != "nominální" or nazev in CIL:
        continue  # pořadové atributy a cíl se neslučují (rozbilo by se pořadí / zmizela by třída cíle)
    podil = matice[nazev].value_counts() / len(matice) * 100
    rizke = [k for k, p in podil.items() if p < PRAH_JINE and k not in NEZNAME and k != "jiné"]
    if len(rizke) == 1 and "jiné" not in set(matice[nazev]):
        print(f"{nazev}: řídká kategorie '{rizke[0]}' je jediná, ponechána pod původním názvem")
        continue  # slučovat jednu kategorii do "jiné" by jen ztratilo její název
    if rizke:
        slouceno[nazev] = {k: int((matice[nazev] == k).sum()) for k in rizke}
        matice[nazev] = matice[nazev].where(~matice[nazev].isin(rizke), "jiné")

print("\n=== Sloučené kategorie (< 0,5 % nehod) do 'jiné' ===")
for nazev, sl in slouceno.items():
    print(f"{nazev}: " + ", ".join(f"{k} ({n})" for k, n in sl.items()))
if not slouceno:
    print("(žádné)")

# ---------- 4) kontroly a uložení ----------
pocet_na = int(matice.isna().sum().sum())
tezkych = int((matice["tezky_nasledek"] == "ano").sum())
nad_10 = {c: int(matice[c].nunique()) for c in matice.columns if matice[c].nunique() > 10}
print("\n=== Kontroly ===")
print(f"řádků: {len(matice)} (očekáváno {OCEKAVANO['nehod']}); NaN: {pocet_na}; tezky_nasledek = ano: {tezkych} (očekáváno {OCEKAVANO['tezkych']})")
print(f"atributů: {matice.shape[1]}; atributy s > 10 kategoriemi: {nad_10 or 'žádné'}")
chyby = []
if len(matice) != OCEKAVANO["nehod"]:
    chyby.append("počet řádků")
if pocet_na:
    chyby.append("NaN v matici")
if tezkych != OCEKAVANO["tezkych"]:
    chyby.append("součet těžkých následků")
if matice.index.has_duplicates or df["id_nehody"].duplicated().any():
    chyby.append("duplicitní nehody")

matice.insert(0, "id_nehody", df["id_nehody"].to_numpy())  # klíč jen pro dohledání; CleverMiner ho nepoužije
matice.to_parquet(VYSTUP_PARQUET, index=False)
matice.to_csv(VYSTUP_CSV, index=False, encoding="utf-8")
print(f"uloženo: {VYSTUP_PARQUET} a {VYSTUP_CSV}")
atributy = [c for c in matice.columns if c != "id_nehody"]

# ---------- 5) profil ----------
def procento(x, des=1):
    return f"{x:.{des}f} %".replace(".", ",")


def cislo(x):
    return format(int(x), ",").replace(",", " ")


def cramer_v(a, b):
    """Cramérovo V (0 = nezávislé, 1 = plná závislost) pro dvě kategoriální proměnné."""
    tab = pd.crosstab(a, b).to_numpy().astype("float64")
    n = tab.sum()
    ocek = tab.sum(1, keepdims=True) @ tab.sum(0, keepdims=True) / n
    chi2 = ((tab - ocek) ** 2 / ocek).sum()
    return float(np.sqrt(chi2 / (n * (min(tab.shape) - 1))))


tezky = (matice["tezky_nasledek"] == "ano")
vliv_atributy = [c for c in atributy if c not in CIL]
v_cil = {c: cramer_v(matice[c], tezky) for c in vliv_atributy}
top10 = sorted(v_cil, key=v_cil.get, reverse=True)[:10]
dvojice = sorted(((cramer_v(matice[a], matice[b]), a, b) for i, a in enumerate(vliv_atributy) for b in vliv_atributy[i + 1:]), reverse=True)
silne = [(v, a, b) for v, a, b in dvojice if v >= 0.5]
neznama_podil = {c: 100 * matice[c].isin(NEZNAME).mean() for c in atributy}

r = ["# Profil datové matice pro CleverMiner", "",
     "Generuje `src/11_ds_matrix.py`. Matice `data/processed/ds_matrix.parquet` (a `.csv`) má 1 řádek = 1 nehoda, "
     f"{len(atributy)} kategoriálních atributů a klíč `id_nehody` (jen k dohledání, do úloh se nepoužívá). "
     "Názvy atributů odpovídají [`data_model.md`](data_model.md); ve zdrojových tabulkách se nic nemění.", "",
     "## Pravidla kategorizace", "",
     f"- Nominální atributy: kategorie pod {PRAH_JINE} % nehod jsou sloučené do „jiné“; je-li řídká jen jedna kategorie (a „jiné“ ještě neexistuje), zůstane pod původním názvem. Neznámé hodnoty (neznámá / neznámý / nezjištěno / "
     "nezjišťováno) zůstávají samostatně, nic se neimputuje. Cílové sloupce a pořadové atributy se neslučují (jinak by zanikla třída cíle "
     "nebo by se rozbilo pořadí).",
     "- Pořadové atributy jsou `pandas.Categorical(ordered=True)`; kategorie „neznámá“ / „neznámý“ je vždy poslední, "
     "v sekvencích (`seq`) CleverMineru ji proto zacházejte zvlášť (např. vynechat z úlohy nebo ji nepoužívat).",
     "- Hodnoty typu bool jsou „ano“ / „ne“. `mesic` má 12 kategorií (přirozený kalendář), ostatní atributy nejvýše 10.", "",
     "### Sloučené kategorie", ""]
if slouceno:
    r += ["| Atribut | Sloučeno do „jiné“ (počet nehod) | Nehod celkem |", "|---|---|---|"]
    for nazev, sl in slouceno.items():
        r.append(f"| `{nazev}` | " + "; ".join(f"{k} ({cislo(n)})" for k, n in sl.items()) + f" | {cislo(sum(sl.values()))} |")
else:
    r.append("Nic nebylo sloučeno.")
r += ["", "## Přehled atributů", "",
      "| Atribut | Typ | Kategorií | Neznámé | Cramérovo V s cílem |", "|---|---|---|---|---|"]
for c in atributy:
    r.append(f"| `{c}` | {typ[c]} | {matice[c].nunique()} | {procento(neznama_podil[c])} | "
             + (f"{v_cil[c]:.3f}".replace(".", ",") if c in v_cil else "(cíl)") + " |")
r += ["", "## Četnosti kategorií", ""]
for c in atributy:
    cetnost = matice[c].value_counts(sort=False) if typ[c] == "pořadový" else matice[c].value_counts()
    r += [f"### `{c}` ({typ[c]})", "", "| Kategorie | Nehod | Podíl |", "|---|---|---|"]
    r += [f"| {k} | {cislo(n)} | {procento(100 * n / len(matice))} |" for k, n in cetnost.items()]
    r.append("")

r += ["## Podíl těžkých následků podle kategorií (10 nejzajímavějších atributů)", "",
      "Kritérium výběru: nejvyšší Cramérovo V atributu s cílem `tezky_nasledek` (viz tabulka výše; cílové sloupce vynecháno). "
      "Je to popisná statistika – říká, který atribut cíl nejvíc rozlišuje, nikoli proč. Průměr v datech je "
      f"{procento(100 * tezky.mean())}.", ""]
for c in top10:
    g = matice.groupby(c, observed=True).agg(n=("id_nehody", "size"), tezke=("tezky_nasledek", lambda s: (s == "ano").sum()))
    r += [f"### `{c}` (V = {v_cil[c]:.3f})".replace(".", ","), "", "| Kategorie | Nehod | Těžký následek |", "|---|---|---|"]
    r += [f"| {k} | {cislo(x.n)} | {procento(100 * x.tezke / x.n, 2)} |" for k, x in g.iterrows()]
    r.append("")

vysoke_neznamo = {c: p for c, p in neznama_podil.items() if p >= 10}
r += ["## Iniciální zhodnocení", "",
      f"- **Nevyváženost cíle**: těžký následek má {cislo(tezkych)} z {cislo(len(matice))} nehod ({procento(100 * tezky.mean())}). "
      "Při hledání pravidel proto bude `conf` jen v jednotkách procent; vhodnější je zadávat `aad` / `lift` oproti průměru "
      "(např. 4ft kvantifikátor `aad` nebo `lift`) a dostatečnou `Base`. Počet usmrcení je malý "
      f"({cislo((matice['nasledek_kategorie'] == 'usmrcení').sum())} nehod).",
      "- **Atributy s ≥ 10 % neznámých hodnot**: "
      + (", ".join(f"`{c}` ({procento(p)})" for c, p in sorted(vysoke_neznamo.items(), key=lambda x: -x[1])) or "žádné") + ". "
      "Neznámá hodnota nechybí náhodně (viz [`data_model.md`](data_model.md), sekce Kategorizované sloupce), "
      "takže ji nelze jen vypustit bez ovlivnění výsledků.",
      f"- **Silně závislé dvojice atributů (Cramérovo V ≥ 0,5)**, které by se v úloze neměly kombinovat v ante i succ a jejichž pravidla budou částečně triviální:", ""]
r += ["  | Atribut 1 | Atribut 2 | V |", "  |---|---|---|"]
r += [f"  | `{a}` | `{b}` | {v:.2f} |".replace(".", ",") for v, a, b in silne]
if not silne:
    r.append("  | (žádné) | | |")
r += ["", "  Nejsilnější z ostatních dvojic: " + ", ".join(f"`{a}` × `{b}` ({v:.2f})".replace(".", ",") for v, a, b in dvojice[len(silne):len(silne) + 5]) + ".",
      "- `pricina_skupina` × `pricina_podskupina` je z konstrukce téměř deterministická (podskupina jen dělí jednu skupinu); "
      f"`denni_doba` × `viditelnost_kratce` souvisí přirozeně (den / noc), V = {cramer_v(matice['denni_doba'], matice['viditelnost_kratce']):.2f}".replace(".", ",") + ".",
      "- `den_v_tydnu` × `vikend` je totožná informace; do jedné úlohy dávejte jen jeden z nich.",
      f"- **Sníh**: `snih_kat` je z měření po nehodě (D+1), pro predikční úlohy použijte `snih_rano_kat`.", ""]
PROFIL.write_text("\n".join(r), encoding="utf-8")
print(f"profil: {PROFIL}")
print("\n=== Nejsilnější závislosti atributů (V) ===")
for v, a, b in dvojice[:8]:
    print(f"{a} × {b}: {v:.2f}")
print("\n=== 10 atributů s nejvyšším V k cíli ===")
for c in top10:
    print(f"{c}: {v_cil[c]:.3f}")

uloz_kontroly("11_ds_matrix", {
    "radku": len(matice), "atributu": len(atributy), "nan": pocet_na, "tezkych": tezkych,
    "atributy_nad_10_kategorii": nad_10, "slouceno": slouceno, "chyby": chyby,
})
if chyby:
    sys.exit(f"CHYBA kontrol: {', '.join(chyby)}")
print("kontroly v pořádku")
