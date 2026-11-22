# Datový model (hvězdicové schéma)

Generuje `src/09_build_model.py` do `data/processed/` (parquet a CSV v UTF-8). Parquet má u sloupců v metadatech popis (`description`). Počet nehod na 100 tisíc obyvatel se počítá v Power BI z `dim_okres.obyvatele`.

| Tabulka | Význam | Řádků | Sloupců | Primární klíč | Cizí klíče |
|---|---|---|---|---|---|
| `fact_nehoda` | 1 řádek = 1 nehoda | 85518 | 104 | `id_nehody` | okres_kod -> dim_okres.okres_kod; datum -> dim_datum.datum; <prvek>_stanice -> dim_stanice.station_id (7 sloupců) |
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

## `fact_nehoda`

1 řádek = 1 nehoda. Řádků: 85518.

| Sloupec | Typ | Popis |
|---|---|---|
| `id_nehody` | object | identifikační číslo nehody; primární klíč |
| `datum` | object | datum nehody (PČR p2a); cizí klíč do dim_datum |
| `hodina` | Int64 | hodina nehody 0-23 z p2b; NA = čas neznámý (p2b = 2560) (PČR: p2b) |
| `cas_kvalita` | object | kvalita času z p2b: přesný / jen hodina (minuta 60 = neznámá) / neznámý (hodina 25) (PČR: p2b) |
| `okres_kod` | object | kód okresu LAU 1 (CZ0xxx) z polygonu RÚIAN; cizí klíč do dim_okres |
| `okres_zpusob_prirazeni` | object | polygon / polygon_nejblizsi (do 500 m za hranicí) / tabulka_pcr (nehoda bez GPS, podle dvojice kraj_kod + okres_kod z PČR) |
| `kraj_pcr_kod` | object | kraj (PČR: p4a) |
| `kraj_pcr` | object | popisek kódu p4a z číselníku (kraj); neznámý kód = 'mimo číselník (kód)'; přiřazení kódů ke krajům NENÍ v číselníku PČR (kódy 01, 04, 07, 15 potvrdil autor, ostatní odvozeny z polohy nehod; ověřeno polygony okresů RÚIAN v kroku 08: 99,4-100 % nehod každého kódu leží v daném kraji) (PČR: p4a) |
| `okres_pcr_kod` | object | okres (PČR: p4b) |
| `utvar_pcr_kod` | object | útvar (PČR: p4c) |
| `lokalita_kod` | object | LOKALITA NEHODY (PČR: p5a) |
| `lokalita` | object | popisek kódu p5a z číselníku (LOKALITA NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p5a) |
| `druh_nehody_kod` | object | DRUH NEHODY (PČR: p6) |
| `druh_nehody` | object | popisek kódu p6 z číselníku (DRUH NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p6) |
| `druh_srazky_kod` | object | DRUH SRÁŽKY JEDOUCÍCH VOZIDEL (PČR: p7) |
| `druh_srazky` | object | popisek kódu p7 z číselníku (DRUH SRÁŽKY JEDOUCÍCH VOZIDEL); neznámý kód = 'mimo číselník (kód)' (PČR: p7) |
| `druh_prekazky_kod` | object | DRUH PEVNÉ PŘEKÁŽKY (PČR: p8) |
| `druh_prekazky` | object | popisek kódu p8 z číselníku (DRUH PEVNÉ PŘEKÁŽKY); neznámý kód = 'mimo číselník (kód)' (PČR: p8) |
| `druh_zvere_kod` | object | DRUH ZVĚŘE / ZVÍŘETE (PČR: p8a) |
| `druh_zvere` | object | popisek kódu p8a z číselníku (DRUH ZVĚŘE / ZVÍŘETE); neznámý kód = 'mimo číselník (kód)' (PČR: p8a) |
| `charakter_nehody_kod` | object | CHARAKTER NEHODY (PČR: p9) |
| `charakter_nehody` | object | popisek kódu p9 z číselníku (CHARAKTER NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p9) |
| `zavineni_kod` | object | ZAVINĚNÍ NEHODY (PČR: p10) |
| `zavineni` | object | popisek kódu p10 z číselníku (ZAVINĚNÍ NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p10) |
| `alkohol_vinik_kod` | object | ALKOHOL U VINÍKA NEHODY PŘÍTOMEN (PČR: p11) |
| `alkohol_vinik_detail` | object | popisek kódu p11 z číselníku (ALKOHOL U VINÍKA NEHODY PŘÍTOMEN); neznámý kód = 'mimo číselník (kód)' (PČR: p11) |
| `drogy_vinik_kod` | object | DROGY U VINÍKA NEHODY (PČR: p11a) |
| `drogy_vinik` | object | popisek kódu p11a z číselníku (DROGY U VINÍKA NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p11a) |
| `hlavni_pricina_kod` | object | HLAVNÍ PŘÍČINY NEHODY (PČR: p12) |
| `hlavni_pricina` | object | popisek kódu p12 z číselníku (HLAVNÍ PŘÍČINY NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p12) |
| `povrch_vozovky_kod` | object | DRUH POVRCHU VOZOVKY (PČR: p15) |
| `povrch_vozovky` | object | popisek kódu p15 z číselníku (DRUH POVRCHU VOZOVKY); neznámý kód = 'mimo číselník (kód)' (PČR: p15) |
| `stav_povrchu_kod` | object | STAV POVRCHU VOZOVKY V DOBĚ NEHODY (PČR: p16) |
| `stav_povrchu` | object | popisek kódu p16 z číselníku (STAV POVRCHU VOZOVKY V DOBĚ NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p16) |
| `stav_komunikace_kod` | object | STAV KOMUNIKACE (PČR: p17) |
| `stav_komunikace` | object | popisek kódu p17 z číselníku (STAV KOMUNIKACE); neznámý kód = 'mimo číselník (kód)' (PČR: p17) |
| `povetrnostni_podminky_kod` | object | POVĚTRNOSTNÍ PODMÍNKY V DOBĚ NEHODY (PČR: p18) |
| `povetrnostni_podminky` | object | popisek kódu p18 z číselníku (POVĚTRNOSTNÍ PODMÍNKY V DOBĚ NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p18) |
| `viditelnost_kod` | object | VIDITELNOST (PČR: p19) |
| `viditelnost` | object | popisek kódu p19 z číselníku (VIDITELNOST); neznámý kód = 'mimo číselník (kód)' (PČR: p19) |
| `rozhledove_pomery_kod` | object | ROZHLEDOVÉ POMĚRY (PČR: p20) |
| `rozhledove_pomery` | object | popisek kódu p20 z číselníku (ROZHLEDOVÉ POMĚRY); neznámý kód = 'mimo číselník (kód)' (PČR: p20) |
| `deleni_komunikace_kod` | object | DĚLENÍ KOMUNIKACE (PČR: p21) |
| `deleni_komunikace` | object | popisek kódu p21 z číselníku (DĚLENÍ KOMUNIKACE); neznámý kód = 'mimo číselník (kód)' (PČR: p21) |
| `situovani_nehody_kod` | object | SITUOVÁNÍ NEHODY NA KOMUNIKACI (PČR: p22) |
| `situovani_nehody` | object | popisek kódu p22 z číselníku (SITUOVÁNÍ NEHODY NA KOMUNIKACI); neznámý kód = 'mimo číselník (kód)' (PČR: p22) |
| `rizeni_provozu_kod` | object | ŘÍZENÍ PROVOZU V DOBĚ NEHODY (PČR: p23) |
| `rizeni_provozu` | object | popisek kódu p23 z číselníku (ŘÍZENÍ PROVOZU V DOBĚ NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p23) |
| `mistni_uprava_prednosti_kod` | object | MÍSTNÍ ÚPRAVA PŘEDNOSTI V JÍZDĚ (PČR: p24) |
| `mistni_uprava_prednosti` | object | popisek kódu p24 z číselníku (MÍSTNÍ ÚPRAVA PŘEDNOSTI V JÍZDĚ); neznámý kód = 'mimo číselník (kód)' (PČR: p24) |
| `specificke_misto_kod` | object | SPECIFICKÁ MÍSTA A OBJEKTY V MÍSTĚ NEHODY (PČR: p27) |
| `specificke_misto` | object | popisek kódu p27 z číselníku (SPECIFICKÁ MÍSTA A OBJEKTY V MÍSTĚ NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p27) |
| `smerove_pomery_kod` | object | SMĚROVÉ POMĚRY (PČR: p28) |
| `smerove_pomery` | object | popisek kódu p28 z číselníku (SMĚROVÉ POMĚRY); neznámý kód = 'mimo číselník (kód)' (PČR: p28) |
| `misto_nehody_kod` | object | MÍSTO DOPRAVNÍ NEHODY (PČR: p35) |
| `misto_nehody` | object | popisek kódu p35 z číselníku (MÍSTO DOPRAVNÍ NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p35) |
| `druh_komunikace_kod` | object | DRUH POZEMNÍ KOMUNIKACE (PČR: p36) |
| `druh_komunikace` | object | popisek kódu p36 z číselníku (DRUH POZEMNÍ KOMUNIKACE); neznámý kód = 'mimo číselník (kód)' (PČR: p36) |
| `druh_krizici_komunikace_kod` | object | DRUH KŘIŽUJÍCÍ KOMUNIKACE (PČR: p39) |
| `druh_krizici_komunikace` | object | popisek kódu p39 z číselníku (DRUH KŘIŽUJÍCÍ KOMUNIKACE); neznámý kód = 'mimo číselník (kód)' (PČR: p39) |
| `cislo_komunikace` | object | ČÍSLO POZEMNÍ KOMUNIKACE (PČR: p37) |
| `usmrceno` | Int64 | usmrceno osob (PČR: p13a) |
| `tezce_zraneno` | Int64 | těžce zraněno osob (PČR: p13b) |
| `lehce_zraneno` | Int64 | lehce zraněno osob (PČR: p13c) |
| `skoda_kc` | Int64 | celková hmotná škoda v Kč (z p14*100, hodnota už je v Kč, součet = 8 346,9 mil. Kč) (PČR: p14*100) |
| `skoda_vozidla_kc` | Int64 | součet škod na vozidlech nehody v Kč (součet p53 × 100; p53 je ve stokorunách) (PČR: p53) |
| `skoda_mimo_vozidla_kc` | Int64 | skoda_kc minus skoda_vozidla_kc v Kč; škoda mimo vozidla, obsah p14 nad rámec vozidel číselník neuvádí (PČR: p14*100, p53) |
| `skoda_mimo_vozidla` | boolean | škoda mimo vozidla; True = skoda_mimo_vozidla_kc > 0 (PČR: p14*100, p53) |
| `teplota_prum` | float64 | denní průměrná teplota (°C), typ hodnoty AVG (ČHMÚ T) |
| `teplota_prum_stanice` | object | id stanice ČHMÚ (station_id), ze které pochází hodnota teplota_prum |
| `teplota_prum_km` | float64 | vzdálenost nehody od stanice u teplota_prum v km (EPSG:5514) |
| `teplota_min` | float64 | denní minimální teplota (°C) (ČHMÚ TMI) |
| `teplota_min_stanice` | object | id stanice ČHMÚ (station_id), ze které pochází hodnota teplota_min |
| `teplota_min_km` | float64 | vzdálenost nehody od stanice u teplota_min v km (EPSG:5514) |
| `teplota_max` | float64 | denní maximální teplota (°C) (ČHMÚ TMA) |
| `teplota_max_stanice` | object | id stanice ČHMÚ (station_id), ze které pochází hodnota teplota_max |
| `teplota_max_km` | float64 | vzdálenost nehody od stanice u teplota_max v km (EPSG:5514) |
| `srazky_mm` | float64 | denní úhrn srážek (mm); před 8:00 hodnota dne D-1 (ČHMÚ SRA) |
| `srazky_mm_stanice` | object | id stanice ČHMÚ (station_id), ze které pochází hodnota srazky_mm |
| `srazky_mm_km` | float64 | vzdálenost nehody od stanice u srazky_mm v km (EPSG:5514) |
| `snih_cm` | float64 | sněhová pokrývka (cm), ranní měření dne D+1 (po nehodě; pro popisnou analýzu) (ČHMÚ SCE) |
| `snih_cm_stanice` | object | id stanice ČHMÚ (station_id), ze které pochází hodnota snih_cm |
| `snih_cm_km` | float64 | vzdálenost nehody od stanice u snih_cm v km (EPSG:5514) |
| `snih_rano_cm` | float64 | sněhová pokrývka (cm), poslední ranní měření před nehodou (D, před 8:00 D-1; bez informace z budoucnosti; pro predikci) (ČHMÚ SCE) |
| `snih_rano_cm_stanice` | object | id stanice ČHMÚ (station_id), ze které pochází hodnota snih_rano_cm |
| `snih_rano_cm_km` | float64 | vzdálenost nehody od stanice u snih_rano_cm v km (EPSG:5514) |
| `vitr_max` | float64 | maximální rychlost větru; slabě ověřený posun (test jen 70 nehod) (ČHMÚ Fmax) |
| `vitr_max_stanice` | object | id stanice ČHMÚ (station_id), ze které pochází hodnota vitr_max |
| `vitr_max_km` | float64 | vzdálenost nehody od stanice u vitr_max v km (EPSG:5514) |
| `lat` | float64 | zeměpisná šířka WGS84 (stupně); NA = gps_ok False (PČR: d, e) |
| `lon` | float64 | zeměpisná délka WGS84 (stupně); NA = gps_ok False (PČR: d, e) |
| `gps_ok` | bool | True = souřadnice nenulové a v hrubém obdélníku ČR (lat 48,5-51,1; lon 12,0-18,9) (PČR: d, e) |
| `pocet_vozidel` | Int64 | počet zúčastněných vozidel (PČR p34, shoduje se s počtem řádků ve fact_vozidlo) |
| `pocet_osob` | Int64 | počet osob u nehody ve fact_osoba (osoby ve vozidlech i chodci) |
| `pocet_chodcu` | Int64 | počet chodců u nehody |
| `ucast_motocyklu` | bool | účast motocyklu (druh vozidla p44 = 2) |
| `ucast_chodce` | boolean | účast chodce (nehoda má záznam v tabulce chodců) |
| `ucast_cyklisty` | bool | účast jízdního kola (druh vozidla p44 = 13) |
| `ucast_nakladniho` | bool | účast nákladního vozidla (p44 = 5, 6, 7) |
| `max_vek_vozidla` | Int64 | nejvyšší stáří vozidla v nehodě v letech (2025 - rok výroby); NA, pokud žádné vozidlo nemá rok výroby |
| `nejmladsi_ridic_jezdec_vek` | Int64 | nejnižší platný věk osoby s rolí řidič/jezdec (PČR p59a = 1, tj. řidič jakéhokoli vozidla včetně jízdního kola, motocyklu a povozu); zahrnuje cyklisty a děti, nejde tedy o věk držitele řidičského oprávnění; NA, pokud věk neznámý |
| `alkohol_vinik` | object | alkohol u viníka: ano (p11 = 1, 3, 6-9), ne (2), odmítl zkoušku (4), nezjištěno (0 nezjišťováno) |
| `tezky_nasledek` | bool | cílová proměnná: usmrceno + tezce_zraneno > 0 |
| `nasledek_kategorie` | object | nejhorší následek nehody: usmrcení / těžké zranění / lehké zranění / jen hmotná škoda |

