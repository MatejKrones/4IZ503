# Dopravní nehody v ČR – za jakých okolností končí nehoda těžkými následky?

Individuální projekt do předmětu **4IZ503 Projektový seminář** (FIS VŠE, ZS 2026/27).
Autor: Matěj Krones

Projekt kombinuje data Policie ČR o dopravních nehodách s denními meteorologickými daty ČHMÚ,
územními daty RÚIAN (okresy) a demografickými daty ČSÚ. Část BI je v Power BI, část data science
v Pythonu (CleverMiner a další interpretovatelné metody).

## Datové zdroje

| Zdroj | Obsah | Kde v repozitáři | Jak získat |
|---|---|---|---|
| [Policie ČR – statistiky dopravní nehodovosti 2025](https://policie.gov.cz/statistiky-dopravni-nehodovosti-za-rok-2025) | Záznamy o nehodách 2025 + číselník položek formuláře | `data/raw/pcr/` | ručně: [data 2025 (RAR)](https://policie.gov.cz/documents/data2025?disposition=attachment), [položky formuláře (XLSX)](https://policie.gov.cz/documents/polozkyformularewebaktualizace-2?disposition=attachment) |
| [ČHMÚ – otevřená klimatologická data](https://opendata.chmi.cz/meteorology/climate/historical_csv/) | Metadata stanic + denní teplota, srážky, sníh, vítr za rok 2025 | `data/raw/chmi/` | skriptem `src/01_download_chmi.py` |
| [ČSÚ – počet obyvatel v obcích k 1. 1. 2025](https://csu.gov.cz/produkty/pocet-obyvatel-v-obcich-rlm0s92pwn) | Počet obyvatel okresů a krajů (`1300722501.xlsx`) a obcí (`1300722503.xlsx`) | `data/raw/csu/` | ručně (XLSX za okresy a za obce) |
| [ČÚZK – RÚIAN, vybraná data pro stát (SHP)](https://services.cuzk.cz/shp/stat/epsg-5514/) | Hranice okresů, krajů, obcí a dalších územních jednotek (polygony, EPSG:5514) | `data/raw/geo/` | vrstva okresů je v gitu (`data/raw/geo/okresy/`); celý archiv (250 MB, není v gitu) viz [Stažení RÚIAN](#stažení-rúian-hranice-okresů) |

Všechna data jsou veřejná, anonymní a neobsahují osobní údaje.

## Struktura repozitáře

```
├── data/
│   ├── raw/            # surová data – needitovat ručně
│   │   ├── pcr/        #   Policie ČR (HTML tabulky s příponou .xls) + číselník
│   │   ├── chmi/       #   ČHMÚ (meta1.csv, stations.csv, daily/<prvek>/*.csv)
│   │   ├── csu/        #   ČSÚ (počet obyvatel okresů a obcí)
│   │   └── geo/        #   RÚIAN: okresy/ (v gitu), zbytek archivu 1/ (není v gitu, viz níže)
│   ├── interim/        # výstupy ETL kroků (parquet, csv; není v gitu)
│   └── processed/      # datový model – hvězdicové schéma, parquet + CSV (není v gitu)
├── src/                # skripty 00–10 (jeden krok = jeden skript), run_etl.py, weather_params.py, etl_checks.py
├── notebooks/          # data science (CleverMiner, profilování)
├── powerbi/            # Power BI soubor (.pbix)
├── docs/               # datový slovník, reporty, diagram workflow, log použití AI
├── requirements.txt
└── README.md
```

## Instalace

Požadavky: Python 3.11+, 7-Zip / `unar` (rozbalení RAR), Power BI Desktop.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Skripty 00–10 používají `pandas`, `pyarrow`, `openpyxl`, `geopandas` (s `pyogrio`) a `pyproj`
(vyzkoušeno s pandas 2.3.3, pyarrow 26, geopandas 1.2, pyproj 3.7). Balíčky pro další kroky
(`cleverminer`, `ydata-profiling`, `jupyter`) jsou v `requirements.txt` zakomentované; odkomentuj je, až budou potřeba.

> **macOS + Python z python.org:** při chybě `CERTIFICATE_VERIFY_FAILED` spusť jednou
> `/Applications/Python 3.11/Install Certificates.command`.

## Stažení RÚIAN (hranice okresů)

Krok 08 potřebuje hranice okresů z RÚIAN. **Vrstva okresů (`OKRESY_P.*`, 13 MB) je součástí repozitáře**
v `data/raw/geo/okresy/`, takže pro reprodukci projektu se nic stahovat nemusí.

Celý archiv RÚIAN (Zeměměřický úřad, ČÚZK, „Vybraná data RÚIAN poskytovaná pro stát ve formátu SHP“, S-JTSK,
EPSG:5514) má asi **250 MB** (po rozbalení asi 585 MB), proto **není v gitu** (`data/raw/geo/` je v `.gitignore`
kromě složky `okresy/`). Je potřeba jen k aktualizaci vrstvy okresů nebo pro jiné vrstvy (obce, kraje, katastry).

macOS / Linux:

```bash
mkdir -p data/raw/geo
curl -L -o data/raw/geo/1.zip https://services.cuzk.cz/shp/stat/epsg-5514/1.zip
unzip -q data/raw/geo/1.zip -d data/raw/geo/1
rm data/raw/geo/1.zip                                   # archiv už není potřeba
mkdir -p data/raw/geo/okresy && cp data/raw/geo/1/OKRESY_P.* data/raw/geo/okresy/   # aktualizace vrstvy okresů
```

Windows (PowerShell):

```powershell
New-Item -ItemType Directory -Force data\raw\geo
Invoke-WebRequest https://services.cuzk.cz/shp/stat/epsg-5514/1.zip -OutFile data\raw\geo\1.zip
Expand-Archive data\raw\geo\1.zip -DestinationPath data\raw\geo\1
Remove-Item data\raw\geo\1.zip
New-Item -ItemType Directory -Force data\raw\geo\okresy; Copy-Item data\raw\geo\1\OKRESY_P.* data\raw\geo\okresy\
```

Archiv obsahuje 12 vrstev (`OKRESY_P`, `VUSC_P`, `OBCE_P`, `KATUZE_P`, …); projekt používá jen `OKRESY_P`
(77 okresů, Praha jako jeden okres). Názvy krajů se berou z ČSÚ podle kódu NUTS 3 okresu, vrstva `VUSC_P` se
nepoužívá. Stránka se stažením: <https://services.cuzk.cz/shp/stat/epsg-5514/>.

## Reprodukce

Všechny příkazy se spouští z kořene repozitáře. Po ručním stažení dat (PČR, ČSÚ) stačí **jeden příkaz**:

```bash
python src/run_etl.py              # kroky 03–11 (asi 20 s), při chybě skončí
python src/run_etl.py --download   # nejdřív krok 01 (stažení ČHMÚ)
python src/run_etl.py --quiet      # výstup kroků jen při chybě
```

Na konci vypíše dobu běhu kroků a seznam souborů v `data/processed/`. Kroky jde spouštět i jednotlivě, v pořadí podle
tabulky; výstupy do `data/interim/` a `data/processed/` se dají kdykoli vygenerovat znovu (po smazání obou složek
vzniknou stejná data a stejná kontrolní čísla). Diagram toku dat je v [`docs/workflow.md`](docs/workflow.md).

| Krok | Příkaz | Co dělá | Výstup |
|---|---|---|---|
| – | ruční stažení | PČR a ČSÚ podle tabulky zdrojů; archiv PČR rozbalit do `data/raw/pcr/` (vznikne `data2025/`); RÚIAN podle návodu výše | `data/raw/pcr/`, `data/raw/csu/`, `data/raw/geo/` |
| 00 | `python src/00_inspect_raw.py > docs/raw_profile.txt` | přehled surových dat (soubory PČR jsou HTML tabulky, denní soubory ČHMÚ se jen shrnují) | `docs/raw_profile.txt` |
| 01 | `python src/01_download_chmi.py` | stažení ČHMÚ (jen existující soubory, řádky roku 2025; lze opakovat) | `data/raw/chmi/` |
| 02 | `python src/02_explore_pcr.py` | průzkum dat PČR a číselníku, generuje datový slovník (ručně psané sekce od „Rozhodnutí o čištění“ zachová) | `docs/data_dictionary.md` |
| 03 | `python src/03_load_pcr.py` | načtení 5 tabulek PČR (nehody, vozidla, následky, chodci, GPS) do parquetu | `data/interim/pcr_*.parquet` |
| 04 | `python src/04_clean_pcr.py` | čištění nehod, vozidel a GPS, čitelné názvy sloupců všech 5 tabulek PČR (`<název>_kod` + popisek), popisy sloupců v metadatech | `pcr_{nehody,vozidla,nasledky,chodci,gps}_clean.parquet`, `column_map.csv` |
| 05 | `python src/05_coordinates.py` | převod S-JTSK → WGS84, příznak `gps_ok` | `pcr_nehody_geo.parquet` |
| 06 | `python src/06_load_chmi.py` | načtení stanic a denních dat ČHMÚ (dlouhý formát) | `chmi_stations.parquet`, `chmi_daily.parquet` |
| 07 | `python src/07_test_weather_timing.py` | empirický test časování denních prvků (posun dne), parametry v `src/weather_params.py` | `weather_timing_test.csv`, sekce v `docs/data_dictionary.md` |
| 07 | `python src/07_join_weather.py` | k nehodě nejbližší stanice s hodnotou do 30 km (po prvcích, s posunem dne) | `nehody_pocasi.parquet`, `docs/etl_report_weather.md` |
| 08 | `python src/08_join_territory.py` | přiřazení nehod k okresu (polygony z `data/raw/geo/okresy/`), počet obyvatel okresu (ČSÚ), kontrola počtů podle krajů | `nehody_uzemi.parquet`, `okresy_ciselnik.parquet`, `map_okres_pcr.csv` |
| 09 | `python src/09_build_model.py` | datový model (hvězdicové schéma) pro Power BI a data science | `data/processed/*.parquet` a `*.csv`, `docs/data_model.md` |
| 10 | `python src/10_validation_report.py` | validační report pipeline z kontrolních čísel kroků (počty záznamů, úspěšnost spojení, oficiální čísla PČR) | `docs/etl_report.md` |
| 11 | `python src/11_ds_matrix.py` | datová matice pro CleverMiner (jen kategoriální sloupce, pořadové jako ordered Categorical) a její profil | `data/processed/ds_matrix.parquet` a `.csv`, `docs/ds_profile.md` |
| 12 | `python src/12_4ft_cont_table.py` | úloha 1: 4ft-Miner, kombinace okolností s aspoň dvojnásobným podílem těžkých následků; úloha 2: kontingenční tabulka k ověření pravidla o rychlosti (mimo `run_etl.py`) | výpis v terminálu |
| 13 | `python src/13_4ft_vulnerable.py` | úloha 3: 4ft-Miner pro nehody s motocyklem, chodcem a cyklistou (mimo `run_etl.py`) | výpis v terminálu |
| 14 | `python src/14_cf_miner.py` | úloha 4: CF-Miner, kde se mění rozložení následků nehod (mimo `run_etl.py`) | výpis v terminálu |
| 15 | `python src/15_sd4ft.py` | úloha 5: SD4ft-Miner, za jakých okolností Praha bezpečnější není (mimo `run_etl.py`) | výpis v terminálu |
| 16 | `python src/16_decision_tree.py` | úloha 6: rozhodovací strom (varianty A a B, listy s podíly těžkých; mimo `run_etl.py`) | výpis v terminálu |
| 17 | `python src/17_logit.py` | úloha 7: logistická regrese (OR s intervaly, srovnání se stromem A; mimo `run_etl.py`) | `docs/logit_or.csv`, `docs/img/logit_or.png` |

Kroky `07_test_weather_timing.py` a `07_join_weather.py` mají stejné číslo; test se pouští první. Každý krok 03–09 ukládá svá kontrolní
čísla do `data/interim/checks_<skript>.json` (`src/etl_checks.py`), ze kterých krok 10 sestaví report; krok 10 skončí chybou, pokud
některá kontrola nesedí.
Další kroky (Power BI, data science) budou doplněny průběžně.

### Mezivýstupy a datový model

Tabulky v `data/interim/` (`pcr_nehody_geo`, `nehody_pocasi`, `nehody_uzemi`) mají vždy 85 518 řádků (1 řádek = 1 nehoda)
a spojují se přes `id_nehody`. Parquet soubory mají u sloupců v metadatech schématu popis (`description`) a u sloupců
z PČR i původní kód (`pcr_column`); čtou se přes `pyarrow.parquet.read_schema`, `pandas` je nezobrazuje. Mapování názvů
sloupců je i v `data/interim/column_map.csv` a v `docs/data_dictionary.md`.

Finální datový model je v `data/processed/` (parquet a CSV v UTF-8), podrobný popis tabulek, klíčů a sloupců
v [`docs/data_model.md`](docs/data_model.md):

| Tabulka | Řádků | Obsah |
|---|---|---|
| `fact_nehoda` | 85 518 | 1 řádek = 1 nehoda: čas, okres, atributy, následky, škoda, počasí, souřadnice, agregace z vozidel a osob, cíl `tezky_nasledek` a `nasledek_kategorie` |
| `fact_vozidlo` | 142 709 | vozidla (klíč `klic_vozidla`, cizí klíč `id_nehody`) |
| `fact_osoba` | 150 857 | osoby ve vozidlech (147 686) a chodci (3 171) s rolí osoby |
| `dim_datum` | 365 | dny roku 2025: den v týdnu, víkend, měsíc, roční období, státní svátek |
| `dim_okres` | 77 | okres, kraj, počet obyvatel (nehody na 100 tisíc obyvatel se počítají v Power BI) |
| `dim_stanice` | 720 | stanice ČHMÚ použité u nehod |

## Reporty a dokumentace

| Soubor | Obsah |
|---|---|
| [`docs/etl_report.md`](docs/etl_report.md) | validace pipeline: počty záznamů přes kroky, úspěšnost spojení (GPS, počasí, okresy), oficiální čísla PČR, AUC testu časování |
| [`docs/workflow.md`](docs/workflow.md) | diagram toku dat (Mermaid) a přehled kroků |
| [`docs/data_dictionary.md`](docs/data_dictionary.md) | datový slovník PČR, rozhodnutí o čištění, časování počasí, okresy, mapování názvů sloupců |
| [`docs/data_model.md`](docs/data_model.md) | tabulky datového modelu, klíče, sloupce a pravidla odvozených sloupců |
| [`docs/etl_report_weather.md`](docs/etl_report_weather.md) | spojení počasí s nehodami (parametry, pokrytí, vzdálenosti) |
| [`docs/raw_profile.txt`](docs/raw_profile.txt) | přehled surových dat (krok 00) |

## Důležitá rozhodnutí o datech

Podrobně a s čísly v [`docs/data_dictionary.md`](docs/data_dictionary.md) (sekce „Rozhodnutí o čištění“,
„Rozhodnutí – časování počasí ČHMÚ“ a „Mapování názvů sloupců“) a v [`docs/etl_report_weather.md`](docs/etl_report_weather.md).

- **Čas nehody:** `p2b` má dva vzory neplatných hodnot (minuta 60, hodina 25); sloupce `hodina` a `cas_kvalita`.
- **Škoda:** `p14*100` je už v Kč (součet 8 346,9 mil. Kč); `p53` je ve stokorunách.
- **Souřadnice:** sloupec `e` je osa východ a `d` osa sever v EPSG:5514 (číselník je označuje opačně).
- **Kraj `p4a`:** číselník krajů PČR nebyl nalezen; přiřazení kódů ke krajům je odvozeno z dat a ověřeno
  polygony okresů (99,4–100 % nehod každého kódu leží ve správném kraji).
- **Počasí:** hodnota ČHMÚ s datem D platí pro nehodu ze dne D; u srážek se před 8:00 používá D-1,
  sníh je ve dvou verzích (`snih_cm` pro popis, `snih_rano_cm` bez informace z budoucnosti pro predikci).
  Vítr (`vitr_max`) je slabě ověřený (jen 70 nehod nárazového větru).
- **Okresy:** kód okresu je `LAU1_KOD` z RÚIAN (shodný s kódem ČSÚ); ČSÚ uvádí Prahu jen jako kraj `CZ010`. Okres nehody
  se určuje podle polygonu (kód okresu PČR nejspíš označuje policejní územní odbor, který může pokrývat více okresů).
- **Počty nehod podle krajů** podle kódu `p4a` se shodují s oficiálními počty PČR za rok 2025 ve všech 14 krajích.

## Poznámky ke gitu

Do gitu se necommitují:

- `data/raw/geo/` kromě `data/raw/geo/okresy/` – RÚIAN shapefile (250 MB zipped, 585 MB rozbaleno), stažení podle návodu výše,
- `data/raw/chmi/daily/` – stažené denní soubory ČHMÚ (skript `01_download_chmi.py`),
- `data/interim/` a `data/processed/` – výstupy ETL a datový model (vygeneruje `python src/run_etl.py`).

Při finálním odevzdání se přikládají v zipu spolu s repozitářem.

## Použití AI

Při práci je využíván LLM (Claude). Na co a jak byl použit (vstupy, výstupy, způsob ověření)
je průběžně zapisováno v [`docs/ai_log.md`](docs/ai_log.md).
