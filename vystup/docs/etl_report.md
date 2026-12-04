# ETL report – validace pipeline

Generuje `src/10_validation_report.py` z kontrolních souborů `data/interim/checks_<krok>.json`, které ukládají kroky 03–09 (viz `src/etl_checks.py`). Čísla se tedy neopisují ručně; v kódu reportu jsou jen oficiální čísla PČR. Postup zpracování je na diagramu v [`workflow.md`](workflow.md), popis tabulek v [`data_model.md`](data_model.md).

**Souhrn: 42 z 42 kontrol v pořádku.**

| Oblast | Kontrola | Očekáváno | Skutečně | Stav |
|---|---|---|---|---|
| Počty řádků | krok 03: počet nehod | 85 518 | 85 518 | OK |
| Počty řádků | krok 04: počet nehod | 85 518 | 85 518 | OK |
| Počty řádků | krok 05: počet nehod | 85 518 | 85 518 | OK |
| Počty řádků | krok 07: počet nehod | 85 518 | 85 518 | OK |
| Počty řádků | krok 08: počet nehod | 85 518 | 85 518 | OK |
| Počty řádků | krok 09: počet nehod | 85 518 | 85 518 | OK |
| Počty řádků | 03: řádků nehod ve zdroji | 85 518 | 85 518 | OK |
| Počty řádků | 03 a 04: nehody bez ztráty řádků | 85 518 | 85 518 | OK |
| Počty řádků | 03 a 04: vozidla bez ztráty řádků | 142 709 | 142 709 | OK |
| Počty řádků | 03 a 04: nasledky bez ztráty řádků | 147 686 | 147 686 | OK |
| Počty řádků | 03 a 04: chodci bez ztráty řádků | 3 171 | 3 171 | OK |
| Počty řádků | 03 a 04: gps bez ztráty řádků | 85 518 | 85 518 | OK |
| Klíče | 03: duplicitní p1 v nehodách a GPS | 0 | 0 | OK |
| Klíče | 04: duplicitní id_nehody | 0 | 0 | OK |
| Klíče | 05, 07, 08: duplicitní id_nehody | 0 | 0 | OK |
| Klíče | 09: primární klíče unikátní (6 tabulek) | 6 | 6 | OK |
| Klíče | 09: osiřelé cizí klíče | 0 | 0 | OK |
| Spojení | 05: souřadnice v ČR při pořadí (východ = e, sever = d) | 85 514 | 85 514 | OK |
| Spojení | 05: souřadnice v ČR při opačném pořadí | 0 | 0 | OK |
| Spojení | 08: nehody bez okresu | 0 | 0 | OK |
| Spojení | 08: shoda kódů okresů RÚIAN a ČSÚ | 77 | 77 | OK |
| Spojení | 08: křížová kontrola součtů obcí a okresů | 77 | 77 | OK |
| Spojení | 08: Σ obyvatel okresů = Česko (ČSÚ) | 10 909 500 | 10 909 500 | OK |
| Počasí | 06: stanice v datech bez záznamu v meta1 | 0 | 0 | OK |
| Počasí | 06: stanice bez souřadnic | 0 | 0 | OK |
| Počasí | 06: nesmyslné hodnoty (teplota mimo -40..45, záporné srážky/sníh/vítr) | 0 | 0 | OK |
| Počasí | 07: nejdál použitá stanice do 30 km | True | True | OK |
| Model | kategorizace denni_doba: součet kategorií = počet nehod | 85 518 | 85 518 | OK |
| Model | kategorizace teplota_kat: součet kategorií = počet nehod | 85 518 | 85 518 | OK |
| Model | kategorizace srazky_kat: součet kategorií = počet nehod | 85 518 | 85 518 | OK |
| Model | kategorizace snih_kat: součet kategorií = počet nehod | 85 518 | 85 518 | OK |
| Model | kategorizace snih_rano_kat: součet kategorií = počet nehod | 85 518 | 85 518 | OK |
| Model | kategorizace vek_nejstarsiho_vozidla_kat: součet kategorií = počet nehod | 85 518 | 85 518 | OK |
| Model | kategorizace pricina_skupina: součet kategorií = počet nehod | 85 518 | 85 518 | OK |
| Model | kategorizace pricina_podskupina: součet kategorií = počet nehod | 85 518 | 85 518 | OK |
| Model | kategorizace viditelnost_kratce: součet kategorií = počet nehod | 85 518 | 85 518 | OK |
| Oficiální čísla PČR | počet nehod | 85 518 | 85 518 | OK |
| Oficiální čísla PČR | usmrcených | 421 | 421 | OK |
| Oficiální čísla PČR | těžce zraněných | 1 647 | 1 647 | OK |
| Oficiální čísla PČR | hmotná škoda (mil. Kč, zaokrouhleno na 0,1) | 8 346,9 | 8 346,9 | OK |
| Oficiální čísla PČR | osob ve vozidlech a chodců (počty řádků zdroje) | 150 857 | 150 857 | OK |
| Oficiální čísla PČR | počet krajů, ve kterých počet nehod podle p4a = oficiální počet | 14 | 14 | OK |