## `fact_vozidlo`

1 řádek = 1 vozidlo zúčastněné na nehodě. Řádků: 142709.

| Sloupec | Typ | Popis |
|---|---|---|
| `klic_vozidla` | object | klíč vozidla: id_nehody-id_vozidla (id_vozidla na 2 místa); primární klíč |
| `id_nehody` | object | IDENTIFIKAČNÍ ČÍSLO (PČR: p1) |
| `id_vozidla` | Int64 | pořadové číslo vozidla v rámci nehody (v číselníku není, spolu s id_nehody tvoří klíč) (PČR: id_vozidla) |
| `druh_vozidla_kod` | object | DRUH VOZIDLA (PČR: p44) |
| `druh_vozidla` | object | popisek kódu p44 z číselníku (DRUH VOZIDLA); neznámý kód = 'mimo číselník (kód)' (PČR: p44) |
| `znacka_kod` | object | VÝROBNÍ ZNAČKA MOTOROVÉHO VOZIDLA (PČR: p45a) |
| `znacka` | object | popisek kódu p45a z číselníku (VÝROBNÍ ZNAČKA MOTOROVÉHO VOZIDLA); neznámý kód = 'mimo číselník (kód)' (PČR: p45a) |
| `udaj_o_vozidle` | object | ÚDAJE O VOZIDLE (PČR: p45b) |
| `pohon_kod` | object | DRUH POHONU / PALIVA (PČR: p45d) |
| `pohon` | object | popisek kódu p45d z číselníku (DRUH POHONU / PALIVA); neznámý kód = 'mimo číselník (kód)' (PČR: p45d) |
| `pneumatiky_kod` | object | DRUH PNEUMATIK NA VOZIDLE (PČR: p45f) |
| `pneumatiky` | object | popisek kódu p45f z číselníku (DRUH PNEUMATIK NA VOZIDLE); neznámý kód = 'mimo číselník (kód)' (PČR: p45f) |
| `rok_vyroby_dvojcisli` | object | ROK VÝROBY VOZIDLA (PČR: p47) |
| `charakteristika_vozidla_kod` | object | CHARAKTERISTIKA VOZIDLA (PČR: p48a) |
| `charakteristika_vozidla` | object | popisek kódu p48a z číselníku (CHARAKTERISTIKA VOZIDLA); neznámý kód = 'mimo číselník (kód)' (PČR: p48a) |
| `smyk_kod` | object | SMYK (PČR: p49) |
| `smyk` | object | popisek kódu p49 z číselníku (SMYK); neznámý kód = 'mimo číselník (kód)' (PČR: p49) |
| `stav_po_nehode_kod` | object | VOZIDLO PO NEHODĚ (PČR: p50a) |
| `stav_po_nehode` | object | popisek kódu p50a z číselníku (VOZIDLO PO NEHODĚ); neznámý kód = 'mimo číselník (kód)' (PČR: p50a) |
| `unik_hmot_kod` | object | ÚNIK PROVOZNÍCH, PŘEPRAVOVANÝCH HMOT (PČR: p50b) |
| `unik_hmot` | object | popisek kódu p50b z číselníku (ÚNIK PROVOZNÍCH, PŘEPRAVOVANÝCH HMOT); neznámý kód = 'mimo číselník (kód)' (PČR: p50b) |
| `vyprosteni_kod` | object | ZPŮSOB VYPROŠTĚNÍ OSOB Z VOZIDLA (PČR: p51) |
| `vyprosteni` | object | popisek kódu p51 z číselníku (ZPŮSOB VYPROŠTĚNÍ OSOB Z VOZIDLA); neznámý kód = 'mimo číselník (kód)' (PČR: p51) |
| `smer_jizdy_kod` | object | SMĚR JÍZDY NEBO POSTAVENÍ VOZIDLA (PČR: p52) |
| `smer_jizdy` | object | popisek kódu p52 z číselníku (SMĚR JÍZDY NEBO POSTAVENÍ VOZIDLA); neznámý kód = 'mimo číselník (kód)' (PČR: p52) |
| `kategorie_ridice_kod` | object | KATEGORIE ŘIDIČE (PČR: p55a) |
| `kategorie_ridice` | object | popisek kódu p55a z číselníku (KATEGORIE ŘIDIČE); neznámý kód = 'mimo číselník (kód)' (PČR: p55a) |
| `stav_ridice_kod` | object | STAV ŘIDIČE (PČR: p57) |
| `stav_ridice` | object | popisek kódu p57 z číselníku (STAV ŘIDIČE); neznámý kód = 'mimo číselník (kód)'; kód 2 = domněnka (pravděpodobně sloučené kódy 21/22) (PČR: p57) |
| `ovlivneni_ridice_kod` | object | VNĚJŠÍ OVLIVNĚNÍ ŘIDIČE (PČR: p58) |
| `ovlivneni_ridice` | object | popisek kódu p58 z číselníku (VNĚJŠÍ OVLIVNĚNÍ ŘIDIČE); neznámý kód = 'mimo číselník (kód)' (PČR: p58) |
| `skoda_vozidla_kc` | Int64 | škoda na vozidle v Kč (p53 × 100; p53 je ve stokorunách) (PČR: p53) |
| `rok_vyroby` | Int64 | rok výroby odvozený z dvojčíslí p47: 00-25 = 2000-2025, 26-99 = 1926-1999; XX a prázdné = NA |
| `vek_vozidla` | Int64 | stáří vozidla v letech: 2025 - rok_vyroby; NA, pokud rok výroby neznámý |

