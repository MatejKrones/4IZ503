# Datový slovník – data Policie ČR 2025

Vygenerováno skriptem `src/02_explore_pcr.py`. Nic zde není odhadnuto z dat bez označení: význam sloupců je z číselníku *Položky formuláře*, typ je buď z popisu v číselníku, nebo podle toho, zda číselník obsahuje seznam kódů.

## Obsah archivu a formát

Archiv `data2025` obsahuje 5 souborů s příponou `.xls`, ve skutečnosti jde o **HTML tabulky** (`<TR>`, `<TH>`, `<TD>`), nikoli o Excel ani CSV. Oddělovač tedy neexistuje; hodnoty jsou v buňkách `<TD>`. Každý řádek má o jednu prázdnou buňku navíc oproti hlavičce.

| Soubor | Tabulka | Kódování | Řádků | Sloupců | Buněk navíc/řádek | Popis |
|---|---|---|---|---|---|---|
| Inehody.xls | nehody | utf-8 | 85518 | 38 | [1] | jedna řádka = jedna dopravní nehoda |
| IVozidla.xls | vozidla | utf-8 | 142709 | 21 | [1] | jedna řádka = jedno vozidlo zúčastněné na nehodě |
| Inasledky.xls | nasledky | utf-8 | 147686 | 9 | [1] | jedna řádka = jedna osoba ve vozidle (následky ve vozidle) |
| Ichodci.xls | chodci | utf-8 | 3171 | 14 | [1] | jedna řádka = jeden chodec (následky na chodcích) |
| IntGPS.xls | gps | cp1250 | 85518 | 7 | [1] | jedna řádka = souřadnice a místopis jedné nehody |

## Nesrovnalosti mezi číselníkem a daty (k ověření, zatím neřešeno)

- `p2b` (čas, 4 znaky HHMM): 17212 řádků má hodinu > 23 nebo minutu > 59 (např. 2560, 1560, 1460, 1360, 1260). Číselník jejich význam neuvádí – nehádat, ověřit.
- Kódy uvedené v číselníku víckrát (sloučeny do jednoho záznamu): p44: kód 18 (jiný druh vozidla / koloběžka), p45a: kód 3 (AVIA / AVIA (autobusy)), p45a: kód 4 (BMW / BMW (motocykly)).
- Kódy, které se vyskytují v datech, ale nejsou v číselníku, jsou uvedeny v poznámce u příslušného sloupce („Mimo číselník“).
- Souřadnice `d`, `e` jsou záporná celá čísla; souřadnicový systém není v číselníku uveden.
- Sloupce `h`, `i`, `j`, `k` (GPS) a `p38`, `p48b`, `p55b`, `p56` nejsou v číselníku popsány.

## Vazby mezi tabulkami

Klíčem nehody je sloupec **`p1`** (identifikační číslo, text o 12 znaků). Všechny tabulky se napojují na `nehody.p1`.

| Vazba | Kardinalita (ověřeno v datech) | Nespárované |
|---|---|---|
| nehody — gps (`p1`) | 1:1 (duplicit `p1`: nehody 0, gps 0) | nehody bez gps: 0; gps bez nehody: 0 |
| nehody — vozidla (`p1`) | 1:n, vozidel na nehodu min 1, max 13, průměr 1.67 | nehody bez vozidla: 0; vozidla bez nehody: 0 |
| vozidla: klíč (`p1`, `id_vozidla`) | unikátní (duplicit: 0) | — |
| vozidla — nasledky (`p1`, `id_vozidla`) | 1:n, osob na vozidlo min 1, max 33, průměr 1.23; osoby nemají vlastní ID | následky bez vozidla: 0; vozidla bez následků: 22828 |
| nehody — chodci (`p1`) | 1:n, chodců na nehodu max 7; chodci nemají vlastní ID | chodci bez nehody: 0; nehody s chodcem: 2999 |

Kontroly konzistence:

- Počet vozidel v tabulce `vozidla` odpovídá `nehody.p34` u 100.0 % nehod.
- Usmrceno: součet `p13a` = 421; osoby s kódem 1 v `p59g` + `p33g` = 421.
- Těžce zraněno: součet `p13b` = 1647; osoby s kódem 2 v `p59g` + `p33g` = 1647.
- Součty se shodují. Počty osob v `nehody` (`p13`) tedy lze odvodit z tabulek osob.
- Zcela shodných řádků: nasledky 267, chodci 15 (u tabulek bez ID osoby nejde jednoznačně říct, zda jde o duplicitu, nebo o dvě osoby se stejnými údaji).

## Jak je v číselníku zapsán význam kódů

List `POLOŽKY`: sloupec 0 = číslo položky ve formuláři, sloupec 1 = kód položky (`p13`), podpoložky (`p13a`) nebo kód hodnoty (`1`, `2`; někdy rozsah `11-18`), sloupec 2 = význam, sloupec 3 = bližší definice. Hodnoty v datech jsou textové a občas zleva doplněné nulou (`01`), proto se při porovnání s číselníkem `01` a `1` berou jako stejný kód. Naparsováno 80 položek/podpoložek.

## Tabulka `nehody` (Inehody.xls)

jedna řádka = jedna dopravní nehoda. Řádků: 85518, sloupců: 38.

| Sloupec | Význam (číselník) | Typ | Unikátních | % prázdných | Poznámka |
|---|---|---|---|---|---|
| `p1` | IDENTIFIKAČNÍ ČÍSLO | ID | 85518 | 0.0 | identifikační číslo nehody |
| `p2a` | den, měsíc, rok | datum | 365 | 0.0 | formát dd.mm.rrrr |
| `p2b` | čas | čas | 1431 | 0.0 | text HHMM; význam případných hodnot pro 'neznámo' není v číselníku |
| `p4a` | kraj | kategoriální | 14 | 0.0 | kód kraje; číselník krajů není v XLSX |
| `p4b` | okres | kategoriální | 17 | 0.0 | kód okresu; číselník okresů není v XLSX |
| `p4c` | útvar | kategoriální | 30 | 0.0 | kód útvaru; číselník útvarů není v XLSX |
| `p5a` | LOKALITA NEHODY | kategoriální | 2 | 0.0 | Kódy: 1=v obci; 2=mimo obec. |
| `p6` | DRUH NEHODY | kategoriální | 10 | 0.0 | Kódů v číselníku: 10. |
| `p7` | DRUH SRÁŽKY JEDOUCÍCH VOZIDEL | kategoriální | 5 | 0.0 | Kódy: 1=čelní; 2=boční; 3=z boku; 4=zezadu; 0=nepřichází v úvahu (nejedná se o srážku jedoucích vozidel). |
| `p8` | DRUH PEVNÉ PŘEKÁŽKY | kategoriální | 10 | 0.0 | Kódů v číselníku: 10. |
| `p8a` | DRUH ZVĚŘE / ZVÍŘETE | kategoriální | 20 | 0.0 | Kódů v číselníku: 23. |
| `p9` | CHARAKTER NEHODY | kategoriální | 2 | 0.0 | Kódy: 1=nehoda (s následky na životě); 2=nehoda (pouze s hmotnou škodou). |
| `p10` | ZAVINĚNÍ NEHODY | kategoriální | 8 | 0.0 | Kódy: 1=řidičem (motorového vozidla); 2=řidičem (nemotorového vozidla); 3=chodcem; 4=lesní zvěří, domácím zvířectvem; 5=jiným účastníkem silničního provozu; 6=závadou komunikace; 7=technickou závadou vozidla; 0=jiné zavinění. |
| `p11` | ALKOHOL U VINÍKA NEHODY PŘÍTOMEN | kategoriální | 9 | 0.0 | Kódů v číselníku: 10. |
| `p11a` | DROGY U VINÍKA NEHODY | kategoriální | 9 | 0.0 | Kódů v číselníku: 9. |
| `p12` | HLAVNÍ PŘÍČINY NEHODY | kategoriální | 64 | 0.0 | Kódů v číselníku: 76. |
| `p13a` | usmrceno osob | spojitý (počet) | 5 | 0.0 | počet usmrcených osob |
| `p13b` | těžce zraněno osob | spojitý (počet) | 5 | 0.0 | počet těžce zraněných osob |
| `p13c` | lehce zraněno osob | spojitý (počet) | 15 | 0.0 | počet lehce zraněných osob |
| `p14*100` | CELKOVÁ HMOTNÁ ŠKODA v Kč | spojitý | 893 | 0.0 | hmotná škoda v Kč; v názvu sloupce je '*100', jednotku je nutné ověřit |
| `p15` | DRUH POVRCHU VOZOVKY | kategoriální | 7 | 0.0 | Mimo číselník: 115 řádků, např. 0. Kódy: 1=dlažba; 2=živice; 3=beton; 4=panely; 5=štěrk; 6=jiný nezpevněný povrch. |
| `p16` | STAV POVRCHU VOZOVKY V DOBĚ NEHODY | kategoriální | 10 | 0.0 | Kódů v číselníku: 10. |
| `p17` | STAV KOMUNIKACE | kategoriální | 12 | 0.0 | Kódů v číselníku: 12. |
| `p18` | POVĚTRNOSTNÍ PODMÍNKY V DOBĚ NEHODY | kategoriální | 8 | 0.0 | Kódy: 1=neztížené; 2=mlha; 3=na počátku deště, slabý déšť, mrholení apod.; 4=déšť; 5=sněžení; 6=tvoří se námraza, náledí; 7=nárazový vítr (boční, vichřice apod.); 0=jiné ztížené. |
| `p19` | VIDITELNOST | kategoriální | 7 | 0.0 | Kódy: 1=ve dne (viditelnost nezhoršená vlivem povětrnostních podmínek); 2=ve dne (zhoršená viditelnost (svítání, soumrak)); 3=ve dne (zhoršená viditelnost vlivem povětrnostních podmínek (mlha, sněžení, déšť apod.)); 4=v noci (s veřejným osvětlením, viditelnost nezhoršená vlivem povětrnostních podmínek); 5=v noci (s veřejným osvětlením, zhoršená viditelnost vlivem povětrnostních podmínek (mlha, déšť, sněžení apod.)); 6=v noci (bez veřejného osvětlení, viditelnost nezhoršená vlivem povětrnostních podmínek); 7=v noci (bez veřejného osvětlení, viditelnost zhoršená vlivem povětrnostních podmínek (mlha, déšť, sněžení apod.)). |
| `p20` | ROZHLEDOVÉ POMĚRY | kategoriální | 7 | 0.0 | Kódy: 1=dobré; 2=špatné (vlivem okolní zástavby (budovy, plné zábradlí apod.)); 3=špatné (vlivem průběhu komunikace, nebo podéllného profilu nebo trasování (nepřehledný vrchol stoupání, zářez komunikace apod.)); 4=špatné (vlivem vegetace - trvale (stromy, keře apod.)); 5=špatné (vlivem vegetace - přechodně (tráva, obilí apod.)); 6=výhled zakryt stojícím vozidlem; 0=jiné špatné. |
| `p21` | DĚLENÍ KOMUNIKACE | kategoriální | 7 | 0.0 | Kódy: 1=dvoupruhová; 2=třípruhová; 3=čtyřpruhová s dělícím pásem; 4=čtyřpruhová s dělící čarou; 5=vícepruhová; 6=rychlostní komunikace; 0=žádná z uvedených. |
| `p22` | SITUOVÁNÍ NEHODY NA KOMUNIKACI | kategoriální | 10 | 0.0 | Kódů v číselníku: 10. |
| `p23` | ŘÍZENÍ PROVOZU V DOBĚ NEHODY | kategoriální | 4 | 0.0 | Kódy: 1=policistou nebo jiným pověřeným orgánem; 2=světelným signalizačním zařízením; 3=místní úprava; 0=žádný způsob řízení provozu. |
| `p24` | MÍSTNÍ ÚPRAVA PŘEDNOSTI V JÍZDĚ | kategoriální | 6 | 0.0 | Kódy: 1=světelná signalilzace přepnuta na přerušovanou žlutou; 2=světelná signalizace mimo provoz; 3=přednost vyznačena dopravními značkami; 4=přednost vyznačena přenosnými dopravními značkami nebo zařízením; 5=přednost nevyznačena - vyplývá z pravidel silníčního provozu; 0=žádná místní úprava. |
| `p27` | SPECIFICKÁ MÍSTA A OBJEKTY V MÍSTĚ NEHODY | kategoriální | 12 | 0.0 | Mimo číselník: 746 řádků, např. 52, 51. Kódů v číselníku: 11. |
| `p28` | SMĚROVÉ POMĚRY | kategoriální | 7 | 0.0 | Kódy: 1=přímý úsek; 2=přímý úsek po projetí zatáčkou ((do vzdálenosti cca 100 m od optického konce zatáčky)); 3=zatáčka; 4=křižovatka průsečná - čtyřramenná; 5=křižovatka styková - tříramenná; 6=křižovatka pěti a víceramenná; 7=kruhový objezd. |
| `p34` | POČET ZÚČASTNĚNÝCH VOZIDEL | spojitý (počet) | 12 | 0.0 | počet zúčastněných vozidel |
| `p35` | MÍSTO DOPRAVNÍ NEHODY | kategoriální | 19 | 0.0 | Kódy: 0=mimo křižovatku; 10=na kžižovatce (jedná-li se o křížení místních komunikací, účelových komunikací nebo jde o mezilehlou křižovatku (na sledovaném úseku ve sledovaných městech)); 11-18=uvnitř zóny 1-8 předmětné křižovatky; 19=na křižovatce (uvnitř hranic křižovatky definovaných pro systém evidence nehod (zóna 9)); 22-28=na vjezdové nebo výjezdové části větve při mimoúrovňovém křížení; 29=mimo zónu 11-19 a 22-28. |
| `p36` | DRUH POZEMNÍ KOMUNIKACE | kategoriální | 7 | 0.0 | Kódů v číselníku: 9. |
| `p37` | ČÍSLO POZEMNÍ KOMUNIKACE | kategoriální | 4033 | 55.6 | číslo pozemní komunikace (kód, ne číslo k počítání) |
| `p38` | — (není v číselníku) | neurčeno | 10858 | 56.4 | v číselníku není seznam kódů |
| `p39` | DRUH KŘIŽUJÍCÍ KOMUNIKACE | kategoriální | 7 | 85.3 | Kódy: 1=silnice 1. třídy; 2=silnice 2. třídy; 3=silnice 3. třídy; 6=místní komunikace; 7=účelová komunikace; 9=větev mimoúrovňové křižovatky. |

