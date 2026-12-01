# Workflow – tok dat pipeline

Zjednodušený tok dat od zdrojů přes skripty `src/` do datového modelu pro Power BI a data science.
Podrobnosti ke každému kroku jsou v tabulce pod diagramem.

```mermaid
flowchart LR
    PCR[("Policie ČR<br/>HTML tabulky 2025")]
    CHMU[("ČHMÚ<br/>stanice + denní data")]
    GEO[("RÚIAN + ČSÚ<br/>okresy, obyvatelé")]

    S03["03 načtení PČR"] --> S04["04 čištění"] --> S05["05 souřadnice<br/>S-JTSK → WGS84"]
    S06["06 načtení ČHMÚ"] --> S07["07 počasí<br/>test časování + spojení"]
    S08["08 okresy<br/>prostorové spojení"]
    S09["09 datový model"]
    S10["10 validační report"]
    S11["11 matice pro DS"]

    PCR --> S03
    CHMU --> S06
    GEO --> S08
    S05 --> S07
    S05 --> S08
    S04 --> S09
    S05 --> S09
    S07 --> S09
    S08 --> S09
    S09 --> MODEL[("data/processed<br/>fact_* + dim_*")]
    MODEL --> PBI["Power BI"]
    MODEL --> S11 --> DS["Data science<br/>CleverMiner, modely"]
    S09 -.->|"checks_*.json"| S10 --> REPORT["docs/etl_report.md"]

    classDef zdroj fill:#e8f1fb,stroke:#2b6cb0,color:#1a365d
    classDef skript fill:#fff7e0,stroke:#b7791f,color:#5f370e
    classDef vystup fill:#f3e8fb,stroke:#6b46c1,color:#322659
    class PCR,CHMU,GEO zdroj
    class S03,S04,S05,S06,S07,S08,S09,S10,S11 skript
    class MODEL,PBI,DS,REPORT vystup
```

Kroky 03–11 spouští `python src/run_etl.py` (viz [README](../README.md)). Volitelné kroky mimo diagram:
**01** stáhne data ČHMÚ (vstup kroku 06), **02** udělá průzkum PČR a vygeneruje datový slovník.
Každý krok 03–09 ukládá kontrolní čísla do `data/interim/checks_<skript>.json`, ze kterých vzniká report v kroku 10.

## Kroky a hlavní operace

| Krok | Skript | Hlavní operace | Vstup | Výstup |
|---|---|---|---|---|
| 01 | `01_download_chmi.py` | stažení denních souborů ČHMÚ (jen existující, řádky roku 2025) – volitelně | opendata.chmi.cz | `data/raw/chmi/` |
| 02 | `02_explore_pcr.py` | průzkum tabulek PČR (kódování, klíče, kardinality), parsování číselníku, datový slovník – volitelně | `data/raw/pcr/` | `docs/data_dictionary.md` |
| 03 | `03_load_pcr.py` | načtení 5 HTML tabulek PČR do parquetu (text) | `data/raw/pcr/` | `pcr_*.parquet` |
| 04 | `04_clean_pcr.py` | čas (`hodina`, `cas_kvalita`), škoda (`skoda_*`), popisky kódů z číselníku, přejmenování sloupců | `pcr_*.parquet` | `pcr_*_clean.parquet`, `column_map.csv` |
| 05 | `05_coordinates.py` | ověření pořadí os, převod S-JTSK (EPSG:5514) → WGS84, `gps_ok` | `pcr_nehody_clean`, `pcr_gps_clean` | `pcr_nehody_geo.parquet` |
| 06 | `06_load_chmi.py` | načtení stanic (poslední poloha) a denních dat do dlouhého formátu, kontrola hodnot | `data/raw/chmi/` | `chmi_stations`, `chmi_daily` |
| 07 | `07_test_weather_timing.py` | empirický test časování denních prvků (D-1 / D / D+1, AUC), parametry v `weather_params.py` | geo + ČHMÚ | `weather_timing_test.csv` |
| 07 | `07_join_weather.py` | nejbližší stanice s hodnotou pro posunutý den (EPSG:5514, do 30 km) po prvcích | geo + ČHMÚ + test | `nehody_pocasi.parquet`, `etl_report_weather.md` |
| 08 | `08_join_territory.py` | prostorové spojení bodů s polygony okresů, ověření podle PČR, obyvatelé okresů (ČSÚ) | geo + `data/raw/geo/okresy` + ČSÚ | `nehody_uzemi`, `okresy_ciselnik`, `map_okres_pcr.csv` |
| 09 | `09_build_model.py` | hvězdicové schéma, agregace z vozidel a osob, cílové proměnné, `dim_datum` se svátky | všechny mezivýstupy | `data/processed/*.parquet`, `*.csv`, `data_model.md` |
| 10 | `10_validation_report.py` | sestavení reportu z `checks_*.json`, porovnání s oficiálními čísly PČR | `checks_*.json` | `docs/etl_report.md` |
| 11 | `11_ds_matrix.py` | výběr kategoriálních atributů, slučování řídkých kategorií, ordered Categorical | `fact_nehoda`, `dim_datum`, `dim_okres` | `data/processed/ds_matrix.*`, `docs/ds_profile.md` |

Kroky `07_test_weather_timing.py` a `07_join_weather.py` mají stejné číslo; test se spouští první (spojení čte jeho výsledek).

## Datový model

```mermaid
erDiagram
    dim_datum ||--o{ fact_nehoda : "datum"
    dim_okres ||--o{ fact_nehoda : "okres_kod"
    dim_stanice ||--o{ fact_nehoda : "station_id (7 sloupců *_stanice)"
    fact_nehoda ||--o{ fact_vozidlo : "id_nehody"
    fact_nehoda ||--o{ fact_osoba : "id_nehody"
    fact_vozidlo ||--o{ fact_osoba : "klic_vozidla (bez chodců)"
```

Popis tabulek, klíčů a sloupců je v [`data_model.md`](data_model.md), kontroly pipeline v [`etl_report.md`](etl_report.md).
