# Profil datové matice pro CleverMiner

Generuje `src/11_ds_matrix.py`. Matice `data/processed/ds_matrix.parquet` (a `.csv`) má 1 řádek = 1 nehoda, 28 kategoriálních atributů a klíč `id_nehody` (jen k dohledání, do úloh se nepoužívá). Názvy atributů odpovídají [`data_model.md`](data_model.md); ve zdrojových tabulkách se nic nemění.

## Pravidla kategorizace

- Nominální atributy: kategorie pod 0.5 % nehod jsou sloučené do „jiné“; je-li řídká jen jedna kategorie (a „jiné“ ještě neexistuje), zůstane pod původním názvem. Neznámé hodnoty (neznámá / neznámý / nezjištěno / nezjišťováno) zůstávají samostatně, nic se neimputuje. Cílové sloupce a pořadové atributy se neslučují (jinak by zanikla třída cíle nebo by se rozbilo pořadí).
- Pořadové atributy jsou `pandas.Categorical(ordered=True)`; kategorie „neznámá“ / „neznámý“ je vždy poslední, v sekvencích (`seq`) CleverMineru ji proto zacházejte zvlášť (např. vynechat z úlohy nebo ji nepoužívat).
- Hodnoty typu bool jsou „ano“ / „ne“. `mesic` má 12 kategorií (přirozený kalendář), ostatní atributy nejvýše 10.

### Sloučené kategorie

| Atribut | Sloučeno do „jiné“ (počet nehod) | Nehod celkem |
|---|---|---|
| `druh_nehody` | srážka (s domácím zvířetem) (366); srážka (s tramvají) (359); srážka (s vlakem) (120) | 845 |
| `stav_povrchu` | náhlá změna stavu vozovky (námraza na mostu, místní náledí) (132); na vozovce je bláto (84); na vozovce je rozlitý olej, nafta apod. (34) | 250 |
| `drogy_vinik` | MET (metamfetamin) (176); AMP (amfetamin) (110); odmítnuto (59); THC (tetrahydrokanabinol) (58); OPI (opiáty) (39); benzodiazepin (3) | 445 |

## Přehled atributů

| Atribut | Typ | Kategorií | Neznámé | Cramérovo V s cílem |
|---|---|---|---|---|
| `kraj` | nominální | 14 | 0,0 % | 0,056 |
| `lokalita` | nominální | 2 | 0,0 % | 0,068 |
| `druh_komunikace` | nominální | 7 | 0,0 % | 0,074 |
| `smerove_pomery` | nominální | 7 | 0,0 % | 0,071 |
| `druh_nehody` | nominální | 8 | 0,0 % | 0,167 |
| `mesic` | pořadový | 12 | 0,0 % | 0,036 |
| `den_v_tydnu` | pořadový | 7 | 0,0 % | 0,006 |
| `vikend` | nominální | 2 | 0,0 % | 0,004 |
| `denni_doba` | pořadový | 7 | 15,7 % | 0,063 |
| `viditelnost_kratce` | nominální | 7 | 0,0 % | 0,022 |
| `stav_povrchu` | nominální | 8 | 0,0 % | 0,018 |
| `teplota_kat` | pořadový | 6 | 0,0 % | 0,033 |
| `srazky_kat` | pořadový | 5 | 0,0 % | 0,011 |
| `snih_kat` | nominální | 3 | 0,3 % | 0,015 |
| `snih_rano_kat` | nominální | 3 | 0,0 % | 0,012 |
| `pricina_skupina` | nominální | 6 | 0,0 % | 0,097 |
| `pricina_podskupina` | nominální | 9 | 0,0 % | 0,099 |
| `alkohol_vinik` | nominální | 4 | 35,8 % | 0,074 |
| `drogy_vinik` | nominální | 3 | 26,5 % | 0,027 |
| `ucast_chodce` | nominální | 2 | 0,0 % | 0,142 |
| `ucast_motocyklu` | nominální | 2 | 0,0 % | 0,126 |
| `ucast_cyklisty` | nominální | 2 | 0,0 % | 0,080 |
| `ucast_nakladniho` | nominální | 2 | 0,0 % | 0,001 |
| `vek_nejstarsiho_vozidla_kat` | pořadový | 6 | 7,0 % | 0,040 |
| `pocet_vozidel_kat` | pořadový | 3 | 0,0 % | 0,033 |
| `nejmladsi_ridic_jezdec_kat` | pořadový | 6 | 16,9 % | 0,068 |
| `tezky_nasledek` | nominální | 2 | 0,0 % | (cíl) |
| `nasledek_kategorie` | nominální | 4 | 0,0 % | (cíl) |