## Tabulka `vozidla` (IVozidla.xls)

jedna řádka = jedno vozidlo zúčastněné na nehodě. Řádků: 142709, sloupců: 21.

| Sloupec | Význam (číselník) | Typ | Unikátních | % prázdných | Poznámka |
|---|---|---|---|---|---|
| `p1` | IDENTIFIKAČNÍ ČÍSLO | ID | 85518 | 0.0 | identifikační číslo nehody |
| `id_vozidla` | — (není v číselníku) | ID | 17 | 0.0 | pořadové číslo vozidla v rámci nehody |
| `p44` | DRUH VOZIDLA | kategoriální | 18 | 0.0 | Mimo číselník: 943 řádků, např. 19. Kódů v číselníku: 17. |
| `p45a` | VÝROBNÍ ZNAČKA MOTOROVÉHO VOZIDLA | kategoriální | 86 | 0.8 | Kódů v číselníku: 100. |
| `p45b` | ÚDAJE O VOZIDLE | spojitý | 242 | 17.4 | údaj závisí na druhu vozidla (objem, hmotnost, obsaditelnost) |
| `p45d` | DRUH POHONU / PALIVA | kategoriální | 8 | 3.9 | Kódy: 1=diesel; 2=benzín; 3=LPG; 4=CNG; 5=elektro; 6=hybridní; 7=vodík; 0=nezjištěno/žádné. |
| `p45f` | DRUH PNEUMATIK NA VOZIDLE | kategoriální | 5 | 19.9 | Kódy: 1=letní; 2=zimní; 3=celoroční; 0=nezjištěno. |
| `p47` | ROK VÝROBY VOZIDLA | spojitý | 76 | 10.1 | poslední dvojčíslí roku výroby, 'XX' = nezjištěno |
| `p48a` | CHARAKTERISTIKA VOZIDLA | kategoriální | 23 | 12.5 | Kódů v číselníku: 22. |
| `p48b` | — (není v číselníku) | neurčeno | 10 | 12.5 | v číselníku není seznam kódů |
| `p49` | SMYK | kategoriální | 3 | 12.5 | Kódy: 1=ano; 0=ne. |
| `p50a` | VOZIDLO PO NEHODĚ | kategoriální | 6 | 9.5 | Kódy: 1=nedošlo k požáru; 2=došlo k požáru; 3=řidič ujel (- zjištěn); 4=řidič ujel (utekl) (- nezjištěn); 0=žádná z uvedených. |
| `p50b` | ÚNIK PROVOZNÍCH, PŘEPRAVOVANÝCH HMOT | kategoriální | 5 | 12.5 | Kódy: 1=došlo k úniku pohonných hmot, oleje, chladícího média apod.; 2=došlo k úniku jiných nebezpečných látek (- pevných); 3=došlo k úniku jiných nebezpečných látek (- kapalných); 4=došlo k úniku jiných nebezpečných látek (- plynných); 0=žádné z uvedených. |
| `p51` | ZPŮSOB VYPROŠTĚNÍ OSOB Z VOZIDLA | kategoriální | 4 | 12.5 | Kódy: 1=nebylo třeba užít násilí; 2=použitím páčidel apod.; 3=použitím speciální vyprošťovací techniky. |
| `p52` | SMĚR JÍZDY NEBO POSTAVENÍ VOZIDLA | kategoriální | 56 | 0.0 | Mimo číselník: 17900 řádků, např. 0. Kódy: 1=vozidlo jedoucí - ve měru staničení (na komunikaci); 2=vozidlo odstavené, parkující (- ve směru staničení (na komunikaci)); 3=vozidlo jedoucí - proti směru staničení (na komunikaci); 4=vozidlo odstavené, parkující (- proti směru staničení (na komunikaci)); 5=vozidlo jedoucí - na komunikaci bez staničení; 6=vozidlo odstavené, parkující (- na komunikaci bez staničení); 10-99=zachycuje postavení vozidla při nehodě na křižovatce. |
| `p53` | ŠKODA NA VOZIDLE | spojitý | 228 | 0.0 | škoda na vozidle ve stokorunách |
| `p55a` | KATEGORIE ŘIDIČE | kategoriální | 11 | 16.1 | Kódů v číselníku: 10. |
| `p55b` | — (není v číselníku) | neurčeno | 6 | 29.9 | v číselníku není seznam kódů |
| `p56` | — (není v číselníku) | neurčeno | 91 | 0.0 | v číselníku není seznam kódů |
| `p57` | STAV ŘIDIČE | kategoriální | 11 | 29.9 | Mimo číselník: 1853 řádků, např. 2. Kódů v číselníku: 11. |
| `p58` | VNĚJŠÍ OVLIVNĚNÍ ŘIDIČE | kategoriální | 7 | 29.9 | Kódy: 1=řidič nebyl ovlivněn; 2=oslněn sluncem; 3=oslněn světlomety jiného vozidla; 4=ovlivněn jednáním jiného účastníka silničního provozu; 5=ovlivněn při vyhýbání lesní zvěří, domácímu zvířectvu apod.; 0=jiné ovlivnění. |

## Tabulka `nasledky` (Inasledky.xls)

jedna řádka = jedna osoba ve vozidle (následky ve vozidle). Řádků: 147686, sloupců: 9.

