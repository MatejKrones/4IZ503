"""Pomocná funkce (není samostatný krok): uložení kontrolních výstupů kroku do data/interim/checks_<krok>.json.

Každý skript 03-09 na konci zavolá uloz_kontroly("<název skriptu bez .py>", {...}) se svými kontrolními čísly
(počty řádků, součty, úspěšnost spojení, ...). Soubory čte src/10_validation_report.py a sestaví z nich
docs/etl_report.md, takže se čísla v reportu neopisují ručně. V souborech nejsou časové údaje, aby šly po
opakovaném běhu porovnat (stejná data = stejný obsah).
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ADRESAR = Path("data/interim")


def _vycisti(x):
    """Převede numpy / pandas typy na JSON (NaN a NA -> null, klíče slovníku na text)."""
    if isinstance(x, dict):
        return {str(k): _vycisti(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [_vycisti(v) for v in x]
    if isinstance(x, pd.DataFrame):
        return _vycisti(x.to_dict("records"))
    if isinstance(x, pd.Series):
        return _vycisti(x.to_dict())
    if x is pd.NA or x is None:
        return None
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if isinstance(x, (np.integer, int)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if math.isnan(x) else float(x)
    if isinstance(x, (pd.Timestamp, np.datetime64)) or hasattr(x, "isoformat"):
        return x.isoformat()
    return str(x) if not isinstance(x, str) else x


def uloz_kontroly(krok: str, data: dict) -> Path:
    """Uloží kontrolní čísla kroku do data/interim/checks_<krok>.json a vrátí cestu."""
    ADRESAR.mkdir(parents=True, exist_ok=True)
    cesta = ADRESAR / f"checks_{krok}.json"
    cesta.write_text(json.dumps(_vycisti(data), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return cesta


def nacti_kontroly(krok: str) -> dict:
    """Načte kontrolní čísla kroku (viz uloz_kontroly)."""
    cesta = ADRESAR / f"checks_{krok}.json"
    assert cesta.exists(), f"{cesta} neexistuje – nejdřív spusť krok {krok}"
    return json.loads(cesta.read_text(encoding="utf-8"))
