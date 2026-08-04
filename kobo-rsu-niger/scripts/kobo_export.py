#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Extraction des soumissions KoBoToolbox (API v2) vers CSV et SQLite.

API v2 : GET https://[serveur]/api/v2/assets/{uid}/data/
En-tête : Authorization: Token <jeton>
Les réponses sont paginées : suivre le champ `next` tant qu'il n'est pas nul.
(L'API v1, encore présente dans beaucoup de scripts en circulation, est
dépréciée.)

Serveurs :
  - https://kf.kobotoolbox.org   serveur global
  - https://eu.kobotoolbox.org   serveur UE, successeur de
                                 kobo.humanitarianresponse.info (OCHA)

Configuration par variables d'environnement — jamais de jeton en dur :
    export KOBO_SERVEUR="https://eu.kobotoolbox.org"
    export KOBO_TOKEN="..."
    export KOBO_ASSET_UID="aXXXXXXXXXXXXXXXXXXXXX"

Usage :
    python scripts/kobo_export.py --sortie exports/
    python scripts/kobo_export.py --depuis 2026-08-01   # soumissions récentes
"""

import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

RACINE = Path(__file__).resolve().parent.parent
GROUPE_REPEAT = "membres"


def config():
    manquantes = [v for v in ("KOBO_TOKEN", "KOBO_ASSET_UID")
                  if not os.environ.get(v)]
    if manquantes:
        sys.exit(f"Variables d'environnement manquantes : {', '.join(manquantes)}")
    return {
        "serveur": os.environ.get("KOBO_SERVEUR",
                                  "https://eu.kobotoolbox.org").rstrip("/"),
        "token": os.environ["KOBO_TOKEN"],
        "uid": os.environ["KOBO_ASSET_UID"],
    }


def recuperer(cfg, depuis=None, taille_page=1000):
    """Parcourt la pagination de l'API v2 et renvoie la liste des soumissions."""
    url = f"{cfg['serveur']}/api/v2/assets/{cfg['uid']}/data/"
    entetes = {"Authorization": f"Token {cfg['token']}"}
    params = {"limit": taille_page, "format": "json"}
    if depuis:
        params["query"] = json.dumps({"_submission_time": {"$gte": depuis}})

    soumissions, page = [], 1
    while url:
        r = requests.get(url, headers=entetes, params=params, timeout=120)
        if r.status_code == 401:
            sys.exit("401 — jeton invalide ou expiré. Régénérer sur "
                     f"{cfg['serveur']}/account/security")
        if r.status_code == 404:
            sys.exit("404 — asset introuvable. Vérifier KOBO_ASSET_UID et le "
                     "serveur (global / UE).")
        r.raise_for_status()
        charge = r.json()
        lot = charge.get("results", [])
        soumissions.extend(lot)
        print(f"  page {page} : {len(lot)} soumissions "
              f"(cumul {len(soumissions)})")
        url, params, page = charge.get("next"), None, page + 1
    return soumissions


def aplatir(soumissions):
    """Sépare la table ménage de la table membres (groupe repeat)."""
    menages, membres = [], []
    for s in soumissions:
        ligne = {}
        for cle, valeur in s.items():
            if cle.endswith(f"/{GROUPE_REPEAT}") or cle == GROUPE_REPEAT:
                for i, m in enumerate(valeur or [], start=1):
                    enr = {"_parent_index": s["_id"], "rang_membre": i}
                    enr.update({k.split("/")[-1]: v for k, v in m.items()})
                    membres.append(enr)
            elif not isinstance(valeur, (list, dict)):
                ligne[cle.split("/")[-1]] = valeur
        menages.append(ligne)
    return pd.DataFrame(menages), pd.DataFrame(membres)


def controles_qualite(df_menages, df_membres):
    """Contrôles minimaux avant toute exploitation — à lancer chaque jour."""
    alertes = []
    if df_menages.empty:
        return ["Aucune soumission extraite."]

    doublons = df_menages["cle_menage"].duplicated(keep=False).sum() \
        if "cle_menage" in df_menages else 0
    if doublons:
        alertes.append(f"{doublons} soumissions partagent une clé ménage "
                       "identique — lancer dedup_menages.py")

    if "taille_menage" in df_menages and not df_membres.empty:
        declare = df_menages.set_index("_id")["taille_menage"]
        saisi = df_membres.groupby("_parent_index").size()
        ecarts = (declare - saisi.reindex(declare.index).fillna(0)).abs()
        n = int((ecarts > 0).sum())
        if n:
            alertes.append(f"{n} ménages où la taille déclarée diffère du "
                           "nombre de membres saisis")

    if "cm_telephone" in df_menages:
        tel = df_menages["cm_telephone"].dropna().astype(str)
        rep = tel[tel.duplicated(keep=False)].nunique()
        if rep:
            alertes.append(f"{rep} numéros de téléphone partagés par plusieurs "
                           "ménages — vérifier avant tout transfert monétaire")

    if "code_enqueteur" in df_menages and "debut" in df_menages:
        d = df_menages.copy()
        d["debut_dt"] = pd.to_datetime(d["debut"], errors="coerce", utc=True)
        d["fin_dt"] = pd.to_datetime(d.get("fin"), errors="coerce", utc=True)
        d["duree_min"] = (d["fin_dt"] - d["debut_dt"]).dt.total_seconds() / 60
        rapides = d[d["duree_min"] < 10]
        if len(rapides):
            par_agent = rapides["code_enqueteur"].value_counts().head(5)
            alertes.append("Entretiens de moins de 10 minutes : "
                           + ", ".join(f"{a} ({n})" for a, n in par_agent.items()))

    if "nb_mas" in df_menages:
        mas = pd.to_numeric(df_menages["nb_mas"], errors="coerce").fillna(0)
        if mas.sum():
            alertes.append(f"{int(mas.sum())} cas de MAS détectés — vérifier "
                           "que les fiches de référencement ont été transmises")
    return alertes


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sortie", default="exports", help="dossier de sortie")
    p.add_argument("--depuis", help="date ISO, ex. 2026-08-01")
    args = p.parse_args()

    cfg = config()
    dossier = RACINE / args.sortie
    dossier.mkdir(parents=True, exist_ok=True)
    horodatage = datetime.now().strftime("%Y%m%d_%H%M")

    print(f"Extraction depuis {cfg['serveur']} …")
    soumissions = recuperer(cfg, args.depuis)
    if not soumissions:
        print("Aucune soumission.")
        return

    df_menages, df_membres = aplatir(soumissions)
    print(f"{len(df_menages)} ménages, {len(df_membres)} membres")

    df_menages.to_csv(dossier / f"menages_{horodatage}.csv", index=False)
    df_membres.to_csv(dossier / f"membres_{horodatage}.csv", index=False)

    with sqlite3.connect(dossier / "rsu.sqlite") as conn:
        df_menages.to_sql("menages", conn, if_exists="replace", index=False)
        df_membres.to_sql("membres", conn, if_exists="replace", index=False)
    print(f"Base SQLite : {dossier / 'rsu.sqlite'}")

    alertes = controles_qualite(df_menages, df_membres)
    print("\n--- Contrôles qualité ---")
    for a in alertes:
        print(f"  ⚠️  {a}")
    if not alertes:
        print("  Aucune anomalie détectée.")


if __name__ == "__main__":
    main()
