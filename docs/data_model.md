# Datový model (hvězdicové schéma)

Generuje `src/09_build_model.py` do `data/processed/` (parquet a CSV v UTF-8). Parquet má u sloupců v metadatech popis (`description`). Počet nehod na 100 tisíc obyvatel se počítá v Power BI z `dim_okres.obyvatele`.

| Tabulka | Význam | Řádků | Sloupců | Primární klíč | Cizí klíče |
|---|---|---|---|---|---|
| `fact_nehoda` | 1 řádek = 1 nehoda | 85518 | 122 | `id_nehody` | okres_kod -> dim_okres.okres_kod; datum -> dim_datum.datum; <prvek>_stanice -> dim_stanice.station_id (7 sloupců) |
| `fact_vozidlo` | 1 řádek = 1 vozidlo zúčastněné na nehodě | 142709 | 34 | `klic_vozidla` | id_nehody -> fact_nehoda.id_nehody |
| `fact_osoba` | 1 řádek = 1 osoba (řidič, spolujezdec nebo chodec) | 150857 | 32 | `id_osoby` | id_nehody -> fact_nehoda.id_nehody; klic_vozidla -> fact_vozidlo.klic_vozidla (NA u chodců) |
| `dim_datum` | 1 řádek = 1 den roku 2025 | 365 | 9 | `datum` | – |
| `dim_okres` | 1 řádek = 1 okres (77, Praha jako jeden okres) | 77 | 5 | `okres_kod` | – |
| `dim_stanice` | 1 řádek = 1 stanice ČHMÚ použitá u nějaké nehody | 720 | 6 | `station_id` | – |

Fakta `fact_osoba` obsahují osoby ve vozidlech (147 686) i chodce (3 171). `okres_kod` ve `fact_nehoda` je okres z RÚIAN (kód LAU 1); kódy z PČR jsou ve sloupcích `kraj_pcr_kod`, `okres_pcr_kod`, `utvar_pcr_kod`. V Power BI jsou sloupce `<prvek>_stanice` cizí klíče do `dim_stanice` (jen jeden vztah může být aktivní, ostatní se aktivují funkcí `USERELATIONSHIP`).

## Pravidla odvozených sloupců

- Prázdný text z PČR je v modelu uložen jako NA.
- `vek` (osoby): neplatné hodnoty `XX`, `xx` a záporné jsou NA; věk 0 se ponechává.
- `rok_vyroby` z dvojčíslí `p47`: 00–25 = 2000–2025, 26–99 = 1926–1999 (předpoklad nutný pro určení století); `XX` a prázdné = NA. `vek_vozidla` = 2025 − `rok_vyroby`.
- `alkohol_vinik` z `p11`: kódy 1, 3, 6, 7, 8, 9 = ano; 2 = ne; 4 = odmítl zkoušku (131 nehod); 0 (nezjišťováno) = nezjištěno. Podrobná hladina je v `alkohol_vinik_detail`.
- `ucast_motocyklu`: druh vozidla 2; `ucast_cyklisty`: 13 (jízdní kolo); `ucast_nakladniho`: 5, 6, 7; `ucast_chodce`: záznam v tabulce chodců.
- `nejmladsi_ridic_jezdec_vek`: nejnižší platný věk osoby s rolí řidič/jezdec (`p59a` = 1). PČR označuje jako „řidiče“ osobu řídící jakékoli vozidlo, takže sloupec zahrnuje i cyklisty, motocyklisty a děti (543 osob mladších 15 let); nejde o věk držitele řidičského oprávnění. Pro motorová vozidla by bylo potřeba filtrovat podle druhu vozidla.
- `pocet_osob`: všechny osoby ve `fact_osoba` u nehody (ve vozidlech i chodci); `pocet_chodcu`: jen chodci.
- `role_osoby`: řidič (`p59a` = 1), spolujezdec (2, 3, 4), chodec, neuvedeno (`p59a` prázdné, 18 958 osob).
- `id_osoby` je umělý klíč (osoby nemají v datech PČR ID); je stabilní jen při stejném pořadí vstupních řádků.
- `nasledek_kategorie`: nejhorší následek podle `usmrceno`, `tezce_zraneno`, `lehce_zraneno`; `tezky_nasledek` = usmrceno + těžce zraněno > 0.
- `dim_datum`: `statni_svatek` = 13 dnů pracovního klidu v roce 2025 (zákon č. 245/2000 Sb., ručně sestaveno); roční období meteorologická.

## Kategorizované sloupce

`fact_nehoda` obsahuje kategorizované sloupce pro Power BI a data science. Ke každému patří sloupec `<název>_poradi` (int; 1, 2, ...; „neznámá“ je vždy poslední), podle kterého ho Power BI seřadí jinak než abecedně (v Power BI: *Řadit podle sloupce*). Hranice jsou volené expertně, aby daly srozumitelné a dostatečně velké skupiny; nejsou optimalizované na cíl modelu. Tabulky níže ukazují počet nehod a podíl nehod s těžkým následkem v každé kategorii jen pro informaci (popisná statistika, ne důkaz volby hranic).

**Zjištění: kategorie „neznámá“ / „neznámý“ nechybí náhodně.** Podíl nehod s těžkým následkem v celých datech je 2,1 %, ale v kategoriích s chybějící hodnotou se výrazně liší:

- `denni_doba`: neznámá u 13 433 nehod, těžký následek 0,2 %
- `teplota_kat`: neznámá u 4 nehod, těžký následek 25,0 %
- `srazky_kat`: neznámá u 37 nehod, těžký následek 2,7 %
- `snih_kat`: neznámá u 269 nehod, těžký následek 1,1 %
- `snih_rano_kat`: neznámá u 37 nehod, těžký následek 2,7 %
- `vek_nejstarsiho_vozidla_kat`: neznámý u 5 995 nehod, těžký následek 3,6 %

Kategorie jsme ponechali beze změny (nic nemažeme ani neimputujeme); při modelování je třeba s tím počítat (např. ponechat „neznámá“ jako samostatnou úroveň).

### `denni_doba` (ze sloupce `hodina`)