## 1. Počty záznamů přes pipeline

Řádky v jednotlivých krocích (sloupec = číslo kroku; „–“ = tabulka se v kroku nezpracovává). Počty nehod, vozidel, osob a chodců se v krocích 03–09 nemění; ztrácí se jen záznamy při záměrném výběru (stanice ČHMÚ s daty, vybraný typ hodnoty u teploty).

| Tabulka | Zdroj | 03 | 04 | 05 | 06 | 07 | 08 | 09 |
|---|---|---|---|---|---|---|---|---|
| Nehody (PČR) → `fact_nehoda` | 85 518 | 85 518 | 85 518 | 85 518 | – | 85 518 | 85 518 | 85 518 |
| Vozidla (PČR) → `fact_vozidlo` | 142 709 | 142 709 | 142 709 | – | – | – | – | 142 709 |
| Následky ve vozidlech (osoby) → `fact_osoba` | 147 686 | 147 686 | 147 686 | – | – | – | – | 147 686 |
| Chodci (PČR) → `fact_osoba` | 3 171 | 3 171 | 3 171 | – | – | – | – | 3 171 |
| GPS (PČR) → souřadnice v `fact_nehoda` | 85 518 | 85 518 | 85 518 | 85 518 | – | – | – | – |
| Stanice ČHMÚ: `meta1.csv` → stanice s daty → `dim_stanice` | 5 576 | – | – | – | 724 | – | – | 720 |
| Denní data ČHMÚ (řádky souborů → vybraný typ hodnoty) | 1 134 741 | – | – | – | 852 991 | – | – | – |
| Okresy RÚIAN (polygony) → `dim_okres` | 77 | – | – | – | – | – | 77 | 77 |
| Okresy ČSÚ (76 okresů + Praha jako kraj) | 77 | – | – | – | – | – | 77 | 77 |
| `dim_datum` (dny roku 2025) | – | – | – | – | – | – | – | 365 |

Poznámky: u ČHMÚ je „zdroj“ počet řádků `meta1.csv` (historie stanic včetně zahraničních; 1 605 stanic) a součet řádků všech denních souborů včetně typů hodnot u teploty `T`, které se zahodí (zůstává jen denní průměr `AVG`). Do `dim_stanice` se dostanou jen stanice, které jsou zdrojem počasí alespoň u jedné nehody (720 z 724).

## 2. Úspěšnost spojení

### Souřadnice (krok 05)

- `gps_ok = True`: **85 514** nehod, `False`: **4** (nulové souřadnice: 4, mimo obdélník ČR: 0). Řádky se nezahazují.
- Ověření pořadí os: při pořadí (východ = `e`, sever = `d`) leží v ČR 85 514 z 85 514 bodů, při opačném pořadí 0.
- Rozsah po převodu: lat 48,5717 až 51,0313, lon 12,1658 až 18,8341,

### Počasí ČHMÚ (krok 07; nejbližší stanice s hodnotou do 30 km)

| Sloupec | Prvek ČHMÚ | Posun dne | Nehod s hodnotou | % nehod s `gps_ok` | Medián km | P95 km | Max km | Použitých stanic |
|---|---|---|---|---|---|---|---|---|
| `teplota_prum` | T | D+0 | 85 514 | 100,00 % | 5,0 | 13,2 | 25,7 | 256 |
| `teplota_min` | TMI | D+0 | 85 514 | 100,00 % | 5,0 | 13,2 | 25,7 | 255 |
| `teplota_max` | TMA | D+0 | 85 514 | 100,00 % | 5,0 | 13,2 | 25,7 | 255 |
| `srazky_mm` | SRA | D+0, před 8:00 −1 | 85 481 | 99,96 % | 3,1 | 7,7 | 14,3 | 714 |
| `snih_cm` | SCE | D+1 | 85 249 | 99,69 % | 3,7 | 8,7 | 14,3 | 643 |
| `snih_rano_cm` | SCE | D+0, před 8:00 −1 | 85 481 | 99,96 % | 3,7 | 8,8 | 14,3 | 643 |
| `vitr_max` | Fmax | D+0 | 85 514 | 100,00 % | 5,8 | 13,7 | 25,7 | 208 |

