# Power BI – poznámky k BI části

Report: `powerbi/` (Power BI Desktop, verze z října 2026). Data se načítají z výstupů ETL v `data/processed/` (parquet).

## Prostředí a načtení dat

- Power BI Desktop běží jen na Windows, práce probíhala ve virtuálním stroji (UTM) na macOS.
- Cesta k datům je v parametru `DataPath` (Domů → Upravit parametry). Při aktualizaci dat jinde stačí změnit tento parametr.
- Každá tabulka se načítá prázdným dotazem v Power Query:

```
let
    Zdroj = Parquet.Document(File.Contents(DataPath & "\fact_nehoda.parquet"))
in
    Zdroj
```

## Datový model

| Tabulka | Řádků | Role |
|---|---|---|
| `Fact_nehoda` | 85 518 | fakt, 1 řádek = 1 nehoda |
| `Fact_vozidlo` | 142 709 | detail, vozidla nehody |
| `Fact_osoba` | 150 857 | detail, osoby ve vozidlech a chodci |
| `Dim_datum` | 365 | kalendář 2025 |
| `Dim_okres` | 77 | okresy a kraje (RÚIAN), počet obyvatel (ČSÚ) |
| `_Míry` | – | tabulka měr |

Vztahy (všechny 1:N, jednosměrný filtr):

| Z (1) | Na (N) | Klíč |
|---|---|---|
| `Dim_datum` | `Fact_nehoda` | `datum` |
| `Dim_okres` | `Fact_nehoda` | `okres_kod` |
| `Fact_nehoda` | `Fact_vozidlo` | `id_nehody` |
| `Fact_nehoda` | `Fact_osoba` | `id_nehody` |

- `Fact_osoba` je napojená jen na nehodu, ne na vozidlo, aby v modelu nevznikla nejednoznačná cesta filtrů.
- `dim_stanice` z ETL se do reportu nenačítá. Stanice slouží jen k ověření spojení s počasím (viz `docs/etl_report.md`).
- Technické sloupce (`*_kod`, `*_poradi`, `id_*`, `klic_*`, ID a vzdálenosti meteostanic) jsou skryté. Zůstávají v modelu kvůli vztahům a řazení.
- Kategorie s přirozeným pořadím se řadí podle sloupce `<nazev>_poradi`: denní doba, teplota, srážky, sníh, stáří vozidla, viditelnost, dny v týdnu a měsíce.

## Míry

| Míra | Definice | Formát |
|---|---|---|
| Nehody | `COUNTROWS ( fact_nehoda )` | `#,0` |
| Usmrceno, Těžce zraněno, Lehce zraněno | součet osob z `fact_nehoda` | `#,0` |
| Nehody s těžkým následkem | nehody s `tezky_nasledek = TRUE` | `#,0` |
| Podíl těžkých následků | Nehody s těžkým následkem / Nehody | `0.0 %` |
| Usmrceno na 1 000 nehod | Usmrceno / Nehody × 1 000 | `0.0` |
| Obyvatelé | součet `dim_okres[obyvatele]` | `#,0` |
| Nehody na 100 tis. obyv. | Nehody / Obyvatelé × 100 000 | `#,0` |
| Podíl nehod s alkoholem | nehody s `alkohol_vinik = "ano"` / Nehody | `0.0 %` |
| Pokrytí času nehody | nehody se známou hodinou / Nehody | `0.0 %` |
| Škoda (mil. Kč) | `skoda_kc` / 1 000 000 | `#,0.0` |

**Kontrola proti oficiální statistice PČR za rok 2025** (bez filtrů):

| Míra | Report | PČR |
|---|---|---|
| Nehody | 85 518 | 85 518 |
| Usmrceno | 421 | 421 |
| Těžce zraněno | 1 647 | 1 647 |
| Škoda | 8 346,9 mil. Kč | 8 346,9 mil. Kč |

## Stránky reportu

Průřezy kraje a lokality (v obci / mimo obec) jsou synchronizované mezi všemi stránkami a umožňují výběr více hodnot.