Hranice sledují dopravní špičky a světelné podmínky: noc (0–5 h) je doba s nízkým provozem a tmou, ráno (6–8 h) ranní špička a svítání, dopoledne (9–11 h) klidnější provoz, odpoledne (12–15 h) začátek odpolední špičky, podvečer (16–19 h) hlavní odpolední špička a soumrak (v zimě tma), večer (20–23 h) tma a ubývající provoz. Hranice jsou volené expertně (nejsou odvozeny z dat); hodina je lokální čas nehody. Pozor: kategorie „neznámá“ nechybí náhodně, podíl těžkých následků je v ní výrazně jiný než v ostatních kategoriích.

| Pořadí (`denni_doba_poradi`) | Kategorie | Hranice | Nehod | Podíl nehod | Těžký následek |
|---|---|---|---|---|---|
| 1 | noc | 0–5 h | 5 378 | 6,3 % | 2,8 % |
| 2 | ráno | 6–8 h | 10 385 | 12,1 % | 2,1 % |
| 3 | dopoledne | 9–11 h | 13 154 | 15,4 % | 2,1 % |
| 4 | odpoledne | 12–15 h | 19 825 | 23,2 % | 2,5 % |
| 5 | podvečer | 16–19 h | 16 476 | 19,3 % | 3,1 % |
| 6 | večer | 20–23 h | 6 867 | 8,0 % | 2,3 % |
| 7 | neznámá | hodina je NA (čas nehody neznámý, `p2b` = 2560) | 13 433 | 15,7 % | 0,2 % |

### `teplota_kat` (ze sloupce `teplota_prum`)

0 °C je hranice mrazu (náledí, námraza); pásmo 0–5 °C je chladno bez mrazu, kde se místní náledí může tvořit i při kladné průměrné teplotě; 5–15 °C je mírné počasí, 15–25 °C teplé počasí a nad 25 °C horké dny. Je to denní průměr z nejbližší stanice (`teplota_prum`), takže ranní mráz při kladném průměru zachytí jen `teplota_min`.

| Pořadí (`teplota_kat_poradi`) | Kategorie | Hranice | Nehod | Podíl nehod | Těžký následek |
|---|---|---|---|---|---|
| 1 | mráz (< 0 °C) | t < 0 | 9 602 | 11,2 % | 1,7 % |
| 2 | 0–5 °C | 0 ≤ t < 5 | 15 759 | 18,4 % | 1,5 % |
| 3 | 5–15 °C | 5 ≤ t < 15 | 32 802 | 38,4 % | 2,1 % |
| 4 | 15–25 °C | 15 ≤ t ≤ 25 | 26 457 | 30,9 % | 2,7 % |
| 5 | > 25 °C | t > 25 | 894 | 1,0 % | 2,5 % |
| 6 | neznámá | chybí hodnota počasí (nehody s `gps_ok` = False) | 4 | 0,0 % | 25,0 % |

### `srazky_kat` (ze sloupce `srazky_mm`)

Hranice 1 mm odpovídá běžnému prahu „srážkového dne“ (do 1 mm jen stopové až slabé srážky), 10 mm za den jsou už výrazné srážky. „Bez srážek“ je hodnota 0, kterou mají i řádky se zdrojovým příznakem `T` (jeho význam zdroj neuvádí). Jde o denní úhrn (před 8:00 hodnota předchozího dne), neříká tedy, kdy během dne pršelo.

| Pořadí (`srazky_kat_poradi`) | Kategorie | Hranice | Nehod | Podíl nehod | Těžký následek |
|---|---|---|---|---|---|
| 1 | bez srážek | 0 mm | 49 799 | 58,2 % | 2,3 % |
| 2 | slabé (do 1 mm) | (0; 1] mm | 13 968 | 16,3 % | 2,1 % |
| 3 | střední (1–10 mm) | (1; 10] mm | 18 045 | 21,1 % | 1,9 % |
| 4 | silné (nad 10 mm) | > 10 mm | 3 669 | 4,3 % | 1,8 % |
| 5 | neznámá | chybí hodnota počasí (4 nehody bez GPS a nehody z okraje roku) | 37 | 0,0 % | 2,7 % |

### `snih_kat` (ze sloupce `snih_cm`)

Rozhoduje jen přítomnost sněhové pokrývky na stanici (jakákoli výška > 0 cm); jemnější členění by vedlo k velmi malým skupinám. `snih_kat` vychází ze `snih_cm` (ranní měření dne D+1, po nehodě), vhodný pro popisnou analýzu.

| Pořadí (`snih_kat_poradi`) | Kategorie | Hranice | Nehod | Podíl nehod | Těžký následek |
|---|---|---|---|---|---|
| 1 | bez sněhu | 0 cm | 79 750 | 93,3 % | 2,2 % |
| 2 | sníh > 0 cm | > 0 cm | 5 499 | 6,4 % | 1,3 % |
| 3 | neznámá | chybí hodnota počasí (nehody bez GPS, 31. 12.) | 269 | 0,3 % | 1,1 % |

### `snih_rano_kat` (ze sloupce `snih_rano_cm`)

Stejná pravidla jako `snih_kat`, ale ze `snih_rano_cm` (poslední ranní měření před nehodou, bez informace z budoucnosti), vhodný pro predikci.

| Pořadí (`snih_rano_kat_poradi`) | Kategorie | Hranice | Nehod | Podíl nehod | Těžký následek |
|---|---|---|---|---|---|
| 1 | bez sněhu | 0 cm | 80 128 | 93,7 % | 2,2 % |
| 2 | sníh > 0 cm | > 0 cm | 5 353 | 6,3 % | 1,5 % |
| 3 | neznámá | chybí hodnota počasí (nehody bez GPS) | 37 | 0,0 % | 2,7 % |

### `vek_nejstarsiho_vozidla_kat` (ze sloupce `max_vek_vozidla`)

Pětiletá pásma stáří vozidla; poslední pásmo (nad 20 let) zachycuje nejstarší vozidla. Stáří je rok 2025 − rok výroby nejstaršího vozidla nehody (`max_vek_vozidla`), ne stáří konkrétního vozidla. Pozor: kategorie „neznámý“ nechybí náhodně (podíl těžkých následků je v ní vyšší než průměr).