## Četnosti kategorií

### `kraj` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| Středočeský kraj | 13 850 | 16,2 % |
| Hlavní město Praha | 11 029 | 12,9 % |
| Moravskoslezský kraj | 9 209 | 10,8 % |
| Ústecký kraj | 8 561 | 10,0 % |
| Jihomoravský kraj | 5 533 | 6,5 % |
| Olomoucký kraj | 5 526 | 6,5 % |
| Plzeňský kraj | 4 792 | 5,6 % |
| Jihočeský kraj | 4 784 | 5,6 % |
| Liberecký kraj | 4 638 | 5,4 % |
| Královéhradecký kraj | 4 425 | 5,2 % |
| Pardubický kraj | 3 734 | 4,4 % |
| Kraj Vysočina | 3 608 | 4,2 % |
| Zlínský kraj | 3 462 | 4,0 % |
| Karlovarský kraj | 2 367 | 2,8 % |

### `lokalita` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| v obci | 61 604 | 72,0 % |
| mimo obec | 23 914 | 28,0 % |

### `druh_komunikace` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| komunikace místní | 46 057 | 53,9 % |
| silnice 2. třídy | 11 990 | 14,0 % |
| silnice 3. třídy | 11 085 | 13,0 % |
| silnice 1. třídy | 9 952 | 11,6 % |
| dálnice | 4 073 | 4,8 % |
| komunikace účelová (ostatní (parkoviště, odpočívky apod.)) | 2 101 | 2,5 % |
| komunikace účelová (polní a lesní cesty atd.) | 260 | 0,3 % |

### `smerove_pomery` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| přímý úsek | 59 324 | 69,4 % |
| zatáčka | 10 082 | 11,8 % |
| křižovatka styková - tříramenná | 6 098 | 7,1 % |
| křižovatka průsečná - čtyřramenná | 5 244 | 6,1 % |
| přímý úsek po projetí zatáčkou (do vzdálenosti cca 100 m od optického konce zatáčky) | 3 611 | 4,2 % |
| kruhový objezd | 1 071 | 1,3 % |
| křižovatka pěti a víceramenná | 88 | 0,1 % |

### `druh_nehody` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| srážka (s jedoucím nekolejovým vozidlem) | 25 306 | 29,6 % |
| srážka (s vozidlem zaparkovaným, odstaveným) | 23 936 | 28,0 % |
| srážka (s pevnou překážkou) | 21 468 | 25,1 % |
| havárie | 6 235 | 7,3 % |
| srážka (s chodcem) | 2 816 | 3,3 % |
| srážka (s lesní zvěří) | 2 580 | 3,0 % |
| jiný druh nehody | 2 332 | 2,7 % |
| jiné | 845 | 1,0 % |

### `mesic` (pořadový)

| Kategorie | Nehod | Podíl |
|---|---|---|
| leden | 6 919 | 8,1 % |
| únor | 5 820 | 6,8 % |
| březen | 6 707 | 7,8 % |
| duben | 6 645 | 7,8 % |
| květen | 7 183 | 8,4 % |
| červen | 7 735 | 9,0 % |
| červenec | 7 103 | 8,3 % |
| srpen | 7 633 | 8,9 % |
| září | 7 784 | 9,1 % |
| říjen | 7 746 | 9,1 % |
| listopad | 7 302 | 8,5 % |
| prosinec | 6 941 | 8,1 % |

### `den_v_tydnu` (pořadový)

| Kategorie | Nehod | Podíl |
|---|---|---|
| pondělí | 13 100 | 15,3 % |
| úterý | 12 415 | 14,5 % |
| středa | 13 340 | 15,6 % |
| čtvrtek | 13 067 | 15,3 % |
| pátek | 14 270 | 16,7 % |
| sobota | 10 180 | 11,9 % |
| neděle | 9 146 | 10,7 % |

### `vikend` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| ne | 66 192 | 77,4 % |
| ano | 19 326 | 22,6 % |

### `denni_doba` (pořadový)

| Kategorie | Nehod | Podíl |
|---|---|---|
| noc | 5 378 | 6,3 % |
| ráno | 10 385 | 12,1 % |
| dopoledne | 13 154 | 15,4 % |
| odpoledne | 19 825 | 23,2 % |
| podvečer | 16 476 | 19,3 % |
| večer | 6 867 | 8,0 % |
| neznámá | 13 433 | 15,7 % |