Chybějící hodnoty vznikají u nehod s nulovými souřadnicemi (4) a na okraji roku, kde chybí sousední den (D-1 pro 1. 1., D+1 pro 31. 12.). Slabě ověřený je posun u `vitr_max` (test jen se 70 nehodami nárazového větru).

### Okresy a obyvatelé (krok 08)

| Způsob přiřazení okresu | Nehod |
|---|---|
| polygon | 85 514 |
| tabulka_pcr | 4 |

- Dvojic (`kraj_kod`, `okres_kod`) z PČR: 80, z toho s podílem nejčastějšího okresu z polygonu ≥ 95 %: 73, pod 95 %: 7 (kód okresu PČR pravděpodobně odpovídá policejnímu územnímu odboru, viz `data_dictionary.md`).
- Okresy RÚIAN ↔ ČSÚ: shoda kódů 77/77 (převod jen u Prahy), Σ obyvatel okresů 10 909 500 = Česko 10 909 500; křížová kontrola se součtem 6 258 obcí: 77/77 okresů.
- Nehod s jiným krajem podle kódu PČR a podle polygonu okresu: 55 (0,06 %).

## 3. Kontroly proti oficiálním číslům PČR za rok 2025

| Ukazatel | Oficiálně | Z pipeline | Shoda |
|---|---|---|---|
| Počet nehod | 85 518 | 85 518 | OK |
| Usmrcených | 421 | 421 | OK |
| Těžce zraněných | 1 647 | 1 647 | OK |
| Hmotná škoda (mil. Kč) | 8 346,9 | 8 346,9 | OK |

Počty nehod podle krajů (oficiální čísla PČR, prosinec 2025, proti kódu `p4a` a proti kraji z polygonu okresu):

| Kraj | Oficiálně | Podle `p4a` | Podle polygonu | `p4a` = oficiálně |
|---|---|---|---|---|
| Středočeský kraj | 13 857 | 13 857 | 13 850 | OK |
| Hlavní město Praha | 11 014 | 11 014 | 11 029 | OK |
| Moravskoslezský kraj | 9 203 | 9 203 | 9 209 | OK |
| Ústecký kraj | 8 559 | 8 559 | 8 561 | OK |
| Jihomoravský kraj | 5 567 | 5 567 | 5 533 | OK |
| Olomoucký kraj | 5 524 | 5 524 | 5 526 | OK |
| Plzeňský kraj | 4 791 | 4 791 | 4 792 | OK |
| Jihočeský kraj | 4 778 | 4 778 | 4 784 | OK |
| Liberecký kraj | 4 636 | 4 636 | 4 638 | OK |
| Královéhradecký kraj | 4 422 | 4 422 | 4 425 | OK |
| Pardubický kraj | 3 734 | 3 734 | 3 734 | OK |
| Kraj Vysočina | 3 607 | 3 607 | 3 608 | OK |
| Zlínský kraj | 3 461 | 3 461 | 3 462 | OK |
| Karlovarský kraj | 2 365 | 2 365 | 2 367 | OK |

Následky nehod (cíl modelu): jen hmotná škoda 63 629, lehké zranění 20 062, těžké zranění 1 440, usmrcení 387; `tezky_nasledek = True` u 1 827 nehod (2,1 %).

## 4. Test časování počasí ČHMÚ (AUC)

Jak dobře hodnota prvku s datem D-1, D a D+1 odliší nehody s hlášeným počasím od nehod bez něj (AUC 0,5 = žádný rozdíl); nejlepší varianta je tučně. Podrobně v `data_dictionary.md`, sekce „Rozhodnutí – časování počasí ČHMÚ“.