| Pořadí (`vek_nejstarsiho_vozidla_kat_poradi`) | Kategorie | Hranice | Nehod | Podíl nehod | Těžký následek |
|---|---|---|---|---|---|
| 1 | 0–5 let | 0–5 let | 15 454 | 18,1 % | 1,6 % |
| 2 | 6–10 let | 6–10 let | 16 258 | 19,0 % | 1,6 % |
| 3 | 11–15 let | 11–15 let | 14 398 | 16,8 % | 2,0 % |
| 4 | 16–20 let | 16–20 let | 18 267 | 21,4 % | 2,2 % |
| 5 | > 20 let | > 20 let | 15 146 | 17,7 % | 2,8 % |
| 6 | neznámý | žádné vozidlo nehody nemá známý rok výroby | 5 995 | 7,0 % | 3,6 % |

### `pricina_skupina` (ze sloupce `hlavni_pricina_kod`)

Skupiny přebírají členění číselníku PČR (položka `p12`), který příčiny dělí do pěti rozsahů kódů (2xx rychlost, 3xx předjíždění, 4xx přednost, 5xx způsob jízdy, 6xx technická závada); kód 100 („nezaviněná řidičem“) je samostatná skupina. Nepoužili jsme skupinu „jiné“, protože by rozbila oficiální členění (kódy „jiný druh …“ jsou v číselníku vždy uvnitř své skupiny). Skupina „nesprávný způsob jízdy“ je dominantní (zhruba dvě třetiny nehod), proto ji dále dělí `pricina_podskupina`.

| Pořadí (`pricina_skupina_poradi`) | Kategorie | Hranice | Nehod | Podíl nehod | Těžký následek |
|---|---|---|---|---|---|
| 1 | nezaviněná řidičem | 100 | 4 505 | 5,3 % | 2,4 % |
| 2 | nepřiměřená rychlost jízdy | 201–209 | 11 969 | 14,0 % | 3,8 % |
| 3 | nesprávné předjíždění | 301–311 | 1 220 | 1,4 % | 5,3 % |
| 4 | nedání přednosti v jízdě | 401–414 | 10 844 | 12,7 % | 4,7 % |
| 5 | nesprávný způsob jízdy | 501–516 | 56 687 | 66,3 % | 1,2 % |
| 6 | technická závada vozidla | 601–615 | 293 | 0,3 % | 0,3 % |

### `pricina_podskupina` (ze sloupce `hlavni_pricina_kod`)

Stejné jako `pricina_skupina`, jen skupina „nesprávný způsob jízdy“ (501–516) je rozdělena na tři nejčastější příčiny (508 řidič se plně nevěnoval řízení, 511 nezvládnutí řízení, 504 nesprávné otáčení nebo couvání) a zbytek. Pravidla se berou v pořadí, proto kódy 508, 511 a 504 zachytí dřívější pravidla a „jiný“ dostane zbylé kódy 501–516.

| Pořadí (`pricina_podskupina_poradi`) | Kategorie | Hranice | Nehod | Podíl nehod | Těžký následek |
|---|---|---|---|---|---|
| 1 | nezaviněná řidičem | 100 | 4 505 | 5,3 % | 2,4 % |
| 2 | nepřiměřená rychlost jízdy | 201–209 | 11 969 | 14,0 % | 3,8 % |
| 3 | nesprávné předjíždění | 301–311 | 1 220 | 1,4 % | 5,3 % |
| 4 | nedání přednosti v jízdě | 401–414 | 10 844 | 12,7 % | 4,7 % |
| 5 | nevěnování se řízení | 508 | 18 300 | 21,4 % | 1,3 % |
| 6 | nezvládnutí řízení | 511 | 6 307 | 7,4 % | 1,7 % |
| 7 | otáčení, couvání | 504 | 9 444 | 11,0 % | 0,4 % |
| 8 | jiný nesprávný způsob jízdy | 501–516 kromě 504, 508, 511 | 22 636 | 26,5 % | 1,3 % |
| 9 | technická závada vozidla | 601–615 | 293 | 0,3 % | 0,3 % |

### `viditelnost_kratce` (ze sloupce `viditelnost_kod`)

Zkrácené popisky sedmi kódů `p19` (max. 30 znaků) pro osy grafů v Power BI; význam kódů se nemění. „Zhoršená“ znamená zhoršenou viditelnost vlivem povětrných podmínek (mlha, déšť, sněžení), u kódu 2 jde o svítání a soumrak. Pořadí `viditelnost_kratce_poradi` odpovídá kódu `p19` (1–7).

| Pořadí (`viditelnost_kratce_poradi`) | Kategorie | Hranice | Nehod | Podíl nehod | Těžký následek |
|---|---|---|---|---|---|
| 1 | den, nezhoršená | kód 1 | 56 916 | 66,6 % | 2,2 % |
| 2 | den, soumrak/svítání | kód 2 | 4 044 | 4,7 % | 2,4 % |
| 3 | den, zhoršená počasím | kód 3 | 5 402 | 6,3 % | 2,2 % |
| 4 | noc s osvětlením | kód 4 | 9 950 | 11,6 % | 1,4 % |
| 5 | noc s osvětlením, zhoršená | kód 5 | 1 807 | 2,1 % | 2,4 % |
| 6 | noc bez osvětlení | kód 6 | 5 813 | 6,8 % | 2,8 % |
| 7 | noc bez osvětlení, zhoršená | kód 7 | 1 586 | 1,9 % | 2,1 % |

## `fact_nehoda`

1 řádek = 1 nehoda. Řádků: 85518.