| Sloupec | Význam (číselník) | Typ | Unikátních | % prázdných | Poznámka |
|---|---|---|---|---|---|
| `p1` | IDENTIFIKAČNÍ ČÍSLO | ID | 85465 | 0.0 | identifikační číslo nehody |
| `id_vozidla` | — (není v číselníku) | ID | 11 | 0.0 | pořadové číslo vozidla v rámci nehody |
| `p59a` | OZNAČENÍ OSOBY | kategoriální | 5 | 12.8 | Kódy: 1=řidič; 2=spolucestující na předním sedadle vedle řidiče nebo spolujezdec (cestující) na motocyklu, jízdním kole; 3=spolucestující na zadním sedadle; 4=ostatní spolucestující (i v postranním vozíku motocyklu). |
| `p59b` | BLIŽŠÍ OZNAČENÍ OSOBY | kategoriální | 9 | 13.3 | Kódy: 1=s přilbou (pouze u motocyklistů, příp.cyklistů); 2=bez přilby (pouze u motocyklistů, příp.cyklistů); 3=připoutaný bezpečnostními pásy (i na zadních sedadlech); 4=nepřipoutaný bezpečnostními pásy; 5=sedící v dětské sedačce; 6=vozidlo nevybaveno dětskou sedačkou; 7=bezpečnostní vak (airbag) v činnosti - osoba připoutaná; 8=bezpečnostní vak (airbag) v činnosti - osoba nepřipoutaná. |
| `p59c` | POHLAVÍ OSOBY | kategoriální | 5 | 13.3 | Kódy: 1=muž; 2=žena; 3=chlapec (do 15 let); 4=dívka (do 15 let). |
| `p59d` | VĚK OSOBY | spojitý | 114 | 2.8 | věk osoby |
| `p59e` | STÁTNÍ PŘÍSLUŠNOST (STÁT) | kategoriální | 119 | 13.3 | státní příslušnost; číselník států není v XLSX |
| `p59f` | POSKYTNUTÍ PRVNÍ POMOCI | kategoriální | 7 | 13.3 | Kódy: 1=nebylo třeba poskytnout; 2=poskytnuto osádkou vozidel zúčastněných na nehodě; 3=jinou osobou; 4=leteckou záchrannou službou; 5=vozidlem RZP; 6=nebyla poskytnuta, ale bylo nutno poskytnout. |
| `p59g` | NÁSLEDKY | kategoriální | 5 | 11.0 | Kódy: 1=usmrcení; 2=těžké zranění; 3=lehké zranění; 4=bez zranění. |

## Tabulka `chodci` (Ichodci.xls)

jedna řádka = jeden chodec (následky na chodcích). Řádků: 3171, sloupců: 14.

| Sloupec | Význam (číselník) | Typ | Unikátních | % prázdných | Poznámka |
|---|---|---|---|---|---|
| `p1` | IDENTIFIKAČNÍ ČÍSLO | ID | 2999 | 0.0 | identifikační číslo nehody |
| `p29` | KATEGORIE CHODCE | kategoriální | 5 | 0.0 | Kódy: 1=muž; 2=žena; 3=dítě (do 15 let); 4=skupina dětí; 5=jiná skupina. |
| `p29a` | REFLEXNÍ PRVKY U CHODCE | kategoriální | 3 | 0.5 | Kódy: 1=Ano; 2=Ne. |
| `p29b` | CHODEC NA OSOBNÍM PŘEPRAVNÍKU | kategoriální | 3 | 0.5 | Kódy: 1=Ano; 2=Ne. |
| `p30` | STAV CHODCE | kategoriální | 8 | 0.0 | Kódů v číselníku: 10. |
| `p30a` | ALKOHOL U CHODCE PŘÍTOMEN | kategoriální | 8 | 0.0 | Kódů v číselníku: 10. |
| `p30b` | DRUH DROGY U CHODCE | kategoriální | 6 | 0.0 | Kódů v číselníku: 9. |
| `p31` | CHOVÁNÍ CHODCE | kategoriální | 9 | 0.0 | Mimo číselník: 794 řádků, např. 0. Kódy: 1=správné, přiměřené; 2=špatný odhad vzdálenosti a rychlosti vozidla; 3=náhlé vstoupení do vozovky (z chodníku, krajnice); 4=náhlé vstoupení do vozovky (z nástupního nebo dělícího ostrůvku); 5=zmatené, zbrklé , nerozhodné jednání; 6=náhlá změna směru chůze; 7=náraz do vozidla z boku; 8=hra dětí na vozovce. |
| `p32` | SITUACE V MÍSTĚ NEHODY | kategoriální | 11 | 0.0 | Kódů v číselníku: 11. |
| `p33c` | pohlaví osoby | kategoriální | 4 | 0.0 | Kódy: 1=muž; 2=žena; 3=chlapec (do 15 let); 4=dívka (do 15 let). |
| `p33d` | věk chodce | spojitý | 108 | 0.0 | věk chodce |
| `p33e` | státní příslušnost (stát) | kategoriální | 47 | 0.0 | státní příslušnost; číselník států není v XLSX |
| `p33f` | poskytnutí první pomoci | kategoriální | 6 | 0.0 | Kódy: 1=nebylo třeba poskytnout; 2=poskytnuta osádkou vozidel zúčastněných na nehodě; 3=jinou osobou; 4=leteckou záchrannou službou; 5=vozidlem RZP; 6=neybyla poskytnuta, ale bylo nutno poskytnout. |
| `p33g` | následky | kategoriální | 4 | 0.0 | Kódy: 1=usmrcení; 2=těžké zranění; 3=lehké zranění; 4=bez zranění. |

## Tabulka `gps` (IntGPS.xls)

jedna řádka = souřadnice a místopis jedné nehody. Řádků: 85518, sloupců: 7.

| Sloupec | Význam (číselník) | Typ | Unikátních | % prázdných | Poznámka |
|---|---|---|---|---|---|
| `p1` | IDENTIFIKAČNÍ ČÍSLO | ID | 85518 | 0.0 | identifikační číslo nehody |
| `d` | souřadnice X | spojitý | 66329 | 0.0 | souřadnice X (podle číselníku); souřadnicový systém nutno ověřit |
| `e` | souřadnice Y | spojitý | 71629 | 0.0 | souřadnice Y (podle číselníku); souřadnicový systém nutno ověřit |
| `h` | — (není v číselníku) | neurčeno | 6298 | 0.0 | v číselníku není seznam kódů |
| `i` | — (není v číselníku) | neurčeno | 453 | 99.3 | v číselníku není seznam kódů |
| `j` | — (není v číselníku) | neurčeno | 358 | 99.5 | v číselníku není seznam kódů |
| `k` | — (není v číselníku) | neurčeno | 7 | 0.0 | v číselníku není seznam kódů |

## Rozhodnutí o čištění

Rozhodnutí z konzultace nad daty. Stav: **implementováno** (provádí skript
`src/04_clean_pcr.py`). Čísla níže byla ověřena v surových datech.

### Čas nehody (`p2b`)
- Ověřeno: hodina je vždy 0–23 nebo 25, minuta vždy 0–59 nebo 60; jiné vzory se nevyskytují.
  Hodina 25 se vyskytuje jen jako `2560` (13 433 řádků). Minuta 60 s platnou hodinou: 3 779 řádků.
  Platný čas: 68 306 řádků.
- Kontrola: rozdělení hodin u `MM = 60` a u platného času se liší nejvýše o 1,1 procentního bodu.
- Rozhodnutí: `hodina` = HH pro HH 0–23 (i při MM = 60), jinak NA. Minuty se nepoužívají.
  Nový sloupec `cas_kvalita`: **přesný** (HH ≤ 23, MM ≤ 59), **jen hodina** (HH ≤ 23, MM = 60),
  **neznámý** (HH = 25).

### Hmotná škoda
- `skoda_kc` = `p14*100` **bez násobení**. Důkaz: součet hodnot je 8 346 912 600 Kč = 8 346,9 mil. Kč,
  což odpovídá oficiálnímu údaji PČR za 2025; po vynásobení stem by vyšlo 834 691 mil. Kč.
  Hodnoty jsou celé stokoruny (žádná nemá desetinnou část), hvězdička v názvu sloupce je zbytek
  z formuláře.
- `skoda_vozidla_kc` = `p53 × 100` (číselník: škoda ve stokorunách). Důkaz (součty přes vozidla
  každé nehody, `p14` porovnáno se součtem `p53`):
  - `p14 ≥ Σp53` platí u 100 % nehod bez násobení i po něm, test sám tedy jednotky nerozliší;
  - rozhoduje vztah `p14` a `100·Σp53`: u 76 966 nehod s nenulovým `p14` i `Σp53` není žádný případ
    `p14 < 100·Σp53`; `p14 = 100·Σp53` přesně platí u 71,1 % a `p14 > 100·Σp53` u 28,9 % (medián rozdílu 10 000 Kč);
  - Σp53 × 100 = 7 267,0 mil. Kč (87 % celkové škody), bez násobení by vozidla tvořila 0,9 %;
  - `p53` nemá prázdné ani nečíselné hodnoty.
- Nehody s `p14 = 0` a zároveň `Σp53 > 0`: **0**, proto se u žádné nehody `skoda_kc` nenastavuje na NA.
  (Pravidlo: kdyby jich bylo víc než pár, `skoda_kc` = NA a zdokumentovat.)
- Na úrovni nehody: `skoda_mimo_vozidla_kc = skoda_kc − Σ skoda_vozidla_kc` (záporné hodnoty → NA)
  a `skoda_mimo_vozidla` (bool) = `skoda_mimo_vozidla_kc > 0`. Popis: škoda mimo vozidla; obsah `p14`
  nad rámec vozidel číselník neuvádí. Ověřeno: záporný rozdíl nemá žádná nehoda;
  `skoda_mimo_vozidla` = True u 27 696 nehod (32,4 %), 57 822 nehod má rozdíl 0
  (z toho 3 106 s `p14 = 0`).
- Upozornění: u 5 446 nehod je `p14 > 0`, ale `Σp53 = 0`; jejich celá škoda se tak započte jako škoda
  mimo vozidla (`skoda_mimo_vozidla` = True). Význam „mimo vozidla“ zde proto není ověřen
  (číselník nepopisuje, co `p14` obsahuje nad rámec vozidel).
