"""Rychlý přehled surových dat: pro každý soubor v data/raw vypíše řádky, sloupce a ukázku.

Spuštění z kořene repozitáře:  python src/00_inspect_raw.py > docs/raw_profile.txt
Výstup (docs/raw_profile.txt) pošli Claudovi – podle něj se navrhne ETL.
"""
from pathlib import Path

import pandas as pd

RAW = Path("data/raw")


def read_any(path: Path) -> dict[str, pd.DataFrame]:
    suf = path.suffix.lower()
    if suf in {".xlsx", ".xls"}:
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


for path in sorted(RAW.rglob("*")):
    if not path.is_file():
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