| Sloupec | Typ | Popis |
|---|---|---|
| `id_nehody` | text | identifikační číslo nehody; primární klíč |
| `datum` | date | datum nehody (PČR p2a); cizí klíč do dim_datum |
| `hodina` | int | hodina nehody 0-23 z p2b; NA = čas neznámý (p2b = 2560) (PČR: p2b) |
| `cas_kvalita` | text | kvalita času z p2b: přesný / jen hodina (minuta 60 = neznámá) / neznámý (hodina 25) (PČR: p2b) |
| `okres_kod` | text | kód okresu LAU 1 (CZ0xxx) z polygonu RÚIAN; cizí klíč do dim_okres |
| `okres_zpusob_prirazeni` | text | polygon / polygon_nejblizsi (do 500 m za hranicí) / tabulka_pcr (nehoda bez GPS, podle dvojice kraj_kod + okres_kod z PČR) |
| `kraj_pcr_kod` | text | kraj (PČR: p4a) |
| `kraj_pcr` | text | popisek kódu p4a z číselníku (kraj); neznámý kód = 'mimo číselník (kód)'; přiřazení kódů ke krajům NENÍ v číselníku PČR (kódy 01, 04, 07, 15 potvrdil autor, ostatní odvozeny z polohy nehod; ověřeno polygony okresů RÚIAN v kroku 08: 99,4-100 % nehod každého kódu leží v daném kraji) (PČR: p4a) |
| `okres_pcr_kod` | text | okres (PČR: p4b) |
| `utvar_pcr_kod` | text | útvar (PČR: p4c) |
| `lokalita_kod` | text | LOKALITA NEHODY (PČR: p5a) |
| `lokalita` | text | popisek kódu p5a z číselníku (LOKALITA NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p5a) |
| `druh_nehody_kod` | text | DRUH NEHODY (PČR: p6) |
| `druh_nehody` | text | popisek kódu p6 z číselníku (DRUH NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p6) |
| `druh_srazky_kod` | text | DRUH SRÁŽKY JEDOUCÍCH VOZIDEL (PČR: p7) |
| `druh_srazky` | text | popisek kódu p7 z číselníku (DRUH SRÁŽKY JEDOUCÍCH VOZIDEL); neznámý kód = 'mimo číselník (kód)' (PČR: p7) |
| `druh_prekazky_kod` | text | DRUH PEVNÉ PŘEKÁŽKY (PČR: p8) |
| `druh_prekazky` | text | popisek kódu p8 z číselníku (DRUH PEVNÉ PŘEKÁŽKY); neznámý kód = 'mimo číselník (kód)' (PČR: p8) |
| `druh_zvere_kod` | text | DRUH ZVĚŘE / ZVÍŘETE (PČR: p8a) |
| `druh_zvere` | text | popisek kódu p8a z číselníku (DRUH ZVĚŘE / ZVÍŘETE); neznámý kód = 'mimo číselník (kód)' (PČR: p8a) |
| `charakter_nehody_kod` | text | CHARAKTER NEHODY (PČR: p9) |
| `charakter_nehody` | text | popisek kódu p9 z číselníku (CHARAKTER NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p9) |
| `zavineni_kod` | text | ZAVINĚNÍ NEHODY (PČR: p10) |
| `zavineni` | text | popisek kódu p10 z číselníku (ZAVINĚNÍ NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p10) |
| `alkohol_vinik_kod` | text | ALKOHOL U VINÍKA NEHODY PŘÍTOMEN (PČR: p11) |
| `alkohol_vinik_detail` | text | popisek kódu p11 z číselníku (ALKOHOL U VINÍKA NEHODY PŘÍTOMEN); neznámý kód = 'mimo číselník (kód)' (PČR: p11) |
| `drogy_vinik_kod` | text | DROGY U VINÍKA NEHODY (PČR: p11a) |
| `drogy_vinik` | text | popisek kódu p11a z číselníku (DROGY U VINÍKA NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p11a) |
| `hlavni_pricina_kod` | text | HLAVNÍ PŘÍČINY NEHODY (PČR: p12) |
| `hlavni_pricina` | text | popisek kódu p12 z číselníku (HLAVNÍ PŘÍČINY NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p12) |
| `povrch_vozovky_kod` | text | DRUH POVRCHU VOZOVKY (PČR: p15) |
| `povrch_vozovky` | text | popisek kódu p15 z číselníku (DRUH POVRCHU VOZOVKY); neznámý kód = 'mimo číselník (kód)' (PČR: p15) |
| `stav_povrchu_kod` | text | STAV POVRCHU VOZOVKY V DOBĚ NEHODY (PČR: p16) |
| `stav_povrchu` | text | popisek kódu p16 z číselníku (STAV POVRCHU VOZOVKY V DOBĚ NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p16) |
| `stav_komunikace_kod` | text | STAV KOMUNIKACE (PČR: p17) |
| `stav_komunikace` | text | popisek kódu p17 z číselníku (STAV KOMUNIKACE); neznámý kód = 'mimo číselník (kód)' (PČR: p17) |
| `povetrnostni_podminky_kod` | text | POVĚTRNOSTNÍ PODMÍNKY V DOBĚ NEHODY (PČR: p18) |
| `povetrnostni_podminky` | text | popisek kódu p18 z číselníku (POVĚTRNOSTNÍ PODMÍNKY V DOBĚ NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p18) |
| `viditelnost_kod` | text | VIDITELNOST (PČR: p19) |
| `viditelnost` | text | popisek kódu p19 z číselníku (VIDITELNOST); neznámý kód = 'mimo číselník (kód)' (PČR: p19) |
| `rozhledove_pomery_kod` | text | ROZHLEDOVÉ POMĚRY (PČR: p20) |
| `rozhledove_pomery` | text | popisek kódu p20 z číselníku (ROZHLEDOVÉ POMĚRY); neznámý kód = 'mimo číselník (kód)' (PČR: p20) |
| `deleni_komunikace_kod` | text | DĚLENÍ KOMUNIKACE (PČR: p21) |
| `deleni_komunikace` | text | popisek kódu p21 z číselníku (DĚLENÍ KOMUNIKACE); neznámý kód = 'mimo číselník (kód)' (PČR: p21) |
| `situovani_nehody_kod` | text | SITUOVÁNÍ NEHODY NA KOMUNIKACI (PČR: p22) |
| `situovani_nehody` | text | popisek kódu p22 z číselníku (SITUOVÁNÍ NEHODY NA KOMUNIKACI); neznámý kód = 'mimo číselník (kód)' (PČR: p22) |
| `rizeni_provozu_kod` | text | ŘÍZENÍ PROVOZU V DOBĚ NEHODY (PČR: p23) |
| `rizeni_provozu` | text | popisek kódu p23 z číselníku (ŘÍZENÍ PROVOZU V DOBĚ NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p23) |
| `mistni_uprava_prednosti_kod` | text | MÍSTNÍ ÚPRAVA PŘEDNOSTI V JÍZDĚ (PČR: p24) |
| `mistni_uprava_prednosti` | text | popisek kódu p24 z číselníku (MÍSTNÍ ÚPRAVA PŘEDNOSTI V JÍZDĚ); neznámý kód = 'mimo číselník (kód)' (PČR: p24) |
| `specificke_misto_kod` | text | SPECIFICKÁ MÍSTA A OBJEKTY V MÍSTĚ NEHODY (PČR: p27) |
| `specificke_misto` | text | popisek kódu p27 z číselníku (SPECIFICKÁ MÍSTA A OBJEKTY V MÍSTĚ NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p27) |
| `smerove_pomery_kod` | text | SMĚROVÉ POMĚRY (PČR: p28) |
| `smerove_pomery` | text | popisek kódu p28 z číselníku (SMĚROVÉ POMĚRY); neznámý kód = 'mimo číselník (kód)' (PČR: p28) |
| `misto_nehody_kod` | text | MÍSTO DOPRAVNÍ NEHODY (PČR: p35) |
| `misto_nehody` | text | popisek kódu p35 z číselníku (MÍSTO DOPRAVNÍ NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p35) |
| `druh_komunikace_kod` | text | DRUH POZEMNÍ KOMUNIKACE (PČR: p36) |
| `druh_komunikace` | text | popisek kódu p36 z číselníku (DRUH POZEMNÍ KOMUNIKACE); neznámý kód = 'mimo číselník (kód)' (PČR: p36) |
| `druh_krizici_komunikace_kod` | text | DRUH KŘIŽUJÍCÍ KOMUNIKACE (PČR: p39) |
| `druh_krizici_komunikace` | text | popisek kódu p39 z číselníku (DRUH KŘIŽUJÍCÍ KOMUNIKACE); neznámý kód = 'mimo číselník (kód)' (PČR: p39) |
| `cislo_komunikace` | text | ČÍSLO POZEMNÍ KOMUNIKACE (PČR: p37) |
| `usmrceno` | int | usmrceno osob (PČR: p13a) |
| `tezce_zraneno` | int | těžce zraněno osob (PČR: p13b) |
| `lehce_zraneno` | int | lehce zraněno osob (PČR: p13c) |
| `skoda_kc` | int | celková hmotná škoda v Kč (z p14*100, hodnota už je v Kč, součet = 8 346,9 mil. Kč) (PČR: p14*100) |
| `skoda_vozidla_kc` | int | součet škod na vozidlech nehody v Kč (součet p53 × 100; p53 je ve stokorunách) (PČR: p53) |
| `skoda_mimo_vozidla_kc` | int | skoda_kc minus skoda_vozidla_kc v Kč; škoda mimo vozidla, obsah p14 nad rámec vozidel číselník neuvádí (PČR: p14*100, p53) |
| `skoda_mimo_vozidla` | bool | škoda mimo vozidla; True = skoda_mimo_vozidla_kc > 0 (PČR: p14*100, p53) |
| `teplota_prum` | float | denní průměrná teplota (°C), typ hodnoty AVG (ČHMÚ T) |
| `teplota_prum_stanice` | text | id stanice ČHMÚ (station_id), ze které pochází hodnota teplota_prum |
| `teplota_prum_km` | float | vzdálenost nehody od stanice u teplota_prum v km (EPSG:5514) |
| `teplota_min` | float | denní minimální teplota (°C) (ČHMÚ TMI) |
| `teplota_min_stanice` | text | id stanice ČHMÚ (station_id), ze které pochází hodnota teplota_min |
| `teplota_min_km` | float | vzdálenost nehody od stanice u teplota_min v km (EPSG:5514) |
| `teplota_max` | float | denní maximální teplota (°C) (ČHMÚ TMA) |
| `teplota_max_stanice` | text | id stanice ČHMÚ (station_id), ze které pochází hodnota teplota_max |
| `teplota_max_km` | float | vzdálenost nehody od stanice u teplota_max v km (EPSG:5514) |
| `srazky_mm` | float | denní úhrn srážek (mm); před 8:00 hodnota dne D-1 (ČHMÚ SRA) |
| `srazky_mm_stanice` | text | id stanice ČHMÚ (station_id), ze které pochází hodnota srazky_mm |
| `srazky_mm_km` | float | vzdálenost nehody od stanice u srazky_mm v km (EPSG:5514) |
| `snih_cm` | float | sněhová pokrývka (cm), ranní měření dne D+1 (po nehodě; pro popisnou analýzu) (ČHMÚ SCE) |
| `snih_cm_stanice` | text | id stanice ČHMÚ (station_id), ze které pochází hodnota snih_cm |
| `snih_cm_km` | float | vzdálenost nehody od stanice u snih_cm v km (EPSG:5514) |
| `snih_rano_cm` | float | sněhová pokrývka (cm), poslední ranní měření před nehodou (D, před 8:00 D-1; bez informace z budoucnosti; pro predikci) (ČHMÚ SCE) |
| `snih_rano_cm_stanice` | text | id stanice ČHMÚ (station_id), ze které pochází hodnota snih_rano_cm |
| `snih_rano_cm_km` | float | vzdálenost nehody od stanice u snih_rano_cm v km (EPSG:5514) |
| `vitr_max` | float | maximální rychlost větru; slabě ověřený posun (test jen 70 nehod) (ČHMÚ Fmax) |
| `vitr_max_stanice` | text | id stanice ČHMÚ (station_id), ze které pochází hodnota vitr_max |
| `vitr_max_km` | float | vzdálenost nehody od stanice u vitr_max v km (EPSG:5514) |
| `lat` | float | zeměpisná šířka WGS84 (stupně); NA = gps_ok False (PČR: d, e) |
| `lon` | float | zeměpisná délka WGS84 (stupně); NA = gps_ok False (PČR: d, e) |
| `gps_ok` | bool | True = souřadnice nenulové a v hrubém obdélníku ČR (lat 48,5-51,1; lon 12,0-18,9) (PČR: d, e) |
| `pocet_vozidel` | int | počet zúčastněných vozidel (PČR p34, shoduje se s počtem řádků ve fact_vozidlo) |
| `pocet_osob` | int | počet osob u nehody ve fact_osoba (osoby ve vozidlech i chodci) |
| `pocet_chodcu` | int | počet chodců u nehody |
| `ucast_motocyklu` | bool | účast motocyklu (druh vozidla p44 = 2) |
| `ucast_chodce` | bool | účast chodce (nehoda má záznam v tabulce chodců) |
| `ucast_cyklisty` | bool | účast jízdního kola (druh vozidla p44 = 13) |
| `ucast_nakladniho` | bool | účast nákladního vozidla (p44 = 5, 6, 7) |
| `max_vek_vozidla` | int | nejvyšší stáří vozidla v nehodě v letech (2025 - rok výroby); NA, pokud žádné vozidlo nemá rok výroby |
| `nejmladsi_ridic_jezdec_vek` | int | nejnižší platný věk osoby s rolí řidič/jezdec (PČR p59a = 1, tj. řidič jakéhokoli vozidla včetně jízdního kola, motocyklu a povozu); zahrnuje cyklisty a děti, nejde tedy o věk držitele řidičského oprávnění; NA, pokud věk neznámý |
| `alkohol_vinik` | text | alkohol u viníka: ano (p11 = 1, 3, 6-9), ne (2), odmítl zkoušku (4), nezjištěno (0 nezjišťováno) |
| `denni_doba` | text | denní doba z hodiny: noc 0-5, ráno 6-8, dopoledne 9-11, odpoledne 12-15, podvečer 16-19, večer 20-23, neznámá |
| `denni_doba_poradi` | int | pořadí kategorií sloupce denni_doba (1, 2, ...; neznámá je poslední) pro řazení v Power BI |
| `teplota_kat` | text | kategorie denní průměrné teploty (teplota_prum): mráz < 0, 0-5, 5-15, 15-25, > 25 °C, neznámá |
| `teplota_kat_poradi` | int | pořadí kategorií sloupce teplota_kat (1, 2, ...; neznámá je poslední) pro řazení v Power BI |
| `srazky_kat` | text | kategorie denního úhrnu srážek (srazky_mm): bez srážek, slabé (do 1 mm), střední (1-10 mm), silné (nad 10 mm), neznámá |
| `srazky_kat_poradi` | int | pořadí kategorií sloupce srazky_kat (1, 2, ...; neznámá je poslední) pro řazení v Power BI |
| `snih_kat` | text | sněhová pokrývka ze snih_cm (ranní měření dne D+1): bez sněhu / sníh > 0 cm / neznámá (pro popisnou analýzu) |
| `snih_kat_poradi` | int | pořadí kategorií sloupce snih_kat (1, 2, ...; neznámá je poslední) pro řazení v Power BI |
| `snih_rano_kat` | text | sněhová pokrývka ze snih_rano_cm (měření před nehodou): bez sněhu / sníh > 0 cm / neznámá (pro predikci) |
| `snih_rano_kat_poradi` | int | pořadí kategorií sloupce snih_rano_kat (1, 2, ...; neznámá je poslední) pro řazení v Power BI |
| `vek_nejstarsiho_vozidla_kat` | text | kategorie stáří nejstaršího vozidla nehody (max_vek_vozidla): 0-5, 6-10, 11-15, 16-20, > 20 let, neznámý |
| `vek_nejstarsiho_vozidla_kat_poradi` | int | pořadí kategorií sloupce vek_nejstarsiho_vozidla_kat (1, 2, ...; neznámá je poslední) pro řazení v Power BI |
| `pricina_skupina` | text | skupina hlavní příčiny nehody podle rozsahů kódů p12 v číselníku: nezaviněná řidičem (100), rychlost (2xx), předjíždění (3xx), přednost (4xx), způsob jízdy (5xx), technická závada (6xx) |
| `pricina_skupina_poradi` | int | pořadí kategorií sloupce pricina_skupina (1, 2, ...; neznámá je poslední) pro řazení v Power BI |
| `pricina_podskupina` | text | jako pricina_skupina, ale nesprávný způsob jízdy rozdělen na: nevěnování se řízení (508), nezvládnutí řízení (511), otáčení a couvání (504), jiný (zbytek 501-516) |
| `pricina_podskupina_poradi` | int | pořadí kategorií sloupce pricina_podskupina (1, 2, ...; neznámá je poslední) pro řazení v Power BI |
| `viditelnost_kratce` | text | zkrácený popisek viditelnosti (viditelnost_kod, p19), max. 30 znaků: den / noc s osvětlením / noc bez osvětlení, nezhoršená nebo zhoršená |
| `viditelnost_kratce_poradi` | int | pořadí kategorií sloupce viditelnost_kratce (1, 2, ...; neznámá je poslední) pro řazení v Power BI |
| `tezky_nasledek` | bool | cílová proměnná: usmrceno + tezce_zraneno > 0 |
| `nasledek_kategorie` | text | nejhorší následek nehody: usmrcení / těžké zranění / lehké zranění / jen hmotná škoda |