- Složení těchto 5 446 nehod podle druhu nehody `p6` (n = počet nehod, % = podíl ve skupině / u všech
  85 518 nehod, „podíl druhu“ = jaká část všech nehod daného druhu do skupiny patří):

  | `p6` | Druh nehody (číselník) | Skupina n | Skupina % | Všechny n | Všechny % | Podíl druhu |
  |---|---|---|---|---|---|---|
  | 0 | jiný druh nehody | 161 | 3,0 | 2 332 | 2,7 | 6,9 % |
  | 1 | srážka s jedoucím nekolejovým vozidlem | 40 | 0,7 | 25 306 | 29,6 | 0,2 % |
  | 2 | srážka s vozidlem zaparkovaným, odstaveným | 63 | 1,2 | 23 936 | 28,0 | 0,3 % |
  | 3 | srážka s pevnou překážkou | 4 927 | 90,5 | 21 468 | 25,1 | 23,0 % |
  | 4 | srážka s chodcem | 64 | 1,2 | 2 816 | 3,3 | 2,3 % |
  | 5 | srážka s lesní zvěří | 8 | 0,1 | 2 580 | 3,0 | 0,3 % |
  | 6 | srážka s domácím zvířetem | 41 | 0,8 | 366 | 0,4 | 11,2 % |
  | 7 | srážka s vlakem | 5 | 0,1 | 120 | 0,1 | 4,2 % |
  | 8 | srážka s tramvají | 1 | 0,0 | 359 | 0,4 | 0,3 % |
  | 9 | havárie | 136 | 2,5 | 6 235 | 7,3 | 2,2 % |

  Srážky jedoucích vozidel (`p6 = 1`) jsou zastoupeny málo (0,7 % skupiny proti 29,6 % u všech nehod);
  skupinu tvoří z 90,5 % srážky s pevnou překážkou. Skupina má také průměrně méně vozidel na nehodu
  (1,03 oproti 1,67) a málokdy jde o nehodu s následky na životě (`p9 = 1`: 2,3 % proti 25,6 %).
  Zaznamenáno bez dalšího opatření.

### Kódy mimo číselník (hodnoty se ponechají, přidá se popisek)
| Sloupec | Kód v datech | Popisek |
|---|---|---|
| `p27` | 51, 52 (746 řádků) | mimo číselník (51), mimo číselník (52) |
| `p44` | 19 (943 řádků) | mimo číselník (19) |
| `p15` | 0 (115 řádků) | mimo číselník (0) |
| `p52` | 17900 řádků (0: 17900) | mimo číselník (<kód>) |
| `p31` (chodci) | 0 (794 řádků) | mimo číselník (0) |
| `p57` | 2 (1 853 řádků) | viz níže (domněnka) |
- `p44` kód 18 je v číselníku uveden dvakrát; popisek je „jiný druh vozidla / koloběžka“.
- **`p57` kód 2 – domněnka odvozená z dat, ne z číselníku.** Číselník zná kódy 21 („unaven, usnul“)
  a 22 („náhlá fyzická indispozice“), kód 2 neuvádí. V datech se 21 a 22 nevyskytují ani jednou,
  zatímco 2 je u 1 853 vozidel a všechny ostatní kódy z číselníku (0, 1, 3–9) se vyskytují. Proto se
  předpokládá, že 2 je sloučení 21 a 22. Popisek: „unaven, usnul / náhlá fyzická indispozice
  (pravděpodobně sloučené kódy 21/22)“. Potvrzení od PČR chybí.

### Sloupce vyřazené ze zpracování (nejsou v číselníku, nelze je interpretovat)
`nehody`: `p38`; `vozidla`: `p48b`, `p55b`, `p56`; `gps`: `h`, `i`, `j`, `k`.

### Kraj (`p4a`) – domněnka, číselník krajů PČR chybí
- Číselník u `p4` říká „podle číselníku krajů“, ale kódy v XLSX uvedeny nejsou. Oficiální číselník
  jsem nenašel: stránka statistik 2025 (`Data za rok 2025`, `Položky formuláře`, měsíční PDF), archiv PČR,
  stránka Statistiky dopravních nehod (kraje jen jménem „VÚSC – <kraj>“, bez kódů), Dopravní nehody v mapě
  a web CDV `nehody.cdv.cz` (kraje filtruje jménem) kódy nezveřejňují; katalog otevřených dat PČR
  (`policie.gov.cz/opendata/catalogue`) vrací 404.
- Autor potvrdil kódy **01 = Středočeský, 04 = Ústecký, 07 = Moravskoslezský, 15 = Zlínský**.
  Ostatní kódy jsou přiřazeny podle mediánu polohy nehod (krok 05) a jsou to **domněnka odvozená z dat**:

  | `p4a` | Nehod | Medián lat, lon | Kraj | Zdroj přiřazení |
  |---|---|---|---|---|
  | 00 | 11 014 | 50,08, 14,44 | Hl. m. Praha | z polohy |
  | 01 | 13 857 | 50,05, 14,64 | Středočeský | potvrdil autor |
  | 02 | 4 778 | 49,06, 14,47 | Jihočeský | z polohy |
  | 03 | 4 791 | 49,73, 13,36 | Plzeňský | z polohy |
  | 04 | 8 559 | 50,59, 13,86 | Ústecký | potvrdil autor |
  | 05 | 4 422 | 50,35, 15,85 | Královéhradecký | z polohy |
  | 06 | 5 567 | 49,17, 16,62 | Jihomoravský | z polohy |
  | 07 | 9 199 | 49,81, 18,26 | Moravskoslezský | potvrdil autor |
  | 14 | 5 524 | 49,59, 17,23 | Olomoucký | z polohy |
  | 15 | 3 461 | 49,22, 17,66 | Zlínský | potvrdil autor |
  | 16 | 3 607 | 49,41, 15,64 | Vysočina | z polohy |
  | 17 | 3 734 | 49,97, 15,97 | Pardubický | z polohy |
  | 18 | 4 636 | 50,74, 15,06 | Liberecký | z polohy |
  | 19 | 2 365 | 50,19, 12,72 | Karlovarský | z polohy |

  (Počty a mediány jsou jen pro nehody s `gps_ok = True`; 4 nehody s nulovými souřadnicemi, všechny s kódem 07, v nich nejsou, celkem má kód 07 9 203 nehod.)
- Ověření polygony okresů RÚIAN (krok 08): u každého kódu `p4a` leží 99,4 až 100 % nehod v odpovídajícím kraji
  (nejnižší `06` Jihomoravský 99,4 %, `00` Praha 99,96 %, `01` Středočeský 99,91 %; ostatní ≥ 99,94 %). Přiřazení
  názvů krajů ke kódům tedy platí; oficiální číselník PČR pořád chybí. Oficiální počty nehod podle krajů 2025 (PČR) se
  shodují s počty podle `p4a` ve všech 14 krajích (viz sekce Okres a obyvatelé okresu). Rozpory: 55 nehod (0,06 %) má jiný kraj
  podle `p4a` a podle polygonu.
- Sloupec `kraj` (kód v `kraj_kod`, původně `p4a`) obsahuje název kraje; popis sloupce v metadatech parquetu tuto domněnku uvádí.
- Ověření rozpětí (nehody s `gps_ok = True`, vzdálenost bodu od mediánu polohy jeho kódu `p4a`):
  - 37 z 85 514 nehod (0,04 %) leží dál než 100 km od mediánu svého kódu, 27 dál než 150 km;
    ostatních 99,96 % je blíž. Mediány vzdálenosti jsou 5 až 37 km, 95. percentil 12 až 69 km.
  - 31 z 37 vzdálených bodů má `p4a = 06` (Jihomoravský); u 30 z nich je `p4b = 01` a `p4c = 12`
    (tuto kombinaci má celkem 181 nehod). Leží 101 až 276 km od mediánu kódu 06, rozptýleně
    (lat 49,05–50,8), a `p1` se u nich vždy začíná jiným kódem než 06 (00: 15×, 07: 5×, 04: 4×,
    02: 3×, 01: 3×, 18: 1×). Může jít o chybu v `p4a` nebo v souřadnicích, nebo o útvar, který
    eviduje nehody mimo svůj kraj; příčinu jsem neověřoval.
  - Zbylých 6 vzdálených bodů je roztroušeno (kódy 00, 01, 04, 16), vždy maximálně 340 km.
  - `p1[:2]` se liší od `p4a` u 483 nehod (0,56 %); nejčastěji `p1` 01 → `p4a` 04 (103), 00 → 01 (83)
    a 07 → 14 (75). U těchto nehod leží bod blíž ke středu kraje podle `p4a` v 280 případech a blíž
    ke středu kraje podle `p1` ve 203 případech (středy z nehod, kde se oba kódy shodují), `p4a` tedy
    není jednoznačně horší. Vysvětlení (např. nehoda registrovaná útvarem sousedního kraje) je jen
    domněnka.
  - Závěr: `p4a` lze použít jako kraj nehody; chybné hodnoty se týkají nanejvýš desítek až stovek
    záznamů (0,04 % výrazně, 0,56 % mírně nesouladné s `p1`). Žádný záznam se kvůli tomu neupravuje.

### Souřadnice (krok 05, `src/05_coordinates.py`)
- Sloupce `d`, `e` jsou S-JTSK v metrech v konvenci EPSG:5514 (záporné hodnoty). Podle rozsahů je
  **`e` osa východ (x)** (−899 708 až −433 562) a **`d` osa sever (y)** (−1 219 919 až −938 021). Číselník
  je označuje opačně (`d` = „X“, `e` = „Y“), nejspíš katastrální pojmenování S-JTSK.
- Ověření pořadí: při (východ = `e`, sever = `d`) leží v obdélníku ČR 85 514 z 85 514 bodů, při opačném
  pořadí 0 (`pyproj` očekává pro EPSG:5514 pořadí východ, sever).
- Převod do WGS84 (`lat`, `lon`). `gps_ok = False` u 4 nehod s nulovými souřadnicemi (`d = e = 0`);
  řádky se nezahazují, `lat` a `lon` jsou u nich NA. Mimo hrubý obdélník ČR (lat 48,5–51,1; lon 12,0–18,9)
  nebyl žádný bod; přesná hranice ČR se nepoužívá (nemáme polygon).
- Výstup: `data/interim/pcr_nehody_geo.parquet` (nehody + `sjtsk_vychod_m`, `sjtsk_sever_m`, `lat`, `lon`, `gps_ok`).
- Kontrola: skript vypsal 5 náhodných nehod (seed 42) k ověření v mapě. Autor následně potvrdil názvy krajů
  ke kódům 01, 04, 07 a 15 (viz sekce o kraji), které s polohami bodů souhlasí.






### Okres a obyvatelé okresu (krok 08, `src/08_join_territory.py`)
- **Vrstva okresů** (RÚIAN, ČÚZK, `OKRESY_P.shp`, EPSG:5514; kopie vrstvy z velkého archivu je v `data/raw/geo/okresy/` a je v gitu): 77 polygonů, Praha je jeden okres. Sloupce: `KOD`
  (kód okresu v RÚIAN, 4 číslice, Praha 9999), `NAZEV`, `LAU1_KOD` (kód LAU 1 „CZ0xxx“, Praha CZ0100), `VUSC_KOD`
  (kód kraje RÚIAN), `NUTS3_KOD`. Jako `okres_kod` se používá **`LAU1_KOD`**, protože stejný kód používá ČSÚ.
  Názvy okresů jsou ze zdroje (Praha = „území Hlavního města Prahy“); název kraje je z ČSÚ podle `NUTS3_KOD` okresu (14 krajů; vrstva `VUSC_P` z velkého archivu RÚIAN se nepoužívá).
