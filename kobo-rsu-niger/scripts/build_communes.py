#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Produit data/communes.csv, le fichier média attaché au formulaire KoBo et
consommé par `select_one_from_file communes.csv`.

Colonnes attendues par KoBo : name, label, departement
(`departement` sert au choice_filter du formulaire).

Deux modes :

1. Sans source — écrit les 63 communes chefs-lieux de département.
   Le formulaire est fonctionnel mais incomplet.

2. Avec source — `python scripts/build_communes.py chemin/vers/communes.csv`
   Le fichier source doit contenir au minimum les colonnes
   `code_commune`, `nom_commune`, `code_departement`.
   C'est le mode à utiliser avec le référentiel des 266 communes issu du
   dépôt elections-niger-2020.
"""

import csv
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_xlsform import REGIONS, DEPARTEMENTS, code_dep  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "data" / "communes.csv"


def slug(texte):
    """Minuscule, sans accent, sans apostrophe — pour un `name` XML valide."""
    t = unicodedata.normalize("NFD", texte)
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = t.lower().replace("'", "_").replace("’", "_")
    return "".join(c if c.isalnum() else "_" for c in t).strip("_")


def depuis_chefs_lieux():
    lignes = []
    for code_r, _ in REGIONS:
        for i, nom_d in enumerate(DEPARTEMENTS[code_r], start=1):
            cd = code_dep(code_r, i)
            lignes.append({
                "name": f"{cd}_01",
                "label": nom_d,
                "departement": cd,
            })
    return lignes


def depuis_source(chemin):
    lignes = []
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            lignes.append({
                "name": r["code_commune"].strip(),
                "label": r["nom_commune"].strip(),
                "departement": r["code_departement"].strip(),
            })
    return lignes


def ecrire(lignes):
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    with open(SORTIE, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["name", "label", "departement"])
        w.writeheader()
        w.writerows(lignes)
    print(f"{len(lignes)} communes écrites dans {SORTIE}")
    if len(lignes) < 200:
        print("⚠️  Référentiel partiel : le Niger compte 266 communes. "
              "Relancer avec le référentiel complet avant tout déploiement.")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        ecrire(depuis_source(sys.argv[1]))
    else:
        ecrire(depuis_chefs_lieux())