## `fact_vozidlo`

1 řádek = 1 vozidlo zúčastněné na nehodě. Řádků: 142709.

| Sloupec | Typ | Popis |
|---|---|---|
| `klic_vozidla` | text | klíč vozidla: id_nehody-id_vozidla (id_vozidla na 2 místa); primární klíč |
| `id_nehody` | text | IDENTIFIKAČNÍ ČÍSLO (PČR: p1) |
| `id_vozidla` | int | pořadové číslo vozidla v rámci nehody (v číselníku není, spolu s id_nehody tvoří klíč) (PČR: id_vozidla) |
| `druh_vozidla_kod` | text | DRUH VOZIDLA (PČR: p44) |
| `druh_vozidla` | text | popisek kódu p44 z číselníku (DRUH VOZIDLA); neznámý kód = 'mimo číselník (kód)' (PČR: p44) |
| `znacka_kod` | text | VÝROBNÍ ZNAČKA MOTOROVÉHO VOZIDLA (PČR: p45a) |
| `znacka` | text | popisek kódu p45a z číselníku (VÝROBNÍ ZNAČKA MOTOROVÉHO VOZIDLA); neznámý kód = 'mimo číselník (kód)' (PČR: p45a) |
| `udaj_o_vozidle` | text | ÚDAJE O VOZIDLE (PČR: p45b) |
| `pohon_kod` | text | DRUH POHONU / PALIVA (PČR: p45d) |
| `pohon` | text | popisek kódu p45d z číselníku (DRUH POHONU / PALIVA); neznámý kód = 'mimo číselník (kód)' (PČR: p45d) |
| `pneumatiky_kod` | text | DRUH PNEUMATIK NA VOZIDLE (PČR: p45f) |
| `pneumatiky` | text | popisek kódu p45f z číselníku (DRUH PNEUMATIK NA VOZIDLE); neznámý kód = 'mimo číselník (kód)' (PČR: p45f) |
| `rok_vyroby_dvojcisli` | text | ROK VÝROBY VOZIDLA (PČR: p47) |
| `charakteristika_vozidla_kod` | text | CHARAKTERISTIKA VOZIDLA (PČR: p48a) |
| `charakteristika_vozidla` | text | popisek kódu p48a z číselníku (CHARAKTERISTIKA VOZIDLA); neznámý kód = 'mimo číselník (kód)' (PČR: p48a) |
| `smyk_kod` | text | SMYK (PČR: p49) |
| `smyk` | text | popisek kódu p49 z číselníku (SMYK); neznámý kód = 'mimo číselník (kód)' (PČR: p49) |
| `stav_po_nehode_kod` | text | VOZIDLO PO NEHODĚ (PČR: p50a) |
| `stav_po_nehode` | text | popisek kódu p50a z číselníku (VOZIDLO PO NEHODĚ); neznámý kód = 'mimo číselník (kód)' (PČR: p50a) |
| `unik_hmot_kod` | text | ÚNIK PROVOZNÍCH, PŘEPRAVOVANÝCH HMOT (PČR: p50b) |
| `unik_hmot` | text | popisek kódu p50b z číselníku (ÚNIK PROVOZNÍCH, PŘEPRAVOVANÝCH HMOT); neznámý kód = 'mimo číselník (kód)' (PČR: p50b) |
| `vyprosteni_kod` | text | ZPŮSOB VYPROŠTĚNÍ OSOB Z VOZIDLA (PČR: p51) |
| `vyprosteni` | text | popisek kódu p51 z číselníku (ZPŮSOB VYPROŠTĚNÍ OSOB Z VOZIDLA); neznámý kód = 'mimo číselník (kód)' (PČR: p51) |
| `smer_jizdy_kod` | text | SMĚR JÍZDY NEBO POSTAVENÍ VOZIDLA (PČR: p52) |
| `smer_jizdy` | text | popisek kódu p52 z číselníku (SMĚR JÍZDY NEBO POSTAVENÍ VOZIDLA); neznámý kód = 'mimo číselník (kód)' (PČR: p52) |
| `kategorie_ridice_kod` | text | KATEGORIE ŘIDIČE (PČR: p55a) |
| `kategorie_ridice` | text | popisek kódu p55a z číselníku (KATEGORIE ŘIDIČE); neznámý kód = 'mimo číselník (kód)' (PČR: p55a) |
| `stav_ridice_kod` | text | STAV ŘIDIČE (PČR: p57) |
| `stav_ridice` | text | popisek kódu p57 z číselníku (STAV ŘIDIČE); neznámý kód = 'mimo číselník (kód)'; kód 2 = domněnka (pravděpodobně sloučené kódy 21/22) (PČR: p57) |
| `ovlivneni_ridice_kod` | text | VNĚJŠÍ OVLIVNĚNÍ ŘIDIČE (PČR: p58) |
| `ovlivneni_ridice` | text | popisek kódu p58 z číselníku (VNĚJŠÍ OVLIVNĚNÍ ŘIDIČE); neznámý kód = 'mimo číselník (kód)' (PČR: p58) |
| `skoda_vozidla_kc` | int | škoda na vozidle v Kč (p53 × 100; p53 je ve stokorunách) (PČR: p53) |
| `rok_vyroby` | int | rok výroby odvozený z dvojčíslí p47: 00-25 = 2000-2025, 26-99 = 1926-1999; XX a prázdné = NA |
| `vek_vozidla` | int | stáří vozidla v letech: 2025 - rok_vyroby; NA, pokud rok výroby neznámý |

