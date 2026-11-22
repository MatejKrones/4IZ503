"""Sdílené parametry spojení nehod s počasím ČHMÚ (není samostatný krok, importují ho 07_*.py).

Hodnoty vycházejí z empirického testu časování (docs/data_dictionary.md, sekce
"Rozhodnutí – časování počasí ČHMÚ"): k nehodě ze dne D se přiřadí hodnota stanice s datem
D + posun; je-li uvedena ranní hranice a nehoda má hodinu (lokální čas) menší než hranice,
posun se sníží o 1 (měření ČHMÚ v 06:00 UTC = 7:00 / 8:00 místního času).
Nehody s neznámým časem (hodina = NA) hranici nedostanou, platí základní posun.
"""

MAX_VZDALENOST_KM = 30  # nejbližší stanice s hodnotou musí být nejvýš takto daleko

# (název sloupce, prvek ČHMÚ, posun dne, ranní hranice v hodinách nebo None, popis)
PROMENNE = [
    ("teplota_prum", "T", 0, None, "denní průměrná teplota (°C), typ hodnoty AVG"),
    ("teplota_min", "TMI", 0, None, "denní minimální teplota (°C)"),
    ("teplota_max", "TMA", 0, None, "denní maximální teplota (°C)"),
    ("srazky_mm", "SRA", 0, 8, "denní úhrn srážek (mm); před 8:00 hodnota dne D-1"),
    ("snih_cm", "SCE", 1, None, "sněhová pokrývka (cm), ranní měření dne D+1 (po nehodě; pro popisnou analýzu)"),
    ("snih_rano_cm", "SCE", 0, 8, "sněhová pokrývka (cm), poslední ranní měření před nehodou "
                                  "(D, před 8:00 D-1; bez informace z budoucnosti; pro predikci)"),
    ("vitr_max", "Fmax", 0, None, "maximální rychlost větru; slabě ověřený posun (test jen 70 nehod)"),
]
