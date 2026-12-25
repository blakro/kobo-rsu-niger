#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Produit data/communes.csv, le fichier média attaché au formulaire KoBo et
consommé par `select_one_from_file communes.csv`.

Colonnes attendues par KoBo : name, label, departement
(`departement` sert au choice_filter du formulaire).

Le contenu vient de data/referentiel_administratif.csv. Pour corriger ou
mettre à jour une commune : modifier ce fichier, puis relancer ce script. Si
une région ou un département change, relancer aussi build_xlsform.py.
"""

import csv
from pathlib import Path

from referentiel import departements, lire_referentiel, regions

SORTIE = Path(__file__).resolve().parent.parent / "data" / "communes.csv"


def lignes_communes(referentiel):
    return [{"name": r["code_commune"], "label": r["commune"],
             "departement": r["code_departement"]} for r in referentiel]


def ecrire(chemin=SORTIE):
    referentiel = lire_referentiel()
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["name", "label", "departement"],
                           lineterminator="\n")
        w.writeheader()
        w.writerows(lignes_communes(referentiel))
    print(f"{len(referentiel)} communes ({len(regions(referentiel))} régions, "
          f"{len(departements(referentiel))} départements et villes) écrites dans {chemin}")


if __name__ == "__main__":
    ecrire()
