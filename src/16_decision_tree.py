"""Krok 16: úloha 6 – rozhodovací strom (prediktivní model těžkého následku).

Otázka: lze z okolností nehody předpovědět těžký následek a které proměnné rozhodují?

Vstup:  data/processed/ds_matrix.parquet (krok 11)
Výstup: výpis v terminálu (metriky, pravidla stromu, důležitost atributů); žádné soubory

Ochrana proti úniku informací (strom je na něj citlivější než pravidla z CleverMineru):
- alkohol_vinik: jen příznak "ano" / ostatní (hodnota "nezjištěno" vzniká hlavně u lehkých nehod, kde se test nedělá),
- drogy_vinik a nejmladsi_ridic_jezdec_kat se nepoužívají (neznámé hodnoty závisí na závažnosti nehody),
- nehody s neznámou denní dobou se z modelu vyřadí (jen 0,2 % z nich je těžkých),
- místo snih_kat se používá snih_rano_kat (měření před nehodou),
- druh_nehody se nepoužívá (je téměř totožný s ucast_chodce a prozrazuje následek, např. srážka s chodcem).

Dvě varianty: A) všechny nehody, B) jen nehody bez zranitelných účastníků (bez chodce, motocyklu a cyklisty, ~87 %),
kde se strom nemůže opřít o "zjevné" ucast_* a ukáže, co rozhoduje u běžných nehod aut.

Ke každému stromu se vypíše pro každý list jeho cesta (podmínky), počet nehod a skutečný podíl těžkých (export_text ukazuje
jen třídu, ne podíl; hlubší dělení se stejnou třídou v obou větvích mění jen tento podíl). plot_tree se nepoužívá
(potřebuje matplotlib, který projekt nemá).

Model: DecisionTreeClassifier(max_depth=4, min_samples_leaf=300, class_weight="balanced"), rozdělení 70 % / 30 %
stratifikovaně podle cíle (cíl je nevyvážený, 2,1 % těžkých); kvůli nevyváženosti se hodnotí ROC AUC,
balanced accuracy a recall těžkých nehod, ne obyčejná accuracy.

Spuštění z kořene repozitáře:  python src/16_decision_tree.py
"""
from pathlib import Path

import pandas as pd
from sklearn.metrics import balanced_accuracy_score, recall_score, precision_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier, export_text

ZRANITELNI = ["ucast_chodce", "ucast_motocyklu", "ucast_cyklisty"]
OKOLNOSTI = ["lokalita", "druh_komunikace", "smerove_pomery", "viditelnost_kratce", "stav_povrchu", "denni_doba",
             "pricina_podskupina", "pocet_vozidel_kat", "snih_rano_kat"]


def cesty_listu(strom, nazvy):
    """Pro každý list stromu vrátí text cesty (podmínky od kořene); one-hot sloupec <= 0,5 = 'není', > 0,5 = 'je'."""
    t = strom.tree_
    vysledek = {}

    def projdi(uzel, podminky):
        if t.children_left[uzel] == -1:  # list
            vysledek[uzel] = " & ".join(podminky) if podminky else "(celý strom je jeden list)"
            return
        nazev = nazvy[t.feature[uzel]]
        projdi(t.children_left[uzel], podminky + [f"NE {nazev}"])
        projdi(t.children_right[uzel], podminky + [f"ANO {nazev}"])

    projdi(0, [])
    return vysledek