- **Prostorové přiřazení** (`sjoin`, `within`, EPSG:5514): všech 85 514 nehod s `gps_ok` leží uvnitř některého okresu
  (`polygon`), žádná nehoda nepotřebovala přiřazení k nejbližšímu okresu do 500 m (`polygon_nejblizsi`: 0).
  4 nehody s nulovými souřadnicemi dostaly okres z tabulky PČR (`tabulka_pcr`).
- **Dvojice (`kraj_kod`, `okres_kod`) z PČR** odpovídají okresům: 80 dvojic, z toho 73 s podílem nejčastějšího okresu
  z polygonu ≥ 95 %. Tabulka je v `data/interim/map_okres_pcr.csv`. Dvojice pod 95 %:

  | `kraj_kod` | `okres_kod` | Nehod | Nejčastější okres z polygonu | Podíl | Druhý okres | Podíl |
  |---|---|---|---|---|---|---|
  | 03 | 11 | 986 | Plzeň-sever | 51,6 % | Plzeň-jih | 48,3 % |
  | 01 | 14 | 1 478 | Praha-východ | 66,0 % | Praha-západ | 33,7 % |
  | 01 | 04 | 1 011 | Kolín | 89,0 % | Praha-východ | 10,0 % |
  | 06 | 01 | 469 | Blansko | 90,4 % | Praha | 3,2 % |
  | 18 | 11 | 604 | Semily | 90,6 % | Jablonec nad Nisou | 5,1 % |
  | 03 | 01 | 596 | Domažlice | 93,6 % | Plzeň-jih | 5,7 % |
  | 18 | 01 | 1 222 | Česká Lípa | 94,9 % | Liberec | 5,1 % |

  **Vysvětlení (domněnka):** kód okresu PČR (`p4b`) pravděpodobně neodpovídá správnímu okresu, ale policejnímu územnímu odboru, který může pokrývat více okresů (např. 03/11 = Plzeň-sever 52 % + Plzeň-jih 48 %, 01/14 = Praha-východ 66 % + Praha-západ 34 %). Proto se okres nehody určuje podle polygonu a `p4b` se k přiřazení nepoužívá (jen u 4 nehod bez GPS, kde mají dvojice podíl 100 %).

  Dvojice 06/01 obsahuje skupinu odlehlých bodů z kroku o `p4a` (patří k nim nehody po celé ČR). Čtyři nehody bez GPS
  mají všechny dvojici s podílem 100 %, takže přiřazení podle tabulky je u nich jednoznačné.
- **Obyvatelé okresů** (ČSÚ, k 1. 1. 2025): soubor `1300722501.xlsx` má víceřádkovou hlavičku (řádky 0–5, data od řádku
  s kódem `CZ0`, sloupec 0 = kód území, 1 = název, 2 = počet obyvatel celkem). Okresy mají kód `CZ0` + 3 znaky (76 řádků).
  ČSÚ nemá Prahu jako okres `CZ0100`, ale jen jako kraj `CZ010` – to je jediný převod kódů (ostatních 76 okresů má kód
  shodný s `LAU1_KOD`). Výsledek 77/77 shod; Σ obyvatel 77 okresů = 10 909 500 = řádek „Česko“.
  Křížová kontrola se součtem obcí v `1300722503.xlsx` (6 258 obcí, tam má Praha kód `CZ0100`): 77/77 okresů se shoduje.
- **Kraj z polygonu vs PČR:** počty nehod podle kraje se liší nejvýš o 34 (Jihomoravský kraj: PČR 5 567, polygon 5 533;
  Praha 11 014 vs 11 029; Středočeský 13 857 vs 13 850); 55 nehod (0,06 %) má jiný kraj. Výsledná tabulka
  `nehody_uzemi.parquet` používá kraj z polygonu okresu.
- **Oficiální počty nehod podle krajů 2025** (PČR, informace o nehodovosti, prosinec 2025; hodnoty dodal autor) se **shodují
  s počty podle kódu `p4a` ve všech 14 krajích** (Σ 85 518). Přiřazení názvů krajů ke kódům `p4a` je tím potvrzeno
  i nezávisle na poloze. Polygon se od oficiálních počtů liší nejvýš o 34 nehod (hranice krajů vs územní příslušnost útvaru):

  | Kraj | Oficiálně (PČR) | Podle `p4a` | Podle polygonu | Rozdíl polygon − oficiálně |
  |---|---|---|---|---|
  | Hlavní město Praha | 11 014 | 11 014 | 11 029 | +15 |
  | Středočeský kraj | 13 857 | 13 857 | 13 850 | −7 |
  | Jihočeský kraj | 4 778 | 4 778 | 4 784 | +6 |
  | Plzeňský kraj | 4 791 | 4 791 | 4 792 | +1 |
  | Karlovarský kraj | 2 365 | 2 365 | 2 367 | +2 |
  | Ústecký kraj | 8 559 | 8 559 | 8 561 | +2 |
  | Liberecký kraj | 4 636 | 4 636 | 4 638 | +2 |
  | Královéhradecký kraj | 4 422 | 4 422 | 4 425 | +3 |
  | Pardubický kraj | 3 734 | 3 734 | 3 734 | 0 |
  | Kraj Vysočina | 3 607 | 3 607 | 3 608 | +1 |
  | Jihomoravský kraj | 5 567 | 5 567 | 5 533 | −34 |
  | Olomoucký kraj | 5 524 | 5 524 | 5 526 | +2 |
  | Zlínský kraj | 3 461 | 3 461 | 3 462 | +1 |
  | Moravskoslezský kraj | 9 203 | 9 203 | 9 209 | +6 |

## Rozhodnutí – časování počasí ČHMÚ

Dokumentace ČHMÚ neuvádí, ke kterému dni patří hodnota denního prvku; časy v `DT` se liší (SRA, SCE 06:00 UTC; TMA, TMI 20:00 UTC; T, Fmax 00:00 UTC). Proto bylo časování ověřeno empiricky skriptem `src/07_test_weather_timing.py`:

- Každé nehodě s `gps_ok` je přiřazena nejbližší stanice daného prvku do 30 km (vzdálenost v EPSG:5514). Použita je hodnota stanice s datem D-1, D a D+1 (D = datum nehody; 'D+1' = řádek `chmi_daily` s datem D+1).
- Měří se, jak dobře varianta odliší nehody s hlášeným počasím (skupina 1) od nehod bez něj (skupina 2): podíl nehod s ukazatelem v obou skupinách, AUC (0,5 = žádný rozdíl, 1 = dokonalé rozlišení) a bodově-biseriální korelace *r*.
- Všechny tři varianty se porovnávají na stejném souboru nehod (hodnota existuje ve všech třech). Nejlepší varianta má nejvyšší AUC; při rozdílu prvních dvou pod 0,005 je výsledek nejednoznačný.

### SRA × déšť

Ukazatel: SRA > 1 mm. Skupiny: p18 = 3, 4 (déšť) vs p18 = 1 (neztížené). Nehod ve skupinách: 6034 + 74922 (z 81614 nehod ve skupinách má 80956 stanici do 30 km a hodnotu ve všech třech variantách; medián vzdálenosti 3,1 km).

| Den hodnoty | Podíl s ukazatelem – skupina 1 | Podíl s ukazatelem – skupina 2 | AUC | r |
|---|---|---|---|---|
| D-1 | 52,9 % | 22,5 % | 0,704 | 0,132 |
| D+0 | 73,4 % | 20,5 % | 0,830 | 0,271 |
| D+1 | 32,5 % | 23,6 % | 0,575 | 0,027 |

Nejlepší varianta: **D+0** (AUC 0,830, druhá 0,704) – jednoznačné.

Podle hodiny nehody (lokální čas; 68036 nehod se známým časem; AUC jednotlivých variant):

| Hodiny | Nehod | z toho skupina 1 | AUC D-1 | AUC D | AUC D+1 |
|---|---|---|---|---|---|
| 0–5 | 4828 | 512 | 0,836 | 0,664 | 0,532 |
| 6–11 | 22238 | 1684 | 0,785 | 0,815 | 0,535 |
| 12–17 | 28063 | 2051 | 0,688 | 0,873 | 0,582 |
| 18–23 | 12907 | 1362 | 0,606 | 0,872 | 0,604 |

Pravidlo „před hranicí o den dřívější hodnota“ (AUC celkem):

| Pravidlo | AUC |
|---|---|
| bez hranice (vždy D+0) | 0,837 |
| před 6:00 D-1, jinak D+0 | 0,852 |
| před 7:00 D-1, jinak D+0 | 0,855 |
| před 8:00 D-1, jinak D+0 | 0,857 |
| před 9:00 D-1, jinak D+0 | 0,857 |

### SCE × sněžení

Ukazatel: SCE > 0 cm. Skupiny: p18 = 5 (sněžení) vs p18 = 1 (neztížené). Nehod ve skupinách: 1098 + 74571 (z 76803 nehod ve skupinách má 75669 stanici do 30 km a hodnotu ve všech třech variantách; medián vzdálenosti 3,6 km).

| Den hodnoty | Podíl s ukazatelem – skupina 1 | Podíl s ukazatelem – skupina 2 | AUC | r |
|---|---|---|---|---|
| D-1 | 32,9 % | 4,9 % | 0,639 | 0,079 |
| D+0 | 68,4 % | 5,1 % | 0,816 | 0,169 |
| D+1 | 85,2 % | 4,9 % | 0,905 | 0,278 |

Nejlepší varianta: **D+1** (AUC 0,905, druhá 0,816) – jednoznačné.

Podle hodiny nehody (lokální čas; 63155 nehod se známým časem; AUC jednotlivých variant):

| Hodiny | Nehod | z toho skupina 1 | AUC D-1 | AUC D | AUC D+1 |
|---|---|---|---|---|---|
| 0–5 | 4420 | 123 | 0,623 | 0,943 | 0,908 |
| 6–11 | 20761 | 304 | 0,609 | 0,836 | 0,869 |
| 12–17 | 26251 | 353 | 0,676 | 0,825 | 0,924 |
| 18–23 | 11723 | 242 | 0,638 | 0,723 | 0,926 |

