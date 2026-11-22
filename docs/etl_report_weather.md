# ETL report – počasí ČHMÚ k nehodám

Generuje `src/07_join_weather.py` (vstupy: `pcr_nehody_geo`, `chmi_stations`, `chmi_daily`, `weather_timing_test.csv`). Výstup: `data/interim/nehody_pocasi.parquet`, 1 řádek = 1 nehoda (včetně nehod s `gps_ok = False`, které mají hodnoty NA), spojuje se s tabulkou nehod přes `id_nehody`.

## Parametry

Nejbližší stanice daného prvku, která má hodnotu pro příslušný den, nejvýše **30 km** (vzdálenost v EPSG:5514). Parametry jsou v `src/weather_params.py`.

| Sloupec | Prvek ČHMÚ | Posun dne | Ranní hranice | Popis |
|---|---|---|---|---|
| `teplota_prum` | T | D+0 | – | denní průměrná teplota (°C), typ hodnoty AVG |
| `teplota_min` | TMI | D+0 | – | denní minimální teplota (°C) |
| `teplota_max` | TMA | D+0 | – | denní maximální teplota (°C) |
| `srazky_mm` | SRA | D+0 | před 8:00 posun −1 | denní úhrn srážek (mm); před 8:00 hodnota dne D-1 |
| `snih_cm` | SCE | D+1 | – | sněhová pokrývka (cm), ranní měření dne D+1 (po nehodě; pro popisnou analýzu) |
| `snih_rano_cm` | SCE | D+0 | před 8:00 posun −1 | sněhová pokrývka (cm), poslední ranní měření před nehodou (D, před 8:00 D-1; bez informace z budoucnosti; pro predikci) |
| `vitr_max` | Fmax | D+0 | – | maximální rychlost větru; slabě ověřený posun (test jen 70 nehod) |

U nehod s neznámým časem (`hodina` = NA) se ranní hranice neuplatní. Pro každou proměnnou jsou ve výstupu i sloupce `<název>_stanice` (id stanice) a `<název>_km` (vzdálenost v km).

## Kontroly

- Řádků: nehody 85518 → `nehody_pocasi` 85518; duplicitní `id_nehody`: 0.
- Nehody s `gps_ok = True`: 85514; `gps_ok = False`: 4 (nulové souřadnice, všechny hodnoty počasí NA).

| Sloupec | Nehod s hodnotou | % všech nehod | % nehod s gps_ok | Medián km | P95 km | Max km | Použitých stanic | Rozsah hodnot |
|---|---|---|---|---|---|---|---|---|
| `teplota_prum` | 85514 | 100,00 % | 100,00 % | 5,0 | 13,2 | 25,7 | 256 | -15,8 až 29,3 |
| `teplota_min` | 85514 | 100,00 % | 100,00 % | 5,0 | 13,2 | 25,7 | 255 | -22,9 až 23,7 |
| `teplota_max` | 85514 | 100,00 % | 100,00 % | 5,0 | 13,2 | 25,7 | 255 | -9,7 až 37,3 |
| `srazky_mm` | 85481 | 99,96 % | 99,96 % | 3,1 | 7,7 | 14,3 | 714 | 0,0 až 85,3 |
| `snih_cm` | 85249 | 99,69 % | 99,69 % | 3,7 | 8,7 | 14,3 | 643 | 0,0 až 131,0 |
| `snih_rano_cm` | 85481 | 99,96 % | 99,96 % | 3,7 | 8,8 | 14,3 | 643 | 0,0 až 133,0 |
| `vitr_max` | 85514 | 100,00 % | 100,00 % | 5,8 | 13,7 | 25,7 | 208 | 0,0 až 39,6 |

Kontrola výsledných proměnných (stejné skupiny nehod jako v testu časování, AUC 0,5 = žádný rozdíl):

| Sloupec | Skupiny | Nehod (skup. 1 + skup. 2) | AUC |
|---|---|---|---|
| `srazky_mm` | déšť (p18 = 3, 4) vs neztížené (p18 = 1) | 6073 + 75517 | 0,849 |
| `snih_cm` | sněžení (p18 = 5) vs neztížené (p18 = 1) | 1110 + 75447 | 0,905 |
| `snih_rano_cm` | sněžení (p18 = 5) vs neztížené (p18 = 1) | 1262 + 75517 | 0,761 |
| `teplota_min` | náledí/námraza (p16 = 5, 6, 9) vs suchý/mokrý (p16 = 1, 2, 3) | 2971 + 80910 | 0,907 |

## AUC z testu časování (`07_test_weather_timing.py`)

AUC, jak dobře hodnota prvku s datem D-1, D a D+1 odliší nehody s hlášeným počasím (skupina 1) od nehod bez něj (skupina 2); nejlepší varianta je tučně. Podrobnosti v `docs/data_dictionary.md`, sekce „Rozhodnutí – časování počasí ČHMÚ“.

| Test | Skupina 1 / 2 (nehod) | AUC D-1 | AUC D | AUC D+1 |
|---|---|---|---|---|
| SRA × déšť | 6034 / 74922 | 0,704 | **0,830** | 0,575 |
| SCE × sněžení | 1098 / 74571 | 0,639 | 0,816 | **0,905** |
| SCE × sníh na vozovce | 3045 / 79923 | 0,670 | 0,800 | **0,830** |
| TMI × náledí/námraza | 2776 / 80650 | 0,896 | **0,905** | 0,890 |
| T × náledí/námraza | 2776 / 80650 | 0,922 | **0,929** | 0,914 |
| TMA × náledí/námraza | 2776 / 80650 | 0,914 | **0,933** | 0,922 |
| Fmax × nárazový vítr | 70 / 75162 | 0,656 | **0,929** | 0,741 |

## Poznámky k použití

- `vitr_max` (Fmax) je **slabě ověřený**: posun D se opírá o test jen se 70 nehodami nárazového větru.
- `snih_cm` (D+1) je ranní měření po nehodě a hodí se k popisné analýze. Pro predikci je určen `snih_rano_cm` (poslední ranní měření před nehodou: D, u nehod před 8:00 D-1). U nehod s neznámým časem se použije D, které může být měřeno až po nehodě (nejvýše několik hodin).
- Denní prvky `srazky_mm`, `teplota_*` a `vitr_max` jsou denní souhrny, které zčásti pokrývají i dobu po nehodě; pro predikci je proto nutné s tím počítat.
- `srazky_mm` se před 8:00 bere z předchozího dne (hodnota ČHMÚ s datem D platí od rána D do rána D+1).
- Hodnota nemusí pocházet z nejbližší stanice vůbec, ale z nejbližší stanice s hodnotou pro daný den; vzdálenost je proto uložena ke každé hodnotě.