def vyhodnot(nazev, d, nominalni):
    """Natrénuje strom na nehodách d s atributy nominalni, vypíše metriky, strom a listy s podíly těžkých."""
    print(f"\n{'=' * 110}\n{nazev}: {len(d)} nehod, těžkých {int((d['tezky_nasledek'] == 'ano').sum())} "
          f"({100 * (d['tezky_nasledek'] == 'ano').mean():.2f} %)")
    # kategoriální atributy -> 0/1 sloupce (one-hot); astype(str) zahodí pořadové kategorie; alkohol jen jako příznak "ano"
    X = pd.get_dummies(d[nominalni].astype(str)).assign(alkohol_ano=(d["alkohol_vinik"] == "ano").astype(int))
    y = (d["tezky_nasledek"] == "ano").astype(int)
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.3, stratify=y, random_state=42)
    strom = DecisionTreeClassifier(max_depth=4, min_samples_leaf=300, class_weight="balanced", random_state=42)
    strom.fit(X_tr, y_tr)

    print(f"trénink {len(X_tr)} nehod, test {len(X_te)} nehod (těžkých v testu: {int(y_te.sum())})")
    for jmeno, X_, y_ in (("trénink", X_tr, y_tr), ("test", X_te, y_te)):
        p = strom.predict_proba(X_)[:, 1]
        predikce = strom.predict(X_)
        print(f"{jmeno:8} ROC AUC {roc_auc_score(y_, p):.3f} | balanced accuracy {balanced_accuracy_score(y_, predikce):.3f} | "
              f"recall {recall_score(y_, predikce):.3f} | precision {precision_score(y_, predikce):.3f}")

    print("\nexport_text (class 0 = bez těžkého následku, 1 = těžký následek):")
    print(export_text(strom, feature_names=list(X.columns)))

    dulezitost = pd.Series(strom.feature_importances_, index=X.columns)
    atribut = dulezitost.groupby(lambda c: next((a for a in nominalni if c.startswith(a + "_")), c)).sum()
    print("Důležitost atributů (součet přes kategorie, jen nenulové):")
    print(atribut[atribut > 0].sort_values(ascending=False).round(3).to_string())

    # listy: cesta, předpovězená třída, počty a skutečný podíl těžkých (na testu i na všech nehodách)
    cesty = cesty_listu(strom, list(X.columns))
    souhrn = pd.DataFrame({"list": strom.apply(X_te), "tezky": y_te.to_numpy()}).groupby("list")["tezky"].agg(nehod_test="size", tezkych_test="sum", podil_test="mean")
    vse = pd.DataFrame({"list": strom.apply(X), "tezky": y.to_numpy()}).groupby("list")["tezky"].agg(nehod_vse="size", tezkych_vse="sum", podil_vse="mean")
    souhrn = souhrn.join(vse)
    souhrn["trida"] = [int(strom.tree_.value[i][0].argmax()) for i in souhrn.index]
    print("\nListy stromu seřazené podle podílu těžkých nehod (podíl v %, test = 30 % dat, vse = všechny nehody):")
    for i, r in souhrn.sort_values("podil_vse", ascending=False).iterrows():
        print(f"list {i:>2} třída {int(r['trida'])} | test {int(r['nehod_test']):>5} nehod, {int(r['tezkych_test']):>3} těžkých, {100 * r['podil_test']:5.1f} % | "
              f"vše {int(r['nehod_vse']):>5} nehod, {int(r['tezkych_vse']):>3} těžkých, {100 * r['podil_vse']:5.1f} % | {cesty[i]}")


df = pd.read_parquet(Path("data/processed/ds_matrix.parquet"))
print(f"matice: {len(df)} nehod, těžkých {int((df['tezky_nasledek'] == 'ano').sum())}")
d = df[df["denni_doba"] != "neznámá"].copy()  # neznámá denní doba = nehody bez uvedeného času
print(f"po vyřazení neznámé denní doby: {len(d)} nehod ({len(df) - len(d)} vyřazeno)")

vyhodnot("A) všechny nehody", d, OKOLNOSTI + ZRANITELNI)
bez = d[(d[ZRANITELNI] == "ne").all(axis=1)]
print(f"\nbez zranitelných účastníků: {len(bez)} nehod ({100 * len(bez) / len(d):.1f} % z {len(d)})")
vyhodnot("B) bez zranitelných účastníků (bez chodce, motocyklu, cyklisty)", bez, OKOLNOSTI)
