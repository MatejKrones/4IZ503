# Dopravní nehody v ČR – za jakých okolností končí nehoda těžkými následky?

Individuální projekt do předmětu **4IZ503 Projektový seminář** (FIS VŠE, ZS 2026/27).
Autor: Matěj Krones

Projekt kombinuje data Policie ČR o dopravních nehodách s denními meteorologickými daty ČHMÚ
a demografickými daty ČSÚ. Část BI je v Power BI, část data science v Pythonu (CleverMiner
a další interpretovatelné metody).

## Datové zdroje

| Zdroj | Obsah | Kde v repozitáři | Jak získat |
|---|---|---|---|
| [Policie ČR – statistiky dopravní nehodovosti 2025](https://policie.gov.cz/statistiky-dopravni-nehodovosti-za-rok-2025) | Záznamy o nehodách 2025 + číselník položek formuláře | `data/raw/pcr/` | ručně: [data 2025 (RAR)](https://policie.gov.cz/documents/data2025?disposition=attachment), [položky formuláře (XLSX)](https://policie.gov.cz/documents/polozkyformularewebaktualizace-2?disposition=attachment) |
| [ČHMÚ – otevřená klimatologická data](https://opendata.chmi.cz/meteorology/climate/historical_csv/) | Metadata stanic + denní teplota, srážky, sníh, vítr za rok 2025 | `data/raw/chmi/` | skriptem `src/01_download_chmi.py` |
| [ČSÚ – počet obyvatel v obcích k 1. 1. 2025](https://csu.gov.cz/produkty/pocet-obyvatel-v-obcich-rlm0s92pwn) | Počet obyvatel okresů a obcí | `data/raw/csu/` | ručně (XLSX za okresy a za obce) |

Všechna data jsou veřejná, anonymní a neobsahují osobní údaje.

## Struktura repozitáře

```
├── data/
│   ├── raw/            # surová data (pcr, chmi, csu) – needitovat ručně
│   └── processed/      # výstupy ETL (není v gitu)
├── src/                # skripty pro stažení a ETL
├── notebooks/          # data science (CleverMiner, profilování)
├── powerbi/            # Power BI soubor (.pbix)
├── docs/               # profily dat, kontrolní reporty, log použití AI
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

> **macOS + Python z python.org:** při chybě `CERTIFICATE_VERIFY_FAILED` spusť jednou
> `/Applications/Python 3.11/Install Certificates.command`.

## Reprodukce

Všechny příkazy se spouští z kořene repozitáře.

1. **Policie ČR a ČSÚ** – stáhnout ručně podle tabulky výše; archiv PČR rozbalit do `data/raw/pcr/`.
2. **ČHMÚ** – `python src/01_download_chmi.py`
   Stáhne jen soubory, které na portálu existují, a z každého ponechá řádky roku 2025.
   Lze pouštět opakovaně – stažené soubory přeskočí.
3. **Kontrola surových dat** – `python src/00_inspect_raw.py > docs/raw_profile.txt`

Další kroky (ETL, Power BI, data science) budou doplněny průběžně.

## Stav projektu

- [x] Fáze 1 – repozitář a získání dat
- [ ] Fáze 2 – ETL a datové pumpy (spojení zdrojů, kontrola počtů záznamů)
- [ ] Fáze 3 – datový model a dashboard v Power BI
- [ ] Fáze 4 – příprava dat pro data science (kategorizace, profilování)
- [ ] Fáze 5 – úlohy data science (4ft-Miner, CF-Miner, SD4ft-Miner, prediktivní model / kontingenční tabulky)
- [ ] Fáze 6 – souhrn znalostí a doporučení
- [ ] Fáze 7 – finální prezentace a odevzdání (do 18. 12. 2026)

## Poznámky ke gitu

Do gitu se necommitují stažené denní soubory ČHMÚ (`data/raw/chmi/daily/`) a výstupy ETL
(`data/processed/`) – obojí se dá kdykoli vygenerovat znovu skripty. Při finálním odevzdání
se přikládají v zipu spolu s repozitářem.

## Použití AI

Při práci je využíván LLM (Claude). Na co a jak byl použit (vstupy, výstupy, způsob ověření)
je průběžně zapisováno v [`docs/ai_log.md`](docs/ai_log.md).