### `viditelnost_kratce` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| den, nezhoršená | 56 916 | 66,6 % |
| noc s osvětlením | 9 950 | 11,6 % |
| noc bez osvětlení | 5 813 | 6,8 % |
| den, zhoršená počasím | 5 402 | 6,3 % |
| den, soumrak/svítání | 4 044 | 4,7 % |
| noc s osvětlením, zhoršená | 1 807 | 2,1 % |
| noc bez osvětlení, zhoršená | 1 586 | 1,9 % |

### `stav_povrchu` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| povrch suchý (neznečištěný) | 63 728 | 74,5 % |
| povrch mokrý | 16 269 | 19,0 % |
| na vozovce je náledí, ujetý sníh (- neposypané) | 1 767 | 2,1 % |
| na vozovce je náledí, ujetý sníh (- posypané) | 1 072 | 1,3 % |
| jiný stav povrchu vozovky v době nehody | 1 041 | 1,2 % |
| povrch suchý (znečištěný (písek, prach, listí, štěrk atd.)) | 917 | 1,1 % |
| souvislá sněhová vrstva, rozbředlý sníh | 474 | 0,6 % |
| jiné | 250 | 0,3 % |

### `teplota_kat` (pořadový)

| Kategorie | Nehod | Podíl |
|---|---|---|
| mráz (< 0 °C) | 9 602 | 11,2 % |
| 0–5 °C | 15 759 | 18,4 % |
| 5–15 °C | 32 802 | 38,4 % |
| 15–25 °C | 26 457 | 30,9 % |
| > 25 °C | 894 | 1,0 % |
| neznámá | 4 | 0,0 % |

### `srazky_kat` (pořadový)

| Kategorie | Nehod | Podíl |
|---|---|---|
| bez srážek | 49 799 | 58,2 % |
| slabé (do 1 mm) | 13 968 | 16,3 % |
| střední (1–10 mm) | 18 045 | 21,1 % |
| silné (nad 10 mm) | 3 669 | 4,3 % |
| neznámá | 37 | 0,0 % |

### `snih_kat` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| bez sněhu | 79 750 | 93,3 % |
| sníh > 0 cm | 5 499 | 6,4 % |
| neznámá | 269 | 0,3 % |

### `snih_rano_kat` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| bez sněhu | 80 128 | 93,7 % |
| sníh > 0 cm | 5 353 | 6,3 % |
| neznámá | 37 | 0,0 % |

### `pricina_skupina` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| nesprávný způsob jízdy | 56 687 | 66,3 % |
| nepřiměřená rychlost jízdy | 11 969 | 14,0 % |
| nedání přednosti v jízdě | 10 844 | 12,7 % |
| nezaviněná řidičem | 4 505 | 5,3 % |
| nesprávné předjíždění | 1 220 | 1,4 % |
| technická závada vozidla | 293 | 0,3 % |

### `pricina_podskupina` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| jiný nesprávný způsob jízdy | 22 636 | 26,5 % |
| nevěnování se řízení | 18 300 | 21,4 % |
| nepřiměřená rychlost jízdy | 11 969 | 14,0 % |
| nedání přednosti v jízdě | 10 844 | 12,7 % |
| otáčení, couvání | 9 444 | 11,0 % |
| nezvládnutí řízení | 6 307 | 7,4 % |
| nezaviněná řidičem | 4 505 | 5,3 % |
| nesprávné předjíždění | 1 220 | 1,4 % |
| technická závada vozidla | 293 | 0,3 % |

### `alkohol_vinik` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| ne | 50 377 | 58,9 % |
| nezjištěno | 30 612 | 35,8 % |
| ano | 4 398 | 5,1 % |
| odmítl zkoušku | 131 | 0,2 % |

### `drogy_vinik` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| ne | 62 407 | 73,0 % |
| nezjišťováno | 22 628 | 26,5 % |
| jiné | 483 | 0,6 % |

### `ucast_chodce` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| ne | 82 519 | 96,5 % |
| ano | 2 999 | 3,5 % |

### `ucast_motocyklu` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| ne | 81 574 | 95,4 % |
| ano | 3 944 | 4,6 % |

### `ucast_cyklisty` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| ne | 81 405 | 95,2 % |
| ano | 4 113 | 4,8 % |

### `ucast_nakladniho` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| ne | 69 338 | 81,1 % |
| ano | 16 180 | 18,9 % |

### `vek_nejstarsiho_vozidla_kat` (pořadový)