## `fact_osoba`

1 řádek = 1 osoba (řidič, spolujezdec nebo chodec). Řádků: 150857.

| Sloupec | Typ | Popis |
|---|---|---|
| `id_osoby` | int64 | umělý primární klíč osoby (data PČR nemají ID osoby); stabilní jen při stejném pořadí řádků |
| `id_nehody` | object | IDENTIFIKAČNÍ ČÍSLO (PČR: p1) |
| `klic_vozidla` | object | klíč vozidla (id_nehody-id_vozidla), NA u chodců; cizí klíč do fact_vozidlo |
| `role_osoby` | object | role osoby: řidič (p59a = 1), spolujezdec (p59a = 2, 3, 4), chodec (tabulka chodců), neuvedeno (p59a prázdné) |
| `role_v_vozidle_kod` | object | OZNAČENÍ OSOBY (PČR: p59a) |
| `role_v_vozidle` | object | popisek kódu p59a z číselníku (OZNAČENÍ OSOBY); neznámý kód = 'mimo číselník (kód)' (PČR: p59a) |
| `ochranny_prvek_kod` | object | BLIŽŠÍ OZNAČENÍ OSOBY (PČR: p59b) |
| `ochranny_prvek` | object | popisek kódu p59b z číselníku (BLIŽŠÍ OZNAČENÍ OSOBY); neznámý kód = 'mimo číselník (kód)' (PČR: p59b) |
| `pohlavi_kod` | object | kód pohlaví osoby (PČR: p59c u osob ve vozidlech, p33c u chodců) |
| `pohlavi` | object | pohlaví osoby (popisek kódu) |
| `vek` | Int64 | věk osoby (PČR: p59d / p33d); neplatné hodnoty (XX, záporné) = NA |
| `stat_kod` | object | kód státní příslušnosti osoby (PČR: p59e / p33e); číselník států není k dispozici |
| `prvni_pomoc_kod` | object | kód poskytnutí první pomoci (PČR: p59f / p33f) |
| `prvni_pomoc` | object | poskytnutí první pomoci (popisek kódu) |
| `nasledek_kod` | object | kód následku u osoby: 1 usmrcení, 2 těžké zranění, 3 lehké zranění, 4 bez zranění (PČR: p59g / p33g) |
| `nasledek` | object | následek u osoby (popisek kódu) |
| `kategorie_chodce_kod` | object | KATEGORIE CHODCE (PČR: p29) |
| `kategorie_chodce` | object | popisek kódu p29 z číselníku (KATEGORIE CHODCE); neznámý kód = 'mimo číselník (kód)' (PČR: p29) |
| `reflexni_prvky_kod` | object | REFLEXNÍ PRVKY U CHODCE (PČR: p29a) |
| `reflexni_prvky` | object | popisek kódu p29a z číselníku (REFLEXNÍ PRVKY U CHODCE); neznámý kód = 'mimo číselník (kód)' (PČR: p29a) |
| `osobni_prepravnik_kod` | object | CHODEC NA OSOBNÍM PŘEPRAVNÍKU (PČR: p29b) |
| `osobni_prepravnik` | object | popisek kódu p29b z číselníku (CHODEC NA OSOBNÍM PŘEPRAVNÍKU); neznámý kód = 'mimo číselník (kód)' (PČR: p29b) |
| `stav_chodce_kod` | object | STAV CHODCE (PČR: p30) |
| `stav_chodce` | object | popisek kódu p30 z číselníku (STAV CHODCE); neznámý kód = 'mimo číselník (kód)' (PČR: p30) |
| `alkohol_chodec_kod` | object | ALKOHOL U CHODCE PŘÍTOMEN (PČR: p30a) |
| `alkohol_chodec` | object | popisek kódu p30a z číselníku (ALKOHOL U CHODCE PŘÍTOMEN); neznámý kód = 'mimo číselník (kód)' (PČR: p30a) |
| `droga_chodec_kod` | object | DRUH DROGY U CHODCE (PČR: p30b) |
| `droga_chodec` | object | popisek kódu p30b z číselníku (DRUH DROGY U CHODCE); neznámý kód = 'mimo číselník (kód)' (PČR: p30b) |
| `chovani_chodce_kod` | object | CHOVÁNÍ CHODCE (PČR: p31) |
| `chovani_chodce` | object | popisek kódu p31 z číselníku (CHOVÁNÍ CHODCE); neznámý kód = 'mimo číselník (kód)' (PČR: p31) |
| `situace_chodce_kod` | object | SITUACE V MÍSTĚ NEHODY (PČR: p32) |
| `situace_chodce` | object | popisek kódu p32 z číselníku (SITUACE V MÍSTĚ NEHODY); neznámý kód = 'mimo číselník (kód)' (PČR: p32) |

