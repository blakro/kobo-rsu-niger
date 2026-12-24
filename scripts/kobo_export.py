#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Extraction des soumissions KoBoToolbox (API v2) vers CSV et SQLite.

API v2 : GET https://[serveur]/api/v2/assets/{uid}/data/
En-tête : Authorization: Token <jeton>
Les réponses sont paginées, 1 000 soumissions au plus par page : suivre le
champ `next` tant qu'il n'est pas nul. (L'API v1, encore présente dans beaucoup
de scripts en circulation, a été supprimée en juin 2026.)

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

Fichiers produits dans le dossier de sortie, exclu du suivi Git parce qu'il
contient des données personnelles :
    menages_AAAAMMJJ_HHMM.csv     une ligne par ménage
    membres_AAAAMMJJ_HHMM.csv     une ligne par membre
    rsu_dedup_AAAAMMJJ_HHMM.csv   format de la commande importer_kobo du dépôt
                                  rsu-dedup-django
    rsu.sqlite                    tables menages et membres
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
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

RACINE = Path(__file__).resolve().parent.parent
GROUPE_REPEAT = "membres"
DUREE_MIN_ENTRETIEN = 10  # minutes ; en dessous, l'entretien est signalé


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


def nouvelle_session():
    """Session HTTP qui réessaie seule après une coupure ou une erreur du serveur."""
    reessais = Retry(total=5, backoff_factor=1, allowed_methods=["GET"],
                     status_forcelist=[429, 500, 502, 503, 504],
                     raise_on_status=False)
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=reessais))
    return session


def recuperer(cfg, depuis=None, taille_page=1000, session=None):
    """Parcourt la pagination de l'API v2 et renvoie la liste des soumissions."""
    session = session or nouvelle_session()
    url = f"{cfg['serveur']}/api/v2/assets/{cfg['uid']}/data/"
    entetes = {"Authorization": f"Token {cfg['token']}"}
    params = {"limit": taille_page, "format": "json"}
    if depuis:
        params["query"] = json.dumps({"_submission_time": {"$gte": depuis}})

    soumissions, page = [], 1
    while url:
        r = session.get(url, headers=entetes, params=params, timeout=120)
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


def nombres(df, colonne):
    """Colonne convertie en nombres : l'API renvoie toutes les réponses en texte."""
    if colonne not in df:
        return pd.Series(float("nan"), index=df.index)
    return pd.to_numeric(df[colonne], errors="coerce")


def controles_qualite(df_menages, df_membres):
    """Contrôles minimaux avant toute exploitation — à lancer chaque jour."""
    if df_menages.empty:
        return ["Aucune soumission extraite."]
    alertes = []

    # Un refus de consentement est une fiche vide et très courte : normal.
    if "consentement" in df_menages:
        df_menages = df_menages[df_menages["consentement"].astype(str) == "1"]

    if "cle_menage" in df_menages:
        doublons = int(df_menages["cle_menage"].dropna()
                       .duplicated(keep=False).sum())
        if doublons:
            alertes.append(f"{doublons} soumissions partagent une clé ménage "
                           "identique — lancer dedup_menages.py")

    if "taille_menage" in df_menages:
        declare = nombres(df_menages, "taille_menage")
        saisi = df_membres.groupby("_parent_index").size() \
            if not df_membres.empty else pd.Series(dtype=int)
        ecarts = declare - df_menages["_id"].map(saisi).fillna(0)
        n = int((ecarts.abs() > 0).sum())
        if n:
            alertes.append(f"{n} ménages où la taille déclarée diffère du "
                           "nombre de membres saisis")

    if "cm_telephone" in df_menages:
        tel = df_menages["cm_telephone"].dropna().astype(str)
        rep = tel[tel.duplicated(keep=False)].nunique()
        if rep:
            alertes.append(f"{rep} numéros de téléphone partagés par plusieurs "
                           "ménages — vérifier avant tout transfert monétaire")

    if {"code_enqueteur", "debut", "fin"} <= set(df_menages):
        debut = pd.to_datetime(df_menages["debut"], errors="coerce", utc=True,
                               format="ISO8601")
        fin = pd.to_datetime(df_menages["fin"], errors="coerce", utc=True,
                             format="ISO8601")
        minutes = (fin - debut).dt.total_seconds() / 60
        rapides = df_menages[minutes < DUREE_MIN_ENTRETIEN]
        if len(rapides):
            par_agent = rapides["code_enqueteur"].value_counts().head(5)
            alertes.append(f"Entretiens de moins de {DUREE_MIN_ENTRETIEN} minutes : "
                           + ", ".join(f"{a} ({n})" for a, n in par_agent.items()))

    mas = int(nombres(df_menages, "nb_mas").sum())
    if mas:
        alertes.append(f"{mas} cas de MAS détectés — vérifier que les fiches de "
                       "référencement ont été transmises")
    return alertes