## `fact_osoba`

1 řádek = 1 osoba (řidič, spolujezdec nebo chodec). Řádků: 150857.

| Sloupec | Typ | Popis |
|---|---|---|
| `id_osoby` | int | umělý primární klíč osoby (data PČR nemají ID osoby); stabilní jen při stejném pořadí řádků |
| `id_nehody` | text | IDENTIFIKAČNÍ ČÍSLO (PČR: p1) |
| `klic_vozidla` | text | klíč vozidla (id_nehody-id_vozidla), NA u chodců; cizí klíč do fact_vozidlo |
| `role_osoby` | text | role osoby: řidič (p59a = 1), spolujezdec (p59a = 2, 3, 4), chodec (tabulka chodců), neuvedeno (p59a prázdné) |
| `role_v_vozidle_kod` | text | OZNAČENÍ OSOBY (PČR: p59a) |
| `role_v_vozidle` | text | popisek kódu p59a z číselníku (OZNAČENÍ OSOBY); neznámý kód = 'mimo číselník (kód)' (PČR: p59a) |
| `ochranny_prvek_kod` | text | BLIŽŠÍ OZNAČENÍ OSOBY (PČR: p59b) |
| `ochranny_prvek` | text | popisek kódu p59b z číselníku (BLIŽŠÍ OZNAČENÍ OSOBY); neznámý kód = 'mimo číselník (kód)' (PČR: p59b) |
| `pohlavi_kod` | text | kód pohlaví osoby (PČR: p59c u osob ve vozidlech, p33c u chodců) |
| `pohlavi` | text | pohlaví osoby (popisek kódu) |
| `vek` | int | věk osoby (PČR: p59d / p33d); neplatné hodnoty (XX, záporné) = NA |
| `stat_kod` | text | kód státní příslušnosti osoby (PČR: p59e / p33e); číselník států není k dispozici |
| `prvni_pomoc_kod` | text | kód poskytnutí první pomoci (PČR: p59f / p33f) |
| `prvni_pomoc` | text | poskytnutí první pomoci (popisek kódu) |
| `nasledek_kod` | text | kód následku u osoby: 1 usmrcení, 2 těžké zranění, 3 lehké zranění, 4 bez zranění (PČR: p59g / p33g) |
| `nasledek` | text | následek u osoby (popisek kódu) |
| `kategorie_chodce_kod` | text | KATEGORIE CHODCE (PČR: p29) |
| `kategorie_chodce` | text | popisek kódu p29 z číselníku (KATEGORIE CHODCE); neznámý kód = 'mimo číselník (kód)' (PČR: p29) |
| `reflexni_prvky_kod` | text | REFLEXNÍ PRVKY U CHODCE (PČR: p29a) |
| `reflexni_prvky` | text | popisek kódu p29a z číselníku (REFLEXNÍ PRVKY U CHODCE); neznámý kód = 'mimo číselník (kód)' (PČR: p29a) |
| `osobni_prepravnik_kod` | text | CHODEC NA OSOBNÍM PŘEPRAVNÍKU (PČR: p29b) |
| `osobni_prepravnik` | text | popisek kódu p29b z číselníku (CHODEC NA OSOBNÍM PŘEPRAVNÍKU); neznámý kód = 'mimo číselník (kód)' (PČR: p29b) |
| `stav_chodce_kod` | text | STAV CHODCE (PČR: p30) |
| `stav_chodce` | text | popisek kódu p30 z číselníku (STAV CHODCE); neznámý kód = 'mimo číselník (kód)' (PČR: p30) |
| `alkohol_chodec_kod` | text | ALKOHOL U CHODCE PŘÍTOMEN (PČR: p30a) |
| `alkohol_chodec` | text | popisek kódu p30a z číselníku (ALKOHOL U CHODCE PŘÍTOMEN); neznámý kód = 'mimo číselník (kód)' (PČR: p30a) |
| `droga_chodec_kod` | text | DRUH DROGY U CHODCE (PČR: p30b) |
| `droga_chodec` | text | popisek kódu p30b z číselníku (DRUH DROGY U CHODCE); neznámý kód = 'mimo číselník (kód)' (PČR: p30b) |
| `chovani_chodce_kod` | text | CHOVÁNÍ CHODCE (PČR: p31) |
| `chovani_chodce` | text | popisek kódu p31 z číselníku (CHOVÁNÍ CHODCE); neznámý kód = 'mimo číselník (kód)' (PČR: p31) |
| `situace_chodce_kod` | text | SITUACE V MÍSTĚ NEHODY (PČR: p32) |
| `situace_chodce` | text | popisek kódu p32 z číselníku (SITUACE V MÍSTĚ NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p32) |