Pravidlo „před hranicí o den dřívější hodnota“ (AUC celkem):

| Pravidlo | AUC |
|---|---|
| bez hranice (vždy D+1) | 0,907 |
| před 6:00 D+0, jinak D+1 | 0,911 |
| před 7:00 D+0, jinak D+1 | 0,913 |
| před 8:00 D+0, jinak D+1 | 0,912 |
| před 9:00 D+0, jinak D+1 | 0,914 |

### SCE × sníh na vozovce

Ukazatel: SCE > 0 cm. Skupiny: p16 = 5, 6, 8 (náledí/ujetý sníh, sněhová vrstva) vs p16 = 1, 2, 3 (suchý, mokrý). Nehod ve skupinách: 3045 + 79923 (z 84223 nehod ve skupinách má 82968 stanici do 30 km a hodnotu ve všech třech variantách; medián vzdálenosti 3,7 km).

| Den hodnoty | Podíl s ukazatelem – skupina 1 | Podíl s ukazatelem – skupina 2 | AUC | r |
|---|---|---|---|---|
| D-1 | 38,1 % | 4,2 % | 0,670 | 0,217 |
| D+0 | 63,9 % | 4,1 % | 0,800 | 0,313 |
| D+1 | 69,4 % | 4,0 % | 0,830 | 0,378 |

Nejlepší varianta: **D+1** (AUC 0,830, druhá 0,800) – jednoznačné.

### TMI × náledí/námraza

Ukazatel: TMI < 0 °C. Skupiny: p16 = 5, 6, 9 (náledí, ujetý sníh, námraza) vs p16 = 1, 2, 3 (suchý, mokrý). Nehod ve skupinách: 2776 + 80650 (z 83881 nehod ve skupinách má 83426 stanici do 30 km a hodnotu ve všech třech variantách; medián vzdálenosti 5,0 km).

| Den hodnoty | Podíl s ukazatelem – skupina 1 | Podíl s ukazatelem – skupina 2 | AUC | r |
|---|---|---|---|---|
| D-1 | 89,3 % | 22,1 % | 0,896 | 0,260 |
| D+0 | 94,7 % | 22,3 % | 0,905 | 0,260 |
| D+1 | 88,3 % | 22,3 % | 0,890 | 0,250 |

Nejlepší varianta: **D+0** (AUC 0,905, druhá 0,896) – jednoznačné.

### T × náledí/námraza (doplňující test)

Ukazatel: T < 0 °C. Skupiny: p16 = 5, 6, 9 vs p16 = 1, 2, 3. Nehod ve skupinách: 2776 + 80650 (z 83881 nehod ve skupinách má 83426 stanici do 30 km a hodnotu ve všech třech variantách; medián vzdálenosti 5,0 km).

| Den hodnoty | Podíl s ukazatelem – skupina 1 | Podíl s ukazatelem – skupina 2 | AUC | r |
|---|---|---|---|---|
| D-1 | 66,1 % | 8,6 % | 0,922 | 0,272 |
| D+0 | 71,6 % | 8,5 % | 0,929 | 0,273 |
| D+1 | 60,8 % | 8,9 % | 0,914 | 0,264 |

Nejlepší varianta: **D+0** (AUC 0,929, druhá 0,922) – jednoznačné.

### TMA × náledí/námraza (doplňující test)

Ukazatel: TMA < 0 °C. Skupiny: p16 = 5, 6, 9 vs p16 = 1, 2, 3. Nehod ve skupinách: 2776 + 80650 (z 83881 nehod ve skupinách má 83426 stanici do 30 km a hodnotu ve všech třech variantách; medián vzdálenosti 5,0 km).

| Den hodnoty | Podíl s ukazatelem – skupina 1 | Podíl s ukazatelem – skupina 2 | AUC | r |
|---|---|---|---|---|
| D-1 | 26,0 % | 2,6 % | 0,914 | 0,266 |
| D+0 | 28,6 % | 2,4 % | 0,933 | 0,279 |
| D+1 | 26,7 % | 2,6 % | 0,922 | 0,272 |

Nejlepší varianta: **D+0** (AUC 0,933, druhá 0,922) – jednoznačné.

### Fmax × nárazový vítr (doplňující test)

Ukazatel: (jen AUC). Skupiny: p18 = 7 (nárazový vítr) vs p18 = 1 (neztížené). Nehod ve skupinách: 70 + 75162 (z 75611 nehod ve skupinách má 75232 stanici do 30 km a hodnotu ve všech třech variantách; medián vzdálenosti 5,7 km).

| Den hodnoty | Podíl s ukazatelem – skupina 1 | Podíl s ukazatelem – skupina 2 | AUC | r |
|---|---|---|---|---|
| D-1 | – | – | 0,656 | 0,019 |
| D+0 | – | – | 0,929 | 0,064 |
| D+1 | – | – | 0,741 | 0,028 |

Nejlepší varianta: **D+0** (AUC 0,929, druhá 0,741) – jednoznačné.

### Rozhodnutí o posunu dne

Parametry (`PROMENNE` v `src/weather_params.py`): k nehodě ze dne D se přiřadí hodnota ČHMÚ s datem D + posun; u proměnné s ranní hranicí a nehody s hodinou (lokální čas) menší než hranice se posun sníží o 1. Nehody s neznámým časem (`hodina` = NA, 13 433) hranici nedostanou (platí základní posun).

| Sloupec | Prvek | Posun | Ranní hranice | Podklad testu |
|---|---|---|---|---|
| `teplota_prum` | T | D+0 | – | T × náledí/námraza: nejlepší D+0 (doplňující test) |
| `teplota_min` | TMI | D+0 | – | TMI × náledí/námraza: nejlepší D+0 |
| `teplota_max` | TMA | D+0 | – | TMA × náledí/námraza: nejlepší D+0 (doplňující test) |
| `srazky_mm` | SRA | D+0 | před 8:00 posun −1 | SRA × déšť: nejlepší D+0 |
| `snih_cm` | SCE | D+1 | – | SCE × sněžení: nejlepší D+1; SCE × sníh na vozovce: nejlepší D+1 |
| `snih_rano_cm` | SCE | D+0 | před 8:00 posun −1 | SCE × sněžení: nejlepší D+1; SCE × sníh na vozovce: nejlepší D+1 |
| `vitr_max` | Fmax | D+0 | – | Fmax × nárazový vítr: nejlepší D+0 (doplňující test) |

Závěry z testu:

- **SRA:** očekávání, že nejlépe odliší varianta D+1, se nepotvrdilo. Nejlepší je D (AUC 0,830), D+1 je téměř bez účinku (0,575). Rozdělení podle hodiny ukazuje, že hodnota s datem D platí pro období od rána dne D do rána dne D+1: u nehod po 8. hodině vychází nejlépe D, u nehod v noci a brzy ráno D-1. To odpovídá měření v 06:00 UTC (7:00 v zimě, 8:00 v létě). Hodnota je tedy úhrn za den D, ale nese datum začátku intervalu, ne jeho konce (to je výklad z dat, dokumentace ČHMÚ to neuvádí).
- **SCE:** stav sněhové pokrývky při ranním měření. Nejlépe odliší D+1 (ranní měření po nehodě; AUC 0,905 u sněžení, 0,830 u sněhu na vozovce), D je horší (0,816, 0,800). U nehod 0–5 hodin je naopak lepší D (měření ráno téhož dne je už po nehodě). Pro sníh se ukládají dvě proměnné: `snih_cm` (D+1, pro popisnou analýzu) a `snih_rano_cm` (D, před 8:00 D-1; poslední ranní měření před nehodou, bez informace z budoucnosti, pro predikci). Hranice podle hodiny u D+1 by zlepšila AUC jen o 0,005, proto se u `snih_cm` nezavádí.
- **TMI, TMA, T:** nejlepší je D, ale rozdíly mezi variantami jsou malé (AUC 0,89–0,93), protože teplota v sousedních dnech silně koreluje; test tedy potvrzuje D, nerozlišuje ho ostře od D-1 a D+1.
- **Fmax (slabě ověřený):** nejlepší je D (AUC 0,929), ale skupina nárazového větru má jen 70 nehod, závěr je jen orientační.
- Hodnoty D+1 u SCE a D-1 u nočních SRA používají měření po nehodě, resp. z období před ní; při využití pro predikci (ne pro popis) je nutné s tím počítat.
- Nic se zatím nespojuje: výsledek je jen doporučení pro krok spojení nehod s počasím.

## Mapování názvů sloupců

Vygenerováno skripty `src/04_clean_pcr.py` a `src/05_coordinates.py` ze souboru `data/interim/column_map.csv`. Názvy sloupců ve výstupech jsou čitelné (snake_case); kód PČR zůstává jen v sloupcích `<název>_kod` a v metadatech parquetu (`pcr_column`, `description`). Typy sloupců se zatím nemění (z PČR je všechno text).

### Tabulka `nehody`