| Kategorie | Nehod | Podíl |
|---|---|---|
| 0–5 let | 15 454 | 18,1 % |
| 6–10 let | 16 258 | 19,0 % |
| 11–15 let | 14 398 | 16,8 % |
| 16–20 let | 18 267 | 21,4 % |
| > 20 let | 15 146 | 17,7 % |
| neznámý | 5 995 | 7,0 % |

### `pocet_vozidel_kat` (pořadový)

| Kategorie | Nehod | Podíl |
|---|---|---|
| 1 | 33 506 | 39,2 % |
| 2 | 47 908 | 56,0 % |
| 3+ | 4 104 | 4,8 % |

### `nejmladsi_ridic_jezdec_kat` (pořadový)

| Kategorie | Nehod | Podíl |
|---|---|---|
| do 17 | 1 440 | 1,7 % |
| 18–24 | 13 726 | 16,1 % |
| 25–44 | 29 338 | 34,3 % |
| 45–64 | 20 422 | 23,9 % |
| 65+ | 6 167 | 7,2 % |
| neznámý | 14 425 | 16,9 % |

### `tezky_nasledek` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| ne | 83 691 | 97,9 % |
| ano | 1 827 | 2,1 % |

### `nasledek_kategorie` (nominální)

| Kategorie | Nehod | Podíl |
|---|---|---|
| jen hmotná škoda | 63 629 | 74,4 % |
| lehké zranění | 20 062 | 23,5 % |
| těžké zranění | 1 440 | 1,7 % |
| usmrcení | 387 | 0,5 % |

## Podíl těžkých následků podle kategorií (10 nejzajímavějších atributů)

Kritérium výběru: nejvyšší Cramérovo V atributu s cílem `tezky_nasledek` (viz tabulka výše; cílové sloupce vynecháno). Je to popisná statistika – říká, který atribut cíl nejvíc rozlišuje, nikoli proč. Průměr v datech je 2,1 %.

### `druh_nehody` (V = 0,167)

| Kategorie | Nehod | Těžký následek |
|---|---|---|
| havárie | 6 235 | 3,50 % |
| jiné | 845 | 3,31 % |
| jiný druh nehody | 2 332 | 2,53 % |
| srážka (s chodcem) | 2 816 | 13,00 % |
| srážka (s jedoucím nekolejovým vozidlem) | 25 306 | 3,35 % |
| srážka (s lesní zvěří) | 2 580 | 0,47 % |
| srážka (s pevnou překážkou) | 21 468 | 1,18 % |
| srážka (s vozidlem zaparkovaným, odstaveným) | 23 936 | 0,18 % |

### `ucast_chodce` (V = 0,142)

| Kategorie | Nehod | Těžký následek |
|---|---|---|
| ano | 2 999 | 12,94 % |
| ne | 82 519 | 1,74 % |

### `ucast_motocyklu` (V = 0,126)

| Kategorie | Nehod | Těžký následek |
|---|---|---|
| ano | 3 944 | 10,42 % |
| ne | 81 574 | 1,74 % |

### `pricina_podskupina` (V = 0,099)

| Kategorie | Nehod | Těžký následek |
|---|---|---|
| jiný nesprávný způsob jízdy | 22 636 | 1,33 % |
| nedání přednosti v jízdě | 10 844 | 4,71 % |
| nepřiměřená rychlost jízdy | 11 969 | 3,80 % |
| nesprávné předjíždění | 1 220 | 5,33 % |
| nevěnování se řízení | 18 300 | 1,28 % |
| nezaviněná řidičem | 4 505 | 2,44 % |
| nezvládnutí řízení | 6 307 | 1,70 % |
| otáčení, couvání | 9 444 | 0,43 % |
| technická závada vozidla | 293 | 0,34 % |

### `pricina_skupina` (V = 0,097)

| Kategorie | Nehod | Těžký následek |
|---|---|---|
| nedání přednosti v jízdě | 10 844 | 4,71 % |
| nepřiměřená rychlost jízdy | 11 969 | 3,80 % |
| nesprávné předjíždění | 1 220 | 5,33 % |
| nesprávný způsob jízdy | 56 687 | 1,21 % |
| nezaviněná řidičem | 4 505 | 2,44 % |
| technická závada vozidla | 293 | 0,34 % |

### `ucast_cyklisty` (V = 0,080)

| Kategorie | Nehod | Těžký následek |
|---|---|---|
| ano | 4 113 | 7,27 % |
| ne | 81 405 | 1,88 % |

### `druh_komunikace` (V = 0,074)