# Colonnes attendues par la commande importer_kobo du dépôt rsu-dedup-django,
# avec la question correspondante du formulaire.
CHAMPS_MENAGE = {
    "submission_id": "_id", "cle_menage": "cle_menage", "nom_chef": "cm_nom",
    "prenom_chef": "cm_prenom", "surnom": "cm_surnom", "sexe": "cm_sexe",
    "age": "cm_age_calc", "situation_matrimoniale": "cm_matrimonial",
    "nb_epouses": "cm_nb_epouses", "type_piece": "cm_piece",
    "num_piece": "cm_num_piece", "telephone": "cm_telephone",
    "telephone_alt": "cm_telephone_alt", "commune_code": "commune",
    "village": "village", "taille_declaree": "taille_menage",
    "statut_residence": "statut_residence",
    "score_vulnerabilite": "score_vulnerabilite",
    "code_enqueteur": "code_enqueteur",
}
CHAMPS_MEMBRE = {
    "nom_complet": "m_nom_complet", "lien_parente": "m_lien", "sexe": "m_sexe",
    "age": "m_age", "scolarise": "m_scolarise", "handicap": "m_a_handicap",
    "perimetre_brachial": "m_pb", "oedemes": "m_oedemes", "mas": "m_mas",
}


def vers_rsu_dedup(df_menages, df_membres):
    """Une ligne par ménage consentant, membres en colonnes membre_1_*, membre_2_*…"""
    par_menage = {}
    for m in df_membres.to_dict("records"):
        par_menage.setdefault(m["_parent_index"], []).append(m)

    def texte(valeur):
        return "" if pd.isna(valeur) else str(valeur)

    lignes = []
    for menage in df_menages.to_dict("records"):
        if texte(menage.get("consentement")) != "1":
            continue
        ligne = {champ: texte(menage.get(question))
                 for champ, question in CHAMPS_MENAGE.items()}
        # le GPS arrive en une chaîne « latitude longitude altitude précision »
        latitude, longitude = (texte(menage.get("gps")).split() + ["", ""])[:2]
        ligne["latitude"], ligne["longitude"] = latitude, longitude
        # l'heure de soumission de KoBo est en temps universel, sans le préciser
        envoi = texte(menage.get("_submission_time"))
        ligne["date_soumission"] = f"{envoi}+00:00" if envoi else ""
        for i, membre in enumerate(par_menage.get(menage["_id"], []), start=1):
            for champ, question in CHAMPS_MEMBRE.items():
                ligne[f"membre_{i}_{champ}"] = texte(membre.get(question))
        lignes.append(ligne)
    return pd.DataFrame(lignes)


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
    vers_rsu_dedup(df_menages, df_membres).to_csv(
        dossier / f"rsu_dedup_{horodatage}.csv", index=False)

    with sqlite3.connect(dossier / "rsu.sqlite") as conn:
        df_menages.to_sql("menages", conn, if_exists="replace", index=False)
        if not df_membres.empty:  # aucun membre si toutes les fiches sont des refus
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