| Nový název | Kód PČR | Role | Popis |
|---|---|---|---|
| `id_nehody` | `p1` | klíč | IDENTIFIKAČNÍ ČÍSLO |
| `datum` | `p2a` | hodnota | den, měsíc, rok |
| `kraj_kod` | `p4a` | kód | kraj |
| `kraj` | `p4a` | popisek | popisek kódu p4a z číselníku (kraj); neznámý kód = 'mimo číselník (kód)'; přiřazení kódů ke krajům NENÍ v číselníku PČR (kódy 01, 04, 07, 15 potvrdil autor, ostatní odvozeny z polohy nehod; ověřeno polygony okresů RÚIAN v kroku 08: 99,4-100 % nehod každého kódu leží v daném kraji) |
| `okres_kod` | `p4b` | kód | okres |
| `utvar_kod` | `p4c` | kód | útvar |
| `lokalita_kod` | `p5a` | kód | LOKALITA NEHODY |
| `lokalita` | `p5a` | popisek | popisek kódu p5a z číselníku (LOKALITA NEHODY); neznámý kód = 'mimo číselník (kód)' |
| `druh_nehody_kod` | `p6` | kód | DRUH NEHODY |
| `druh_nehody` | `p6` | popisek | popisek kódu p6 z číselníku (DRUH NEHODY); neznámý kód = 'mimo číselník (kód)' |
| `druh_srazky_kod` | `p7` | kód | DRUH SRÁŽKY JEDOUCÍCH VOZIDEL |
| `druh_srazky` | `p7` | popisek | popisek kódu p7 z číselníku (DRUH SRÁŽKY JEDOUCÍCH VOZIDEL); neznámý kód = 'mimo číselník (kód)' |
| `druh_prekazky_kod` | `p8` | kód | DRUH PEVNÉ PŘEKÁŽKY |
| `druh_prekazky` | `p8` | popisek | popisek kódu p8 z číselníku (DRUH PEVNÉ PŘEKÁŽKY); neznámý kód = 'mimo číselník (kód)' |
| `druh_zvere_kod` | `p8a` | kód | DRUH ZVĚŘE / ZVÍŘETE |
| `druh_zvere` | `p8a` | popisek | popisek kódu p8a z číselníku (DRUH ZVĚŘE / ZVÍŘETE); neznámý kód = 'mimo číselník (kód)' |
| `charakter_nehody_kod` | `p9` | kód | CHARAKTER NEHODY |
| `charakter_nehody` | `p9` | popisek | popisek kódu p9 z číselníku (CHARAKTER NEHODY); neznámý kód = 'mimo číselník (kód)' |
| `zavineni_kod` | `p10` | kód | ZAVINĚNÍ NEHODY |
| `zavineni` | `p10` | popisek | popisek kódu p10 z číselníku (ZAVINĚNÍ NEHODY); neznámý kód = 'mimo číselník (kód)' |
| `alkohol_vinik_kod` | `p11` | kód | ALKOHOL U VINÍKA NEHODY PŘÍTOMEN |
| `alkohol_vinik` | `p11` | popisek | popisek kódu p11 z číselníku (ALKOHOL U VINÍKA NEHODY PŘÍTOMEN); neznámý kód = 'mimo číselník (kód)' |
| `drogy_vinik_kod` | `p11a` | kód | DROGY U VINÍKA NEHODY |
| `drogy_vinik` | `p11a` | popisek | popisek kódu p11a z číselníku (DROGY U VINÍKA NEHODY); neznámý kód = 'mimo číselník (kód)' |
| `hlavni_pricina_kod` | `p12` | kód | HLAVNÍ PŘÍČINY NEHODY |
| `hlavni_pricina` | `p12` | popisek | popisek kódu p12 z číselníku (HLAVNÍ PŘÍČINY NEHODY); neznámý kód = 'mimo číselník (kód)' |
| `usmrceno` | `p13a` | hodnota | usmrceno osob |
| `tezce_zraneno` | `p13b` | hodnota | těžce zraněno osob |
| `lehce_zraneno` | `p13c` | hodnota | lehce zraněno osob |
| `povrch_vozovky_kod` | `p15` | kód | DRUH POVRCHU VOZOVKY |
| `povrch_vozovky` | `p15` | popisek | popisek kódu p15 z číselníku (DRUH POVRCHU VOZOVKY); neznámý kód = 'mimo číselník (kód)' |
| `stav_povrchu_kod` | `p16` | kód | STAV POVRCHU VOZOVKY V DOBĚ NEHODY |
| `stav_povrchu` | `p16` | popisek | popisek kódu p16 z číselníku (STAV POVRCHU VOZOVKY V DOBĚ NEHODY); neznámý kód = 'mimo číselník (kód)' |
| `stav_komunikace_kod` | `p17` | kód | STAV KOMUNIKACE |
| `stav_komunikace` | `p17` | popisek | popisek kódu p17 z číselníku (STAV KOMUNIKACE); neznámý kód = 'mimo číselník (kód)' |
| `povetrnostni_podminky_kod` | `p18` | kód | POVĚTRNOSTNÍ PODMÍNKY V DOBĚ NEHODY |
| `povetrnostni_podminky` | `p18` | popisek | popisek kódu p18 z číselníku (POVĚTRNOSTNÍ PODMÍNKY V DOBĚ NEHODY); neznámý kód = 'mimo číselník (kód)' |
| `viditelnost_kod` | `p19` | kód | VIDITELNOST |
| `viditelnost` | `p19` | popisek | popisek kódu p19 z číselníku (VIDITELNOST); neznámý kód = 'mimo číselník (kód)' |
| `rozhledove_pomery_kod` | `p20` | kód | ROZHLEDOVÉ POMĚRY |
| `rozhledove_pomery` | `p20` | popisek | popisek kódu p20 z číselníku (ROZHLEDOVÉ POMĚRY); neznámý kód = 'mimo číselník (kód)' |
| `deleni_komunikace_kod` | `p21` | kód | DĚLENÍ KOMUNIKACE |
| `deleni_komunikace` | `p21` | popisek | popisek kódu p21 z číselníku (DĚLENÍ KOMUNIKACE); neznámý kód = 'mimo číselník (kód)' |
| `situovani_nehody_kod` | `p22` | kód | SITUOVÁNÍ NEHODY NA KOMUNIKACI |
| `situovani_nehody` | `p22` | popisek | popisek kódu p22 z číselníku (SITUOVÁNÍ NEHODY NA KOMUNIKACI); neznámý kód = 'mimo číselník (kód)' |
| `rizeni_provozu_kod` | `p23` | kód | ŘÍZENÍ PROVOZU V DOBĚ NEHODY |
| `rizeni_provozu` | `p23` | popisek | popisek kódu p23 z číselníku (ŘÍZENÍ PROVOZU V DOBĚ NEHODY); neznámý kód = 'mimo číselník (kód)' |
| `mistni_uprava_prednosti_kod` | `p24` | kód | MÍSTNÍ ÚPRAVA PŘEDNOSTI V JÍZDĚ |
| `mistni_uprava_prednosti` | `p24` | popisek | popisek kódu p24 z číselníku (MÍSTNÍ ÚPRAVA PŘEDNOSTI V JÍZDĚ); neznámý kód = 'mimo číselník (kód)' |
| `specificke_misto_kod` | `p27` | kód | SPECIFICKÁ MÍSTA A OBJEKTY V MÍSTĚ NEHODY |
| `specificke_misto` | `p27` | popisek | popisek kódu p27 z číselníku (SPECIFICKÁ MÍSTA A OBJEKTY V MÍSTĚ NEHODY); neznámý kód = 'mimo číselník (kód)' |
| `smerove_pomery_kod` | `p28` | kód | SMĚROVÉ POMĚRY |
| `smerove_pomery` | `p28` | popisek | popisek kódu p28 z číselníku (SMĚROVÉ POMĚRY); neznámý kód = 'mimo číselník (kód)' |
| `pocet_vozidel` | `p34` | hodnota | POČET ZÚČASTNĚNÝCH VOZIDEL |
| `misto_nehody_kod` | `p35` | kód | MÍSTO DOPRAVNÍ NEHODY |
| `misto_nehody` | `p35` | popisek | popisek kódu p35 z číselníku (MÍSTO DOPRAVNÍ NEHODY); neznámý kód = 'mimo číselník (kód)' |
| `druh_komunikace_kod` | `p36` | kód | DRUH POZEMNÍ KOMUNIKACE |
| `druh_komunikace` | `p36` | popisek | popisek kódu p36 z číselníku (DRUH POZEMNÍ KOMUNIKACE); neznámý kód = 'mimo číselník (kód)' |
| `cislo_komunikace` | `p37` | hodnota | ČÍSLO POZEMNÍ KOMUNIKACE |
| `druh_krizici_komunikace_kod` | `p39` | kód | DRUH KŘIŽUJÍCÍ KOMUNIKACE |
| `druh_krizici_komunikace` | `p39` | popisek | popisek kódu p39 z číselníku (DRUH KŘIŽUJÍCÍ KOMUNIKACE); neznámý kód = 'mimo číselník (kód)' |
| `hodina` | `p2b` | odvozeno | hodina nehody 0-23 z p2b; NA = čas neznámý (p2b = 2560) |
| `cas_kvalita` | `p2b` | odvozeno | kvalita času z p2b: přesný / jen hodina (minuta 60 = neznámá) / neznámý (hodina 25) |
| `skoda_kc` | `p14*100` | odvozeno | celková hmotná škoda v Kč (z p14*100, hodnota už je v Kč, součet = 8 346,9 mil. Kč) |
| `skoda_vozidla_kc` | `p53` | odvozeno | součet škod na vozidlech nehody v Kč (součet p53 × 100; p53 je ve stokorunách) |
| `skoda_mimo_vozidla_kc` | `p14*100, p53` | odvozeno | skoda_kc minus skoda_vozidla_kc v Kč; škoda mimo vozidla, obsah p14 nad rámec vozidel číselník neuvádí |
| `skoda_mimo_vozidla` | `p14*100, p53` | odvozeno | škoda mimo vozidla; True = skoda_mimo_vozidla_kc > 0 |

### Tabulka `vozidla`