## `dim_datum`

1 řádek = 1 den roku 2025. Řádků: 365.

| Sloupec | Typ | Popis |
|---|---|---|
| `datum` | date | datum (primární klíč) |
| `den_v_tydnu_cislo` | int | den v týdnu, 1 = pondělí ... 7 = neděle |
| `den_v_tydnu` | text | název dne v týdnu |
| `vikend` | bool | sobota nebo neděle |
| `mesic` | int | číslo měsíce |
| `mesic_nazev` | text | název měsíce |
| `rocni_obdobi` | text | meteorologické roční období: jaro (3-5), léto (6-8), podzim (9-11), zima (12-2) |
| `statni_svatek` | bool | den pracovního klidu v ČR (13 svátků roku 2025 podle zákona č. 245/2000 Sb.) |
| `nazev_svatku` | text | název svátku |

## `dim_okres`

1 řádek = 1 okres (77, Praha jako jeden okres). Řádků: 77.

| Sloupec | Typ | Popis |
|---|---|---|
| `okres_kod` | text | kód okresu LAU 1 (CZ0xxx; Praha CZ0100), shodný s kódem ČSÚ; z polygonu RÚIAN |
| `okres` | text | název okresu z vrstvy OKRESY_P (RÚIAN); Praha = 'území Hlavního města Prahy' |
| `kraj_kod` | text | kód kraje NUTS 3 (CZ010 ... CZ080) z vrstvy okresů RÚIAN (NUTS3_KOD) |
| `kraj` | text | název kraje, do kterého okres patří (ČSÚ podle kódu NUTS 3 okresu z RÚIAN) |
| `obyvatele` | int | počet obyvatel okresu k 1. 1. 2025 (ČSÚ) |

## `dim_stanice`

1 řádek = 1 stanice ČHMÚ použitá u nějaké nehody. Řádků: 720.

| Sloupec | Typ | Popis |
|---|---|---|
| `station_id` | text | identifikátor stanice (WSI, např. 0-20000-0-11406) |
| `nazev` | text | název stanice (FULL_NAME) |
| `lat` | float | zeměpisná šířka stanice (GEOGR2), poslední známá poloha |
| `lon` | float | zeměpisná délka stanice (GEOGR1), poslední známá poloha |
| `vyska` | float | nadmořská výška stanice v metrech (ELEVATION) |
| `pouzita_pro` | text | proměnné počasí ve fact_nehoda, pro které stanice slouží jako zdroj (např. teplota_prum, srazky_mm) |
