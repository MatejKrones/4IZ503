"""Spuštění celé ETL pipeline: kroky 03-11 v pořadí, při chybě skončí.

Použití z kořene repozitáře:
    python src/run_etl.py                # kroky 03-11
    python src/run_etl.py --download     # nejdřív krok 01 (stažení ČHMÚ)
    python src/run_etl.py --quiet        # výstup kroků se vypíše jen při chybě

Co skript dělá:
- spouští jednotlivé skripty stejným Pythonem, kterým běží (sys.executable), vždy z kořene repozitáře,
- při chybě kroku okamžitě skončí s jeho návratovým kódem (další kroky se nespustí),
- na konci vypíše dobu běhu každého kroku, celkový čas a seznam souborů v data/processed.

Kroky 02 (průzkum PČR a datový slovník) a 01 (stažení ČHMÚ, jen s --download) nejsou součástí běžného běhu.
Krok 07_test_weather_timing.py musí běžet před 07_join_weather.py (spojení čte výsledek testu).
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

KROKY = [  # (číslo, skript, co dělá)
    ("03", "03_load_pcr.py", "načtení tabulek PČR"),
    ("04", "04_clean_pcr.py", "čištění dat PČR, čitelné názvy sloupců"),
    ("05", "05_coordinates.py", "převod souřadnic do WGS84"),
    ("06", "06_load_chmi.py", "načtení dat ČHMÚ"),
    ("07", "07_test_weather_timing.py", "test časování počasí"),
    ("07", "07_join_weather.py", "spojení počasí s nehodami"),
    ("08", "08_join_territory.py", "okresy a obyvatelé"),
    ("09", "09_build_model.py", "datový model"),
    ("10", "10_validation_report.py", "validační report"),
    ("11", "11_ds_matrix.py", "datová matice pro CleverMiner a její profil"),
]
KROK_STAZENI = ("01", "01_download_chmi.py", "stažení dat ČHMÚ")
VYSTUP = Path("data/processed")


def spust(cislo: str, skript: str, popis: str, quiet: bool) -> float:
    """Spustí jeden krok, vrátí dobu běhu v sekundách; při chybě celý běh ukončí."""
    cesta = Path("src") / skript
    print(f"\n=== Krok {cislo}: {skript} – {popis} ===", flush=True)
    start = time.perf_counter()
    vysledek = subprocess.run([sys.executable, str(cesta)], capture_output=quiet, text=True)
    trvani = time.perf_counter() - start
    if vysledek.returncode != 0:
        if quiet:  # v tichém režimu ukážeme výstup až při chybě
            print(vysledek.stdout, end="")
            print(vysledek.stderr, end="", file=sys.stderr)
        print(f"\nCHYBA: krok {cislo} ({skript}) skončil s kódem {vysledek.returncode}; běh přerušen.", file=sys.stderr)
        sys.exit(vysledek.returncode)
    print(f"krok {cislo} hotov za {trvani:.1f} s", flush=True)
    return trvani


def main() -> None:
    parser = argparse.ArgumentParser(description="Spustí kroky ETL 03-10 (viz docs/workflow.md).")
    parser.add_argument("--download", action="store_true", help="před krokem 03 spustit i krok 01 (stažení ČHMÚ)")
    parser.add_argument("--quiet", action="store_true", help="vypsat výstup kroků jen při chybě")
    args = parser.parse_args()

    if not Path("src/run_etl.py").exists():
        sys.exit("Spouštěj skript z kořene repozitáře: python src/run_etl.py")

    kroky = ([KROK_STAZENI] if args.download else []) + KROKY
    start = time.perf_counter()
    doby = [(c, s, spust(c, s, p, args.quiet)) for c, s, p in kroky]
    celkem = time.perf_counter() - start

    print("\n=== Hotovo ===")
    for cislo, skript, trvani in doby:
        print(f"  {cislo}  {skript:28} {trvani:6.1f} s")
    print(f"Celkový čas: {celkem:.1f} s ({celkem / 60:.1f} min)")
    print(f"\nVýstupy v {VYSTUP}:")
    for soubor in sorted(VYSTUP.glob("*")):
        if soubor.is_file() and not soubor.name.startswith("."):
            print(f"  {soubor.name:26} {soubor.stat().st_size / 1e6:8.2f} MB")


if __name__ == "__main__":
    main()