| Kategorie | Nehod | Těžký následek |
|---|---|---|
| dálnice | 4 073 | 2,01 % |
| komunikace místní | 46 057 | 1,31 % |
| komunikace účelová (ostatní (parkoviště, odpočívky apod.)) | 2 101 | 0,29 % |
| komunikace účelová (polní a lesní cesty atd.) | 260 | 5,00 % |
| silnice 1. třídy | 9 952 | 3,85 % |
| silnice 2. třídy | 11 990 | 3,53 % |
| silnice 3. třídy | 11 085 | 2,86 % |

### `alkohol_vinik` (V = 0,074)

| Kategorie | Nehod | Těžký následek |
|---|---|---|
| ano | 4 398 | 3,84 % |
| ne | 50 377 | 2,84 % |
| nezjištěno | 30 612 | 0,74 % |
| odmítl zkoušku | 131 | 0,76 % |

### `smerove_pomery` (V = 0,071)

| Kategorie | Nehod | Těžký následek |
|---|---|---|
| kruhový objezd | 1 071 | 1,31 % |
| křižovatka průsečná - čtyřramenná | 5 244 | 4,08 % |
| křižovatka pěti a víceramenná | 88 | 3,41 % |
| křižovatka styková - tříramenná | 6 098 | 3,74 % |
| přímý úsek | 59 324 | 1,49 % |
| přímý úsek po projetí zatáčkou (do vzdálenosti cca 100 m od optického konce zatáčky) | 3 611 | 4,18 % |
| zatáčka | 10 082 | 3,30 % |

### `nejmladsi_ridic_jezdec_kat` (V = 0,068)

| Kategorie | Nehod | Těžký následek |
|---|---|---|
| do 17 | 1 440 | 5,07 % |
| 18–24 | 13 726 | 2,29 % |
| 25–44 | 29 338 | 2,37 % |
| 45–64 | 20 422 | 2,62 % |
| 65+ | 6 167 | 3,10 % |
| neznámý | 14 425 | 0,12 % |

## Iniciální zhodnocení

- **Nevyváženost cíle**: těžký následek má 1 827 z 85 518 nehod (2,1 %). Při hledání pravidel proto bude `conf` jen v jednotkách procent; vhodnější je zadávat `aad` / `lift` oproti průměru (např. 4ft kvantifikátor `aad` nebo `lift`) a dostatečnou `Base`. Počet usmrcení je malý (387 nehod).
- **Atributy s ≥ 10 % neznámých hodnot**: `alkohol_vinik` (35,8 %), `drogy_vinik` (26,5 %), `nejmladsi_ridic_jezdec_kat` (16,9 %), `denni_doba` (15,7 %). Neznámá hodnota nechybí náhodně (viz [`data_model.md`](data_model.md), sekce Kategorizované sloupce), takže ji nelze jen vypustit bez ovlivnění výsledků.
- **Silně závislé dvojice atributů (Cramérovo V ≥ 0,5)**, které by se v úloze neměly kombinovat v ante i succ a jejichž pravidla budou částečně triviální:

  | Atribut 1 | Atribut 2 | V |
  |---|---|---|
  | `den_v_tydnu` | `vikend` | 1,00 |
  | `pricina_skupina` | `pricina_podskupina` | 1,00 |
  | `druh_nehody` | `ucast_chodce` | 0,97 |
  | `srazky_kat` | `snih_rano_kat` | 0,71 |
  | `druh_nehody` | `pocet_vozidel_kat` | 0,68 |
  | `lokalita` | `druh_komunikace` | 0,64 |
  | `snih_kat` | `snih_rano_kat` | 0,53 |
  | `kraj` | `drogy_vinik` | 0,52 |

  Nejsilnější z ostatních dvojic: `mesic` × `teplota_kat` (0,48), `druh_nehody` × `pricina_skupina` (0,47), `lokalita` × `druh_nehody` (0,45), `teplota_kat` × `snih_rano_kat` (0,42), `druh_nehody` × `pricina_podskupina` (0,41).
- `pricina_skupina` × `pricina_podskupina` je z konstrukce téměř deterministická (podskupina jen dělí jednu skupinu); `denni_doba` × `viditelnost_kratce` souvisí přirozeně (den / noc), V = 0,29.
- `den_v_tydnu` × `vikend` je totožná informace; do jedné úlohy dávejte jen jeden z nich.
- **Sníh**: `snih_kat` je z měření po nehodě (D+1), pro predikční úlohy použijte `snih_rano_kat`.
