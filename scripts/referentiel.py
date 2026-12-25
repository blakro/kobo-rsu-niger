# -*- coding: utf-8 -*-
"""
Lecture du référentiel administratif : data/referentiel_administratif.csv.

Une ligne par commune, avec les codes et les noms de sa région et de son
département. C'est la source unique du formulaire (régions et départements,
feuille `choices`) et de son fichier média (communes) : les deux sont générés
à partir d'elle et ne peuvent donc pas se contredire.

Codes : « P-codes » d'OCHA (NE006 → NE006008 → NE006008004). Chaque code
commence par celui du niveau supérieur. Ce sont ceux des jeux de données
humanitaires sur le Niger (HDX) : les ménages collectés se croisent
directement avec la pluviométrie, les inondations ou la population.
"""

import csv
from pathlib import Path

FICHIER = Path(__file__).resolve().parent.parent / "data" / "referentiel_administratif.csv"

COLONNES = ["code_region", "region", "code_departement", "departement",
            "code_commune", "commune"]


def lire_referentiel(chemin=FICHIER):
    """Liste de dictionnaires, une ligne par commune. Refuse un fichier incohérent."""
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        lecteur = csv.DictReader(f)
        absentes = [c for c in COLONNES if c not in (lecteur.fieldnames or [])]
        if absentes:
            raise ValueError(f"{chemin} : colonnes absentes : {', '.join(absentes)}")
        lignes = [{c: (r[c] or "").strip() for c in COLONNES} for r in lecteur]

    erreurs = incoherences(lignes)
    if erreurs:
        raise ValueError(f"{chemin} : " + " ; ".join(erreurs[:5]))
    return lignes


def incoherences(lignes):
    """Erreurs qui videraient une liste du formulaire sans prévenir."""
    erreurs, communes, noms = [], set(), {}
    for n, r in enumerate(lignes, start=2):
        if not all(r[c] for c in COLONNES):
            erreurs.append(f"ligne {n} : valeur manquante")
            continue
        if not (r["code_commune"].startswith(r["code_departement"])
                and r["code_departement"].startswith(r["code_region"])):
            erreurs.append(f"ligne {n} : codes non emboîtés")
        if r["code_commune"] in communes:
            erreurs.append(f"ligne {n} : code commune {r['code_commune']} en double")
        communes.add(r["code_commune"])
        for code, nom in ((r["code_region"], r["region"]),
                          (r["code_departement"], r["departement"])):
            if noms.setdefault(code, nom) != nom:
                erreurs.append(f"ligne {n} : {code} porte deux noms "
                               f"({noms[code]} / {nom})")
    return erreurs


def regions(lignes):
    """[(code, nom)] sans doublon, dans l'ordre du fichier."""
    return list(dict.fromkeys((r["code_region"], r["region"]) for r in lignes))


def departements(lignes):
    """[(code, nom, code_region)] sans doublon, dans l'ordre du fichier."""
    return list(dict.fromkeys(
        (r["code_departement"], r["departement"], r["code_region"]) for r in lignes))
