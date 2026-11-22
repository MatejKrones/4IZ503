"""Rychlý přehled surových dat: pro každý soubor v data/raw vypíše řádky, sloupce a ukázku.

Spuštění z kořene repozitáře:  python src/00_inspect_raw.py > docs/raw_profile.txt
Výstup (docs/raw_profile.txt) pošli Claudovi – podle něj se navrhne ETL.
Soubory PČR (.xls) jsou ve skutečnosti HTML tabulky; denní soubory ČHMÚ se jen shrnují.
"""
import re
from collections import Counter
from pathlib import Path

import pandas as pd

RAW = Path("data/raw")
DAILY = RAW / "chmi" / "daily"  # denní soubory ČHMÚ – vypisujeme jen souhrn


def read_html_table(path: Path) -> pd.DataFrame:
    """Soubory PČR mají příponu .xls, ale uvnitř je HTML tabulka (<TR><TD>...).
    Čteme je jednoduše regulárními výrazy (bez dalších knihoven)."""
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("cp1250")
    rows = re.findall(r"<TR>(.*?)</TR>", text, flags=re.S | re.I)
    hlavicka = re.findall(r"<TH>(.*?)</TH>", rows[0], flags=re.S | re.I)
    data = [re.findall(r"<TD>(.*?)</TD>", r, flags=re.S | re.I) for r in rows[1:]]
    # kontrola: kolik buněk mají řádky ve srovnání s hlavičkou
    pocty = Counter(len(r) for r in data)
    print(f"   hlavička: {len(hlavicka)} sloupců; počty buněk v řádcích: {dict(pocty)}")
    sirka = max(len(hlavicka), max(pocty))
    # chybějící názvy sloupců doplníme, ať se nic neztratí
    hlavicka += [f"(bez názvu {i})" for i in range(len(hlavicka), sirka)]
    data = [r + [None] * (sirka - len(r)) for r in data]
    return pd.DataFrame(data, columns=hlavicka)


def read_any(path: Path) -> dict[str, pd.DataFrame]:
    suf = path.suffix.lower()
    if suf == ".xls":  # PČR: ve skutečnosti HTML
        return {"HTML tabulka": read_html_table(path)}
    if suf == ".xlsx":
        return pd.read_excel(path, sheet_name=None, header=None, nrows=4000)
    if suf in {".csv", ".txt"}:
        for enc in ("utf-8", "cp1250", "latin2"):
            for sep in (";", ",", "\t"):
                try:
                    df = pd.read_csv(path, sep=sep, encoding=enc, low_memory=False)
                    if df.shape[1] > 1:
                        return {f"enc={enc} sep={sep!r}": df}
                except Exception:
                    continue
    return {}


def summarize_daily() -> None:
    """Denní soubory ČHMÚ: za každý prvek (podsložku) počet souborů a rozsah řádků."""
    print("=" * 100)
    print(f"{DAILY}  (souhrn)")
    for folder in sorted(p for p in DAILY.iterdir() if p.is_dir()):
        files = sorted(folder.glob("*.csv"))
        radky = [len(pd.read_csv(f)) for f in files]
        print(f"-- {folder.name}: {len(files)} souborů, řádků na soubor min {min(radky)}, max {max(radky)}")
    ukazka = next(next(p for p in sorted(DAILY.iterdir()) if p.is_dir()).glob("*.csv"))
    print(f"   ukázka ({ukazka.name}):")
    print(pd.read_csv(ukazka).head(3).to_string())


for path in sorted(RAW.rglob("*")):
    if not path.is_file() or path.name == ".DS_Store":
        continue
    if DAILY in path.parents:  # denní soubory shrnuje summarize_daily()
        continue
    print("=" * 100)
    print(f"{path}  ({path.stat().st_size / 1e6:.1f} MB)")
    try:
        sheets = read_any(path)
    except Exception as exc:
        print(f"  nelze načíst: {exc}")
        continue
    if not sheets:
        print("  (formát nepodporován – přeskočeno)")
    for name, df in sheets.items():
        print(f"-- {name}: {df.shape[0]} řádků × {df.shape[1]} sloupců")
        print("   sloupce:", list(df.columns)[:80])
        with pd.option_context("display.width", 250, "display.max_columns", 40):
            print(df.head(3).to_string(max_colwidth=25))

summarize_daily()
