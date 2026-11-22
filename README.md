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
| [ČÚZK – RÚIAN, vybraná data pro stát (SHP)](https://services.cuzk.cz/shp/stat/epsg-5514/) | Hranice okresů, krajů, obcí a dalších územních jednotek (polygony, EPSG:5514) | `data/raw/geo/` | ručně, viz [Stažení RÚIAN](#stažení-rúian-hranice-okresů) (250 MB, není v gitu) |

Všechna data jsou veřejná, anonymní a neobsahují osobní údaje.

## Struktura repozitáře

```
├── data/
│   ├── raw/            # surová data – needitovat ručně
│   │   ├── pcr/        #   Policie ČR (HTML tabulky s příponou .xls) + číselník
│   │   ├── chmi/       #   ČHMÚ (meta1.csv, stations.csv, daily/<prvek>/*.csv)
│   │   ├── csu/        #   ČSÚ (počet obyvatel okresů a obcí)
│   │   └── geo/        #   RÚIAN shapefile (není v gitu, viz níže)
│   ├── interim/        # výstupy ETL kroků (parquet, csv; není v gitu)
│   └── processed/      # finální datasety (není v gitu)
├── src/                # skripty 00–08 (jeden krok = jeden skript) + weather_params.py
├── notebooks/          # data science (CleverMiner, profilování)
├── powerbi/            # Power BI soubor (.pbix)
├── docs/               # datový slovník, reporty, log použití AI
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

Skripty 00–08 používají `pandas`, `pyarrow`, `openpyxl`, `geopandas` (s `pyogrio`) a `pyproj`
(vyzkoušeno s pandas 2.3.3, pyarrow 26, geopandas 1.2, pyproj 3.7). Ostatní balíčky
v `requirements.txt` jsou pro další kroky.

> **macOS + Python z python.org:** při chybě `CERTIFICATE_VERIFY_FAILED` spusť jednou
> `/Applications/Python 3.11/Install Certificates.command`.

## Stažení RÚIAN (hranice okresů)

Krok 08 potřebuje hranice okresů a krajů z RÚIAN. Zdroj: Zeměměřický úřad (ČÚZK), „Vybraná data RÚIAN
poskytovaná pro stát ve formátu SHP“ (souřadnicový systém S-JTSK, EPSG:5514). Archiv `1.zip` má asi
**250 MB** (po rozbalení asi 585 MB), proto **není v gitu** (`data/raw/geo/` je v `.gitignore`).

macOS / Linux:

```bash
mkdir -p data/raw/geo
curl -L -o data/raw/geo/1.zip https://services.cuzk.cz/shp/stat/epsg-5514/1.zip
unzip -q data/raw/geo/1.zip -d data/raw/geo/1
rm data/raw/geo/1.zip              # archiv už není potřeba
```

Windows (PowerShell):

```powershell
New-Item -ItemType Directory -Force data\raw\geo
Invoke-WebRequest https://services.cuzk.cz/shp/stat/epsg-5514/1.zip -OutFile data\raw\geo\1.zip
Expand-Archive data\raw\geo\1.zip -DestinationPath data\raw\geo\1
Remove-Item data\raw\geo\1.zip
```

Po rozbalení musí existovat soubory `OKRESY_P.shp` a `VUSC_P.shp` (včetně `.dbf`, `.shx`, `.prj`, `.cpg`);
skript je hledá rekurzivně v `data/raw/geo/`, na přesné cestě nezáleží. Z 12 vrstev (`OKRESY_P`, `VUSC_P`,
`OBCE_P`, `KATUZE_P`, …) se používají jen `OKRESY_P` (77 okresů, Praha jako jeden okres) a `VUSC_P` (14 krajů);
zbytek lze smazat, pokud je potřeba ušetřit místo. Stránka s odkazem ke stažení:
<https://services.cuzk.cz/shp/stat/epsg-5514/>.

## Reprodukce

Všechny příkazy se spouští z kořene repozitáře, v tomto pořadí. Výstupy do `data/interim/` se dají
kdykoli vygenerovat znovu.

| Krok | Příkaz | Co dělá | Výstup |
|---|---|---|---|
| – | ruční stažení | PČR a ČSÚ podle tabulky zdrojů; archiv PČR rozbalit do `data/raw/pcr/` (vznikne `data2025/`); RÚIAN podle návodu výše | `data/raw/pcr/`, `data/raw/csu/`, `data/raw/geo/` |
| 00 | `python src/00_inspect_raw.py > docs/raw_profile.txt` | přehled surových dat (soubory PČR jsou HTML tabulky, denní soubory ČHMÚ se jen shrnují) | `docs/raw_profile.txt` |
| 01 | `python src/01_download_chmi.py` | stažení ČHMÚ (jen existující soubory, řádky roku 2025; lze opakovat) | `data/raw/chmi/` |
| 02 | `python src/02_explore_pcr.py` | průzkum dat PČR a číselníku, generuje datový slovník (ručně psané sekce od „Rozhodnutí o čištění“ zachová) | `docs/data_dictionary.md` |
| 03 | `python src/03_load_pcr.py` | načtení 5 tabulek PČR (nehody, vozidla, následky, chodci, GPS) do parquetu | `data/interim/pcr_*.parquet` |
| 04 | `python src/04_clean_pcr.py` | čištění nehod, vozidel a GPS, čitelné názvy sloupců (`<název>_kod` + popisek), popisy sloupců v metadatech | `pcr_{nehody,vozidla,gps}_clean.parquet`, `column_map.csv` |
| 05 | `python src/05_coordinates.py` | převod S-JTSK → WGS84, příznak `gps_ok` | `pcr_nehody_geo.parquet` |
| 06 | `python src/06_load_chmi.py` | načtení stanic a denních dat ČHMÚ (dlouhý formát) | `chmi_stations.parquet`, `chmi_daily.parquet` |
| 07 | `python src/07_test_weather_timing.py` | empirický test časování denních prvků (posun dne), parametry v `src/weather_params.py` | `weather_timing_test.csv`, sekce v `docs/data_dictionary.md` |
| 07 | `python src/07_join_weather.py` | k nehodě nejbližší stanice s hodnotou do 30 km (po prvcích, s posunem dne) | `nehody_pocasi.parquet`, `docs/etl_report_weather.md` |
| 08 | `python src/08_join_territory.py` | přiřazení nehod k okresu (RÚIAN polygony) a počet obyvatel okresu (ČSÚ) | `nehody_uzemi.parquet`, `map_okres_pcr.csv` |

Kroky `07_test_weather_timing.py` a `07_join_weather.py` mají stejné číslo; test se pouští první.
Další kroky (typování, cílová proměnná, Power BI, data science) budou doplněny průběžně.

### Výstupní tabulky

Tabulky `pcr_nehody_geo`, `nehody_pocasi` a `nehody_uzemi` mají vždy 85 518 řádků (1 řádek = 1 nehoda)
a spojují se přes `id_nehody`. Parquet soubory mají u sloupců v metadatech schématu popis (`description`)
a u sloupců z PČR i původní kód (`pcr_column`); čtou se přes `pyarrow.parquet.read_schema`, `pandas` je
nezobrazuje. Mapování názvů sloupců je i v `data/interim/column_map.csv` a v `docs/data_dictionary.md`.

| Tabulka (`data/interim/`) | Obsah |
|---|---|
| `pcr_nehody_geo.parquet` | nehody: čas, kategoriální sloupce s kódem i popiskem, následky, škoda, souřadnice (`lat`, `lon`, `gps_ok`) |
| `pcr_vozidla_clean.parquet` | vozidla (klíč `id_nehody` + `id_vozidla`) |
| `nehody_pocasi.parquet` | teplota, srážky, sníh, vítr z nejbližší stanice (+ id stanice a vzdálenost v km) |
| `nehody_uzemi.parquet` | okres, kraj, počet obyvatel okresu, způsob přiřazení |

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
- **Okresy:** kód okresu je `LAU1_KOD` z RÚIAN (shodný s kódem ČSÚ); ČSÚ uvádí Prahu jen jako kraj `CZ010`.

## Poznámky ke gitu

Do gitu se necommitují:

- `data/raw/geo/` – RÚIAN shapefile (250 MB zipped, 585 MB rozbaleno), stažení podle návodu výše,
- `data/raw/chmi/daily/` – stažené denní soubory ČHMÚ (skript `01_download_chmi.py`),
- `data/interim/` a `data/processed/` – výstupy ETL (vygenerují skripty 03–08).

Při finálním odevzdání se přikládají v zipu spolu s repozitářem.

## Použití AI

Při práci je využíván LLM (Claude). Na co a jak byl použit (vstupy, výstupy, způsob ověření)
je průběžně zapisováno v [`docs/ai_log.md`](docs/ai_log.md).