| Nový název | Kód PČR | Role | Popis |
|---|---|---|---|
| `id_nehody` | `p1` | klíč | IDENTIFIKAČNÍ ČÍSLO |
| `id_vozidla` | `id_vozidla` | klíč | pořadové číslo vozidla v rámci nehody (v číselníku není, spolu s id_nehody tvoří klíč) |
| `druh_vozidla_kod` | `p44` | kód | DRUH VOZIDLA |
| `druh_vozidla` | `p44` | popisek | popisek kódu p44 z číselníku (DRUH VOZIDLA); neznámý kód = 'mimo číselník (kód)' |
| `znacka_kod` | `p45a` | kód | VÝROBNÍ ZNAČKA MOTOROVÉHO VOZIDLA |
| `znacka` | `p45a` | popisek | popisek kódu p45a z číselníku (VÝROBNÍ ZNAČKA MOTOROVÉHO VOZIDLA); neznámý kód = 'mimo číselník (kód)' |
| `udaj_o_vozidle` | `p45b` | hodnota | ÚDAJE O VOZIDLE |
| `pohon_kod` | `p45d` | kód | DRUH POHONU / PALIVA |
| `pohon` | `p45d` | popisek | popisek kódu p45d z číselníku (DRUH POHONU / PALIVA); neznámý kód = 'mimo číselník (kód)' |
| `pneumatiky_kod` | `p45f` | kód | DRUH PNEUMATIK NA VOZIDLE |
| `pneumatiky` | `p45f` | popisek | popisek kódu p45f z číselníku (DRUH PNEUMATIK NA VOZIDLE); neznámý kód = 'mimo číselník (kód)' |
| `rok_vyroby_dvojcisli` | `p47` | hodnota | ROK VÝROBY VOZIDLA |
| `charakteristika_vozidla_kod` | `p48a` | kód | CHARAKTERISTIKA VOZIDLA |
| `charakteristika_vozidla` | `p48a` | popisek | popisek kódu p48a z číselníku (CHARAKTERISTIKA VOZIDLA); neznámý kód = 'mimo číselník (kód)' |
| `smyk_kod` | `p49` | kód | SMYK |
| `smyk` | `p49` | popisek | popisek kódu p49 z číselníku (SMYK); neznámý kód = 'mimo číselník (kód)' |
| `stav_po_nehode_kod` | `p50a` | kód | VOZIDLO PO NEHODĚ |
| `stav_po_nehode` | `p50a` | popisek | popisek kódu p50a z číselníku (VOZIDLO PO NEHODĚ); neznámý kód = 'mimo číselník (kód)' |
| `unik_hmot_kod` | `p50b` | kód | ÚNIK PROVOZNÍCH, PŘEPRAVOVANÝCH HMOT |
| `unik_hmot` | `p50b` | popisek | popisek kódu p50b z číselníku (ÚNIK PROVOZNÍCH, PŘEPRAVOVANÝCH HMOT); neznámý kód = 'mimo číselník (kód)' |
| `vyprosteni_kod` | `p51` | kód | ZPŮSOB VYPROŠTĚNÍ OSOB Z VOZIDLA |
| `vyprosteni` | `p51` | popisek | popisek kódu p51 z číselníku (ZPŮSOB VYPROŠTĚNÍ OSOB Z VOZIDLA); neznámý kód = 'mimo číselník (kód)' |
| `smer_jizdy_kod` | `p52` | kód | SMĚR JÍZDY NEBO POSTAVENÍ VOZIDLA |
| `smer_jizdy` | `p52` | popisek | popisek kódu p52 z číselníku (SMĚR JÍZDY NEBO POSTAVENÍ VOZIDLA); neznámý kód = 'mimo číselník (kód)' |
| `kategorie_ridice_kod` | `p55a` | kód | KATEGORIE ŘIDIČE |
| `kategorie_ridice` | `p55a` | popisek | popisek kódu p55a z číselníku (KATEGORIE ŘIDIČE); neznámý kód = 'mimo číselník (kód)' |
| `stav_ridice_kod` | `p57` | kód | STAV ŘIDIČE |
| `stav_ridice` | `p57` | popisek | popisek kódu p57 z číselníku (STAV ŘIDIČE); neznámý kód = 'mimo číselník (kód)'; kód 2 = domněnka (pravděpodobně sloučené kódy 21/22) |
| `ovlivneni_ridice_kod` | `p58` | kód | VNĚJŠÍ OVLIVNĚNÍ ŘIDIČE |
| `ovlivneni_ridice` | `p58` | popisek | popisek kódu p58 z číselníku (VNĚJŠÍ OVLIVNĚNÍ ŘIDIČE); neznámý kód = 'mimo číselník (kód)' |
| `skoda_vozidla_kc` | `p53` | odvozeno | škoda na vozidle v Kč (p53 × 100; p53 je ve stokorunách) |

### Tabulka `nasledky`

| Nový název | Kód PČR | Role | Popis |
|---|---|---|---|
| `id_nehody` | `p1` | klíč | IDENTIFIKAČNÍ ČÍSLO |
| `id_vozidla` | `id_vozidla` | klíč | pořadové číslo vozidla v rámci nehody (v číselníku není), spolu s id_nehody určuje vozidlo |
| `role_v_vozidle_kod` | `p59a` | kód | OZNAČENÍ OSOBY |
| `role_v_vozidle` | `p59a` | popisek | popisek kódu p59a z číselníku (OZNAČENÍ OSOBY); neznámý kód = 'mimo číselník (kód)' |
| `ochranny_prvek_kod` | `p59b` | kód | BLIŽŠÍ OZNAČENÍ OSOBY |
| `ochranny_prvek` | `p59b` | popisek | popisek kódu p59b z číselníku (BLIŽŠÍ OZNAČENÍ OSOBY); neznámý kód = 'mimo číselník (kód)' |
| `pohlavi_kod` | `p59c` | kód | POHLAVÍ OSOBY |
| `pohlavi` | `p59c` | popisek | popisek kódu p59c z číselníku (POHLAVÍ OSOBY); neznámý kód = 'mimo číselník (kód)' |
| `vek` | `p59d` | hodnota | VĚK OSOBY |
| `stat_kod` | `p59e` | kód | STÁTNÍ PŘÍSLUŠNOST (STÁT) |
| `prvni_pomoc_kod` | `p59f` | kód | POSKYTNUTÍ PRVNÍ POMOCI |
| `prvni_pomoc` | `p59f` | popisek | popisek kódu p59f z číselníku (POSKYTNUTÍ PRVNÍ POMOCI); neznámý kód = 'mimo číselník (kód)' |
| `nasledek_kod` | `p59g` | kód | NÁSLEDKY |
| `nasledek` | `p59g` | popisek | popisek kódu p59g z číselníku (NÁSLEDKY); neznámý kód = 'mimo číselník (kód)' |

### Tabulka `chodci`

| Nový název | Kód PČR | Role | Popis |
|---|---|---|---|
| `id_nehody` | `p1` | klíč | IDENTIFIKAČNÍ ČÍSLO |
| `kategorie_chodce_kod` | `p29` | kód | KATEGORIE CHODCE |
| `kategorie_chodce` | `p29` | popisek | popisek kódu p29 z číselníku (KATEGORIE CHODCE); neznámý kód = 'mimo číselník (kód)' |
| `reflexni_prvky_kod` | `p29a` | kód | REFLEXNÍ PRVKY U CHODCE |
| `reflexni_prvky` | `p29a` | popisek | popisek kódu p29a z číselníku (REFLEXNÍ PRVKY U CHODCE); neznámý kód = 'mimo číselník (kód)' |
| `osobni_prepravnik_kod` | `p29b` | kód | CHODEC NA OSOBNÍM PŘEPRAVNÍKU |
| `osobni_prepravnik` | `p29b` | popisek | popisek kódu p29b z číselníku (CHODEC NA OSOBNÍM PŘEPRAVNÍKU); neznámý kód = 'mimo číselník (kód)' |
| `stav_chodce_kod` | `p30` | kód | STAV CHODCE |
| `stav_chodce` | `p30` | popisek | popisek kódu p30 z číselníku (STAV CHODCE); neznámý kód = 'mimo číselník (kód)' |
| `alkohol_chodec_kod` | `p30a` | kód | ALKOHOL U CHODCE PŘÍTOMEN |
| `alkohol_chodec` | `p30a` | popisek | popisek kódu p30a z číselníku (ALKOHOL U CHODCE PŘÍTOMEN); neznámý kód = 'mimo číselník (kód)' |
| `droga_chodec_kod` | `p30b` | kód | DRUH DROGY U CHODCE |
| `droga_chodec` | `p30b` | popisek | popisek kódu p30b z číselníku (DRUH DROGY U CHODCE); neznámý kód = 'mimo číselník (kód)' |
| `chovani_chodce_kod` | `p31` | kód | CHOVÁNÍ CHODCE |
| `chovani_chodce` | `p31` | popisek | popisek kódu p31 z číselníku (CHOVÁNÍ CHODCE); neznámý kód = 'mimo číselník (kód)' |
| `situace_chodce_kod` | `p32` | kód | SITUACE V MÍSTĚ NEHODY |
| `situace_chodce` | `p32` | popisek | popisek kódu p32 z číselníku (SITUACE V MÍSTĚ NEHODY); neznámý kód = 'mimo číselník (kód)' |
| `pohlavi_kod` | `p33c` | kód | pohlaví osoby |
| `pohlavi` | `p33c` | popisek | popisek kódu p33c z číselníku (pohlaví osoby); neznámý kód = 'mimo číselník (kód)' |
| `vek` | `p33d` | hodnota | věk chodce |
| `stat_kod` | `p33e` | kód | státní příslušnost (stát) |
| `prvni_pomoc_kod` | `p33f` | kód | poskytnutí první pomoci |
| `prvni_pomoc` | `p33f` | popisek | popisek kódu p33f z číselníku (poskytnutí první pomoci); neznámý kód = 'mimo číselník (kód)' |
| `nasledek_kod` | `p33g` | kód | následky |
| `nasledek` | `p33g` | popisek | popisek kódu p33g z číselníku (následky); neznámý kód = 'mimo číselník (kód)' |

### Tabulka `gps`

| Nový název | Kód PČR | Role | Popis |
|---|---|---|---|
| `id_nehody` | `p1` | klíč | IDENTIFIKAČNÍ ČÍSLO |
| `d` | `d` | hodnota | souřadnice X (surová hodnota, převádí krok 05) |
| `e` | `e` | hodnota | souřadnice Y (surová hodnota, převádí krok 05) |

### Tabulka `nehody_geo`

| Nový název | Kód PČR | Role | Popis |
|---|---|---|---|
| `sjtsk_vychod_m` | `e` | hodnota | souřadnice S-JTSK (EPSG:5514), osa východ (x) v metrech; číselník ji označuje jako 'souřadnice Y' (nové sloupce nad rámec tabulky nehody; ostatní sloupce viz tabulka nehody) |
| `sjtsk_sever_m` | `d` | hodnota | souřadnice S-JTSK (EPSG:5514), osa sever (y) v metrech; číselník ji označuje jako 'souřadnice X' (nové sloupce nad rámec tabulky nehody; ostatní sloupce viz tabulka nehody) |
| `lat` | `d, e` | odvozeno | zeměpisná šířka WGS84 (stupně); NA = gps_ok False (nové sloupce nad rámec tabulky nehody; ostatní sloupce viz tabulka nehody) |
| `lon` | `d, e` | odvozeno | zeměpisná délka WGS84 (stupně); NA = gps_ok False (nové sloupce nad rámec tabulky nehody; ostatní sloupce viz tabulka nehody) |
| `gps_ok` | `d, e` | odvozeno | True = souřadnice nenulové a v hrubém obdélníku ČR (lat 48,5-51,1; lon 12,0-18,9) (nové sloupce nad rámec tabulky nehody; ostatní sloupce viz tabulka nehody) |