1. **Přehled – kde se nehody stávají a kde končí nejhůř.** Průřezy kraj, lokalita a měsíc. Karta KPI: nehody, usmrcení, těžce zranění, podíl těžkých následků a škoda. Graf smrtnosti podle krajů (usmrcení na 1 000 nehod). Mapa nehod s usmrcením nebo těžkým zraněním. Tabulka okresů (nehody, nehody na 100 tis. obyvatel, podíl těžkých následků).
2. **Čas – kdy se nehody stávají.** Karta pokrytí času. Kombinovaný graf podle měsíce: počet nehod jako sloupce, podíl těžkých následků jako čára na vedlejší ose. Matice den v týdnu × denní doba s barevným přechodem podle podílu těžkých následků. Počet nehod podle denní doby.
3. **Příčiny a podmínky – co zvyšuje riziko těžkého následku.** Podíl těžkých následků podle skupiny příčin, viditelnosti, druhu komunikace, stavu povrchu, teploty, srážek a alkoholu u viníka.

Vzhled určuje vlastní motiv (`StaticResources/RegisteredResources/DopravniNehody.json`). Barvy mají význam: červená znamená ukazatele těžkých následků, ostatní grafy mají každý vlastní barvu, aby byly od sebe odlišitelné.

## Problémy při tvorbě reportu a jejich řešení

| Problém | Řešení |
|---|---|
| Kopírování parquetu ze sdílené složky VM selhalo s chybou 0x800700DF. Klient WebDAV ve Windows má limit 50 MB na soubor. | Limit zvýšen v registru (`WebClient\Parameters\FileSizeLimitInBytes`). Data se kopírují na lokální disk VM a cesta se nastavuje parametrem `DataPath`. |
| Konektor Parquet v Power BI vyžaduje URL. | Načtení přes prázdný dotaz `Parquet.Document(File.Contents(...))` s parametrem cesty. |
| Karty zaokrouhlovaly počty na tisíce (85 518 → „86 tis.“). | Formáty nastavené přímo na mírách (`#,0`, `0.0 %`), které platí ve všech vizuálech. |
| Podíly se zobrazovaly jako desetinná čísla (0,053). | Formát `0.0 %` na mírách podílů. |
| Kategorie se řadily abecedně (např. „dopoledne, neznámá, noc…“), takže grafy nedávaly smysl. | Pořadové sloupce `<nazev>_poradi` z ETL a nastavení *Seřadit podle sloupce*. |
| Malé kategorie zkreslují podíly. Např. při filtru „noc“ vycházela nahoře viditelnost „den, nezhoršená“ s několika desítkami nehod. | Filtr vizuálu *Nehody ≥ 100* u grafů příčin, viditelnosti, druhu komunikace a stavu povrchu. Počet nehod je v tooltipu. |
| Kategorie „neznámá“ u teploty (4 nehody, z toho 1 těžká = 25 %) přebila měřítko grafu. | Kategorie „neznámá“ u teploty a srážek je vyloučená filtrem vizuálu, výjimka je uvedená v nadpisu grafu. |
| Dlouhé popisky viditelnosti z číselníku PČR se v grafu ořezávaly. | V ETL přidán sloupec `viditelnost_kratce`. |
| Část nehod v denní době „noc“ (0–5 h) má zapsanou viditelnost „ve dne“. | Denní doba se počítá z hodiny nehody, viditelnost zapisuje policista na místě. Pravděpodobné vysvětlení je rozednívání v letních měsících. Malé kategorie řeší filtr ≥ 100. |
| Mapa neodpovídá „bod na osobu“ údajům z měsíčních zpráv PČR. | Mapa ukazuje nehody, ne osoby (jedna nehoda může mít víc zraněných). Měsíční zprávy jsou předběžné, report vychází z konečných ročních dat. Kraj je v modelu určen polygonem podle polohy nehody, ve statistice PČR podle útvaru. |
| Souřadnice se ve vizuálu agregují (výchozí součet by posunul body). | Mapa má jako umístění `id_nehody`, souřadnice jsou agregované průměrem (každé ID má jednu dvojici souřadnic). |
| Úpravy reportu v textovém formátu (`.pbip`) přenášené přes zip: soubor `_Míry.tmdl` s diakritikou se rozbalil pod jiným názvem a vznikla duplicitní tabulka, rozbalení do existující složky zdvojilo vizuály. | Složky se při aktualizaci celé nahrazují. Názvy souborů s diakritikou se kontrolují. Barevný přechod v matici je nastavený ručně v Power BI. |

## Omezení

- Model neobsahuje intenzitu dopravy, proto report srovnává podíly a přepočty na nehody a obyvatele, ne absolutní riziko.
- Grafy podle hodiny a denní doby pokrývají 84,3 % nehod, u zbytku policie čas neuvádí.