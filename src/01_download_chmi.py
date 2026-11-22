"""Stažení denních meteorologických dat ČHMÚ za rok 2025.

Zdroj: https://opendata.chmi.cz/meteorology/climate/historical_csv/
       (popis: https://opendata.chmi.cz/meteorology/climate/Klimatologicka_data_popis.pdf)

Postup:
  1. metadata stanic (metadata/meta1.csv) -> data/raw/chmi/meta1.csv
  2. pro každou kategorii se načte seznam souborů, které na portálu opravdu existují
     (dly-<stanice>-<prvek>.csv), takže se nestahuje nic, co neexistuje
  3. stáhnou se jen požadované prvky; z každého souboru se ponechá hlavička + řádky roku 2025
     -> data/raw/chmi/daily/<prvek>/dly-<stanice>-<prvek>.csv

Prvky: T (prům. teplota), TMA/TMI (max./min. teplota), SRA (srážky), SCE (sníh), Fmax (max. vítr)
Spuštění z kořene repozitáře:  python src/01_download_chmi.py
Skript lze pustit znovu – již stažené soubory přeskočí.
"""
from __future__ import annotations

import re
import ssl
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

BASE = "https://opendata.chmi.cz/meteorology/climate/historical_csv"
OUT = Path("data/raw/chmi")
YEAR = "2025"

# kategorie (podsložka na portálu) -> prvky, které chceme
WANTED = {
    "temperature": {"T", "TMA", "TMI"},
    "precipitation": {"SRA"},
    "snow": {"SCE"},
    "wind": {"Fmax"},
}

try:  # certifikáty z balíčku certifi (řeší SSL chybu Pythonu z python.org na macOS)
    import certifi

    CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    CTX = ssl.create_default_context()


def get(url: str, attempts: int = 4) -> bytes:
    for i in range(attempts):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "4IZ503-student-project"})
            with urllib.request.urlopen(req, context=CTX, timeout=60) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise
            if i == attempts - 1:
                raise
        except (urllib.error.URLError, TimeoutError):
            if i == attempts - 1:
                raise
        time.sleep(2 * (i + 1))
    raise RuntimeError("unreachable")


def list_files(category: str) -> list[str]:
    html = get(f"{BASE}/data/daily/{category}/").decode("utf-8", "replace")
    return sorted(set(re.findall(r'href="(?:[^"]*/)?(dly-[^"/]+\.csv)"', html)))


def keep_year(raw: bytes) -> tuple[bytes, int]:
    """Ponechá hlavičku a řádky daného roku (soubory obsahují celou historii stanice)."""
    lines = raw.decode("utf-8", "replace").splitlines()
    header, body = lines[0], lines[1:]
    kept = [ln for ln in body if f",{YEAR}-" in ln or f";{YEAR}-" in ln]
    return ("\n".join([header, *kept]) + "\n").encode("utf-8"), len(kept)


def download(category: str, name: str, element: str) -> tuple[str, int]:
    target = OUT / "daily" / element / name
    if target.exists():
        return name, -1
    raw = get(f"{BASE}/data/daily/{category}/{name}")
    data, n = keep_year(raw)
    if n:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return name, n


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    meta = OUT / "meta1.csv"
    if not meta.exists():
        meta.write_bytes(get(f"{BASE}/metadata/meta1.csv"))
    print(f"Metadata stanic: {meta}")

    jobs = []
    for category, elements in WANTED.items():
        files = list_files(category)
        mine = [(category, f, f.removesuffix(".csv").rsplit("-", 1)[1]) for f in files]
        mine = [j for j in mine if j[2] in elements]
        print(f"{category}: {len(files)} souborů na portálu, k stažení {len(mine)}")
        jobs.extend(mine)

    if not jobs:
        raise SystemExit("Žádné soubory – zkontroluj, zda se nezměnila struktura portálu (pošli výpis Claudovi).")

    done = with_data = skipped = 0
    errors = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(download, *j) for j in jobs]
        for fut in as_completed(futures):
            done += 1
            try:
                _, n = fut.result()
                if n > 0:
                    with_data += 1
                elif n == -1:
                    skipped += 1
            except Exception as exc:  # noqa: BLE001
                errors.append(str(exc))
            if done % 100 == 0 or done == len(jobs):
                print(f"  {done}/{len(jobs)} hotovo | s daty {YEAR}: {with_data} | přeskočeno (už staženo): {skipped} | chyb: {len(errors)}")

    print("\nSouhrn podle prvku (soubory s daty za rok 2025):")
    for el_dir in sorted((OUT / "daily").glob("*")):
        print(f"  {el_dir.name:5s} {len(list(el_dir.glob('*.csv')))} stanic")
    if errors:
        print(f"\nChyby ({len(errors)}), prvních 5:")
        for e in errors[:5]:
            print("  ", e)
        print("Pusť skript znovu – stažené soubory přeskočí a zkusí jen zbytek.")


if __name__ == "__main__":
    main()