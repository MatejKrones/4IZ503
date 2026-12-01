# Workflow – tok dat pipeline

Diagram toku dat od zdrojů přes skripty `src/01–10` a mezivýstupy (`data/interim`) do datového modelu (`data/processed`)
pro Power BI a data science. Všechny kroky 03–11 spouští `python src/run_etl.py` (viz [README](../README.md)).
Kroky 01 (stažení ČHMÚ) a 02 (průzkum a datový slovník) jsou volitelné.

```mermaid
flowchart LR
    subgraph ZDROJE["Zdroje (data/raw)"]
        PCR[("Policie ČR<br/>5 HTML tabulek nehod 2025<br/>+ číselník Položky formuláře")]
        CHMU[("ČHMÚ<br/>metadata stanic<br/>+ denní data T, TMA, TMI, SRA, SCE, Fmax")]
        CSU[("ČSÚ<br/>počet obyvatel<br/>okresů a obcí 1. 1. 2025")]
        RUIAN[("RÚIAN (ČÚZK)<br/>hranice okresů<br/>OKRESY_P, EPSG:5514")]
    end

    subgraph SKRIPTY["Skripty (src)"]
        S01["01 download_chmi<br/>stažení denních dat ČHMÚ<br/>(volitelně, --download)"]
        S02["02 explore_pcr<br/>průzkum, kódování, vazby<br/>(volitelně)"]
        S03["03 load_pcr<br/>načtení HTML tabulek PČR<br/>do parquetu"]
        S04["04 clean_pcr<br/>čištění: čas, škoda, kódy mimo číselník<br/>čitelné názvy a popisky kódů"]
        S05["05 coordinates<br/>převod S-JTSK na WGS84<br/>příznak gps_ok"]
        S06["06 load_chmi<br/>načtení stanic a denních dat<br/>do dlouhého formátu"]
        S07T["07 test_weather_timing<br/>test časování D-1 / D / D+1<br/>podle AUC"]
        S07J["07 join_weather<br/>nejbližší stanice s hodnotou<br/>do 30 km, posun dne"]
        S08["08 join_territory<br/>prostorové spojení s okresy<br/>+ obyvatelé okresů"]
        S09["09 build_model<br/>hvězdicové schéma<br/>agregace, cíl modelu"]
        S10["10 validation_report<br/>kontroly a report"]
    end

    subgraph INTERIM["data/interim"]
        I03[("pcr_*.parquet")]
        I04[("pcr_*_clean.parquet<br/>column_map.csv")]
        I05[("pcr_nehody_geo.parquet")]
        I06[("chmi_stations.parquet<br/>chmi_daily.parquet")]
        I07T[("weather_timing_test.csv")]
        I07J[("nehody_pocasi.parquet")]
        I08[("nehody_uzemi.parquet<br/>okresy_ciselnik.parquet<br/>map_okres_pcr.csv")]
        CHK[("checks_*.json<br/>kontrolní čísla kroků")]
    end

    subgraph PROCESSED["data/processed (datový model)"]
        FACT[("fact_nehoda<br/>fact_vozidlo<br/>fact_osoba")]
        DIM[("dim_datum<br/>dim_okres<br/>dim_stanice")]
    end

    DOCS["docs: data_dictionary.md<br/>data_model.md, etl_report.md<br/>etl_report_weather.md"]
    PBI["Power BI<br/>vizualizace, nehody na 100 tis. obyvatel"]
    DS["Data science (notebooks)<br/>CleverMiner, interpretovatelné modely"]

    CHMU -. "stažení z opendata.chmi.cz" .-> S01
    S01 --> CHMU
    PCR --> S02
    S02 --> DOCS
    PCR --> S03 --> I03 --> S04 --> I04 --> S05 --> I05
    CHMU --> S06 --> I06
    I06 --> S07T --> I07T
    I05 --> S07J
    I06 --> S07J
    I07T --> S07J
    S07J --> I07J
    I05 --> S08
    RUIAN --> S08
    CSU --> S08
    S08 --> I08
    I04 --> S09
    I05 --> S09
    I06 --> S09
    I07J --> S09
    I08 --> S09
    S09 --> FACT
    S09 --> DIM
    S03 -.-> CHK
    S04 -.-> CHK
    S05 -.-> CHK
    S06 -.-> CHK
    S07T -.-> CHK
    S07J -.-> CHK
    S08 -.-> CHK
    S09 -.-> CHK
    CHK --> S10 --> DOCS
    FACT --> PBI
    DIM --> PBI
    FACT --> DS
    DIM --> DS

    classDef zdroj fill:#e8f1fb,stroke:#2b6cb0,color:#1a365d
    classDef skript fill:#fff7e0,stroke:#b7791f,color:#5f370e
    classDef data fill:#eef7ee,stroke:#2f855a,color:#1c4532
    classDef vystup fill:#f3e8fb,stroke:#6b46c1,color:#322659
    class PCR,CHMU,CSU,RUIAN zdroj
    class S01,S02,S03,S04,S05,S06,S07T,S07J,S08,S09,S10 skript
    class I03,I04,I05,I06,I07T,I07J,I08,CHK,FACT,DIM data
    class DOCS,PBI,DS vystup
```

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
Každý krok 03–09 ukládá kontrolní čísla do `data/interim/checks_<skript>.json` (pomocný modul `etl_checks.py`).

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