| Test | Nehod ve skupinách | AUC D-1 | AUC D | AUC D+1 | Nejlepší |
|---|---|---|---|---|---|
| SRA × déšť | 6 034 / 74 922 | 0,704 | **0,830** | 0,575 | D+0 |
| SCE × sněžení | 1 098 / 74 571 | 0,639 | 0,816 | **0,905** | D+1 |
| SCE × sníh na vozovce | 3 045 / 79 923 | 0,670 | 0,800 | **0,830** | D+1 |
| TMI × náledí/námraza | 2 776 / 80 650 | 0,896 | **0,905** | 0,890 | D+0 |
| T × náledí/námraza (doplňující) | 2 776 / 80 650 | 0,922 | **0,929** | 0,914 | D+0 |
| TMA × náledí/námraza (doplňující) | 2 776 / 80 650 | 0,914 | **0,933** | 0,922 | D+0 |
| Fmax × nárazový vítr (doplňující) | 70 / 75 162 | 0,656 | **0,929** | 0,741 | D+0 |

Kontrola výsledných proměnných po spojení (stejné skupiny nehod jako v testu):

| Sloupec | Skupiny | Nehod | AUC |
|---|---|---|---|
| `srazky_mm` | déšť (p18 = 3, 4) vs neztížené (p18 = 1) | 6 073 + 75 517 | 0,849 |
| `snih_cm` | sněžení (p18 = 5) vs neztížené (p18 = 1) | 1 110 + 75 447 | 0,905 |
| `snih_rano_cm` | sněžení (p18 = 5) vs neztížené (p18 = 1) | 1 262 + 75 517 | 0,761 |
| `teplota_min` | náledí/námraza (p16 = 5, 6, 9) vs suchý/mokrý (p16 = 1, 2, 3) | 2 971 + 80 910 | 0,907 |

`snih_rano_cm` (poslední ranní měření před nehodou, bez informace z budoucnosti) má záměrně nižší AUC než `snih_cm` (D+1).

## 5. Klíčová rozhodnutí

Podrobně s důkazy v [`data_dictionary.md`](data_dictionary.md); každé rozhodnutí je zapsáno u příslušné sekce.

- **Čas nehody `p2b`**: hodina 25 / minuta 60 jsou kódy neznámého času (13 433 nehod s neznámou hodinou, 3 779 jen s hodinou). [Rozhodnutí o čištění](data_dictionary.md#rozhodnutí-o-čištění)
- **Škoda**: `p14*100` je v Kč bez násobení (Σ 8 346,9 mil. Kč), `p53` je ve stokorunách; `skoda_mimo_vozidla` je True u 27 696 nehod. [Hmotná škoda](data_dictionary.md#hmotná-škoda)
- **Souřadnice**: sloupec `e` je osa východ a `d` osa sever v EPSG:5514 (číselník je označuje opačně). [Souřadnice](data_dictionary.md#souřadnice-krok-05-src05_coordinatespy)
- **Kraj `p4a`**: číselník krajů PČR chybí; přiřazení kódů ke krajům je odvozeno z dat a potvrzeno polygony okresů i oficiálními počty. [Kraj p4a](data_dictionary.md#kraj-p4a--domněnka-číselník-krajů-pčr-chybí)
- **Kódy mimo číselník** (5 sloupců, např. `p27` 51/52, `p44` 19, `p52` 0) se ponechávají s popiskem „mimo číselník (kód)“; `p57` kód 2 je označen jako domněnka (sloučené kódy 21/22).
- **Počasí**: posun dne podle empirického testu; `srazky_mm` se před 8:00 bere z předchozího dne, sníh je ve dvou verzích (`snih_cm` pro popis, `snih_rano_cm` pro predikci), `vitr_max` je slabě ověřený (70 nehod). [Časování počasí](data_dictionary.md#rozhodnutí--časování-počasí-čhmú)
- **Okresy**: kód okresu = `LAU1_KOD` z RÚIAN (shodný s ČSÚ), okres nehody se určuje podle polygonu; kód okresu PČR nejspíš označuje policejní územní odbor. [Okres a obyvatelé](data_dictionary.md#okres-a-obyvatelé-okresu-krok-08-src08_join_territorypy)
- **Model**: `nejmladsi_ridic_jezdec_vek` zahrnuje cyklisty a děti; `alkohol_vinik` má samostatnou kategorii „odmítl zkoušku“. [Datový model](data_model.md)

Další reporty: [`etl_report_weather.md`](etl_report_weather.md) (spojení počasí), [`workflow.md`](workflow.md) (diagram), [`data_model.md`](data_model.md) (tabulky a sloupce).