## `dim_datum`

1 řádek = 1 den roku 2025. Řádků: 365.

| Sloupec | Typ | Popis |
|---|---|---|
| `datum` | object | datum (primární klíč) |
| `den_v_tydnu_cislo` | int32 | den v týdnu, 1 = pondělí ... 7 = neděle |
| `den_v_tydnu` | object | název dne v týdnu |
| `vikend` | bool | sobota nebo neděle |
| `mesic` | int32 | číslo měsíce |
| `mesic_nazev` | object | název měsíce |
| `rocni_obdobi` | object | meteorologické roční období: jaro (3-5), léto (6-8), podzim (9-11), zima (12-2) |
| `statni_svatek` | bool | den pracovního klidu v ČR (13 svátků roku 2025 podle zákona č. 245/2000 Sb.) |
| `nazev_svatku` | object | název svátku |

## `dim_okres`

1 řádek = 1 okres (77, Praha jako jeden okres). Řádků: 77.

| Sloupec | Typ | Popis |
|---|---|---|
| `okres_kod` | object | kód okresu LAU 1 (CZ0xxx; Praha CZ0100), shodný s kódem ČSÚ; z polygonu RÚIAN |
| `okres` | object | název okresu z vrstvy OKRESY_P (RÚIAN); Praha = 'území Hlavního města Prahy' |
| `kraj_kod` | object | kód kraje NUTS 3 (CZ010 ... CZ080) z vrstvy okresů RÚIAN (NUTS3_KOD) |
| `kraj` | object | název kraje, do kterého okres patří (ČSÚ podle kódu NUTS 3 okresu z RÚIAN) |
| `obyvatele` | Int64 | počet obyvatel okresu k 1. 1. 2025 (ČSÚ) |

## `dim_stanice`

1 řádek = 1 stanice ČHMÚ použitá u nějaké nehody. Řádků: 720.

| Sloupec | Typ | Popis |
|---|---|---|
| `station_id` | object | identifikátor stanice (WSI, např. 0-20000-0-11406) |
| `nazev` | object | název stanice (FULL_NAME) |
| `lat` | float64 | zeměpisná šířka stanice (GEOGR2), poslední známá poloha |
| `lon` | float64 | zeměpisná délka stanice (GEOGR1), poslední známá poloha |
| `vyska` | float64 | nadmořská výška stanice v metrech (ELEVATION) |
| `pouzita_pro` | object | proměnné počasí ve fact_nehoda, pro které stanice slouží jako zdroj (např. teplota_prum, srazky_mm) |
