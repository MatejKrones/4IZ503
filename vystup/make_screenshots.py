"""Pomocný skript pro podklady k prezentaci: z úloh src/12-17 vyrobí PNG "screenshoty" výsledků.

Úlohy se spouští beze změny (exec zdrojového kódu), jen se zachytí výstup a v případě stromů a CF-Mineru
se doplní grafy (plot_tree, draw_rule). Nic v src/ se nemění.

Spuštění z kořene repozitáře:  .venv/bin/python vystup/make_screenshots.py
"""
import contextlib
import io
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn import tree as sktree

OUT = Path("vystup/obrazky")
OUT.mkdir(parents=True, exist_ok=True)


def cisti(text):
    """Odstraní šum CleverMineru (průběh přípravy dat, progress bary)."""
    radky = [r for r in text.splitlines()
             if not re.search(r"Elapsed Time|Starting data|Automatically reordering|Encoding columns|Data preparation|"
                              r"Will go for|Starting to mine|^Cleverminer version|^Done\. Total", r)]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(radky)).strip("\n")


def terminal(text, soubor, sirka_znaku=None):
    """Vykreslí text jako tmavý terminálový výpis do PNG."""
    radky = text.splitlines()
    sirka = sirka_znaku or max(len(r) for r in radky)
    fig = plt.figure(figsize=(sirka * 0.07 + 0.6, len(radky) * 0.152 + 0.5), facecolor="#1e1e1e")
    fig.text(0.2 / (sirka * 0.07 + 0.6), 1 - 0.25 / (len(radky) * 0.152 + 0.5), "\n".join(radky), color="#e6e6e6",
             family="DejaVu Sans Mono", fontsize=8, va="top", ha="left", linespacing=1.3)
    fig.savefig(OUT / soubor, dpi=170, facecolor=fig.get_facecolor())
    plt.close(fig)
    print("ulozeno", soubor)


def spust(skript, ns=None):
    """Spustí skript z src/ a vrátí (jeho výstup, jeho jmenný prostor)."""
    ns = {"__name__": "__main__"} if ns is None else ns
    buf = io.StringIO()
    kod = compile(Path(f"src/{skript}.py").read_text(encoding="utf-8"), f"src/{skript}.py", "exec")
    with contextlib.redirect_stdout(buf):
        exec(kod, ns)
    return buf.getvalue(), ns


# ---- 12: 4ft okolnosti + kontingenční tabulka s χ² ----------------------------------------------------------------
text, _ = spust("12_4ft_cont_table")
text = cisti(text)
cast_4ft, _, cast_chi = text.partition("\n\nNepřiměřená rychlost")
terminal(cast_4ft, "uloha_4ft_okolnosti_vysledky.png")
terminal("Nepřiměřená rychlost" + cast_chi, "uloha_kontingencni_tabulka_chi2.png")

# ---- 13: 4ft zranitelní (verze motocykl) --------------------------------------------------------------------------
text, _ = spust("13_4ft_vulnerable")
bloky = re.split(r"\n={20,}\n", text)
moto = next(b for b in bloky if b.startswith("Podmínka ucast_motocyklu"))
terminal(cisti(moto), "uloha_4ft_zranitelni_motocykl_vysledky.png")

# ---- 14: CF-Miner: seznam pravidel + histogramy draw_rule ---------------------------------------------------------
text, ns = spust("14_cf_miner")
terminal(cisti(text), "uloha_cf_miner_vysledky.png")
clm = ns["clm"]
for rid, nazev in ((4, "mimo_obec_motocykl"), (9, "v_obci_chodec"), (46, "motocykl")):
    with contextlib.redirect_stdout(io.StringIO()):
        clm.draw_rule(rid, show=False)  # parametr filename v CleverMineru 1.2.8 nefunguje, ukládáme sami
    plt.gcf().set_size_inches(12, 8.5)
    plt.gcf().tight_layout()
    plt.gcf().savefig(OUT / f"uloha_cf_histogram_pravidlo{rid}_{nazev}.png", dpi=130)
    plt.close("all")
    print("ulozeno histogram pravidla", rid)

# ---- 15: SD4ft: výpis pravidel 1, 5, 20, 25 -----------------------------------------------------------------------
text, ns = spust("15_sd4ft")
clm = ns["clm"]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    for rid in (1, 5, 20, 25):
        clm.print_rule(rid)
        print()
terminal(cisti(text).split("List of rules:")[0].strip() + "\n\n" + buf.getvalue().strip(), "uloha_sd4ft_pravidla_1_5_20_25.png")

# ---- 16: rozhodovací strom A a B: plot_tree (zachytí se při volání export_text) -----------------------------------
puvodni_export = sktree.export_text
nactene = []


def export_a_kresli(strom, feature_names=None, **kw):
    nactene.append((strom, list(feature_names)))
    return puvodni_export(strom, feature_names=feature_names, **kw)


sktree.export_text = export_a_kresli
try:
    text, _ = spust("16_decision_tree")
finally:
    sktree.export_text = puvodni_export
for (strom, nazvy), pismeno in zip(nactene, "AB"):
    fig, ax = plt.subplots(figsize=(44, 11))
    sktree.plot_tree(strom, feature_names=nazvy, class_names=["bez těžkého", "těžký"], filled=True, rounded=True,
                     impurity=False, proportion=False, fontsize=11, ax=ax)
    fig.tight_layout()
    fig.savefig(OUT / f"uloha_strom_{pismeno}.png", dpi=130)
    plt.close(fig)
    print("ulozeno strom", pismeno)
bloky = [b for b in re.split(r"\n={50,}\n", text)[1:]]
for b, pismeno in zip(bloky, "AB"):
    b = re.sub(r"export_text.*?(?=Důležitost)", "", b, flags=re.S)  # textový strom je jen v grafu
    terminal(b.strip(), f"uloha_strom_{pismeno}_metriky_listy.png")

# ---- 17: logit: výpis OR + forest plot -----------------------------------------------------------------------------
text, _ = spust("17_logit")
terminal(cisti(text), "uloha_logit_vysledky_OR.png")
