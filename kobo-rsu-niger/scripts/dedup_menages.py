#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Détection des doublons de ménages dans les données RSU.

Le problème n'est pas la duplication technique (KoBo gère les identifiants de
soumission) mais la duplication **d'identité** : un même ménage enrôlé deux
fois, par deux agents, à deux dates, sous deux orthographes.

Sources d'erreur propres au contexte nigérien, traitées ici :

  - variantes d'un même prénom selon la langue de transcription
    (Mohamed / Mohammed / Mahamadou / Mahaman / Ahmadou) ;
  - apostrophe et particules : N'Diaye, Ag Mohamed, Ould Ahmed, Alhassane /
    El Hassane ;
  - consonnes géminées instables : Abdoullaye / Abdoulaye, Issoufou / Isoufou ;
  - accents perdus ou corrompus selon l'encodage du poste de saisie ;
  - âge déclaré par estimation, donc mobile de ±3 ans d'une visite à l'autre ;
  - polygamie : deux épouses d'un même chef peuvent déclarer deux ménages
    distincts — ce qui est parfois légitime, parfois non. Le script signale,
    il ne tranche pas.

Stratégie : normalisation → blocage (commune + initiale phonétique du nom +
sexe) → comparaison par paires → score pondéré → liste de suspects à arbitrer
manuellement. Aucune fusion automatique : en protection sociale, une fusion
erronée exclut un ayant droit.

Usage :
    python scripts/dedup_menages.py exports/menages_20260804_1200.csv
    python scripts/dedup_menages.py --demo     # jeu d'essai intégré
"""

import argparse
import sys
import unicodedata
from difflib import SequenceMatcher
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent

# Variantes de transcription les plus fréquentes au Niger : chaque forme est
# ramenée à une racine unique. Liste à enrichir au fil des campagnes.
RACINES = {
    "mohamed": ["mohammed", "mouhamed", "mahamadou", "mahamane", "mahaman",
                "muhamad", "mohamad", "hamadou", "amadou", "ahmadou"],
    "abdou": ["abdoul", "abdul", "abdoulaye", "abdoullaye", "abdulai",
              "abdoulahi", "abdulahi"],
    "ibrahim": ["ibrahima", "brahim", "ibrahin", "boubacar_ibrahim"],
    "issoufou": ["isoufou", "yousouf", "youssouf", "yusuf", "issouf"],
    "aissa": ["aicha", "aichatou", "aissatou", "aisha", "haoua"],
    "fatima": ["fati", "fatouma", "fatoumata", "fatimata", "fadima"],
    "hassane": ["hassan", "alhassane", "elhassane", "hassana", "assane"],
    "souley": ["souleymane", "soulemane", "sulaiman", "solimane"],
    "oumarou": ["oumar", "omar", "umaru", "oumaru"],
    "salifou": ["salif", "salifu", "saliou"],
    "zeinabou": ["zeinab", "zenabou", "zainab"],
    "moussa": ["mousa", "musa"],
}
VARIANTE_VERS_RACINE = {v: r for r, lst in RACINES.items() for v in lst}
VARIANTE_VERS_RACINE.update({r: r for r in RACINES})

PARTICULES = {"ag", "ould", "el", "al", "ben", "bin", "dan", "mai", "na"}


# --------------------------------------------------------------------------
# Normalisation
# --------------------------------------------------------------------------

def sans_accent(texte):
    t = unicodedata.normalize("NFD", str(texte))
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def normaliser(nom):
    """Chaîne comparable : sans accent, sans particule, variantes unifiées."""
    if pd.isna(nom):
        return ""
    t = sans_accent(nom).lower()
    for c in "'’`-.":
        t = t.replace(c, " ")
    jetons = [j for j in t.split() if j and j not in PARTICULES]
    sortie = []
    for j in jetons:
        # consonnes géminées : abdoullaye -> abdoulaye
        degemine = "".join(
            c for i, c in enumerate(j)
            if i == 0 or c != j[i - 1] or c in "aeiou"
        )
        sortie.append(VARIANTE_VERS_RACINE.get(degemine, degemine))
    return " ".join(sorted(sortie))


def code_phonetique(nom):
    """Clé de blocage grossière : première consonne + squelette consonantique."""
    t = normaliser(nom).replace(" ", "")
    if not t:
        return "___"
    consonnes = [c for c in t if c not in "aeiouy"]
    # sons proches fréquemment confondus à l'oral comme à l'écrit
    table = str.maketrans({"b": "p", "d": "t", "g": "k", "z": "s",
                           "v": "f", "j": "s", "q": "k", "c": "k"})
    consonnes = "".join(consonnes).translate(table)
    return (t[0] + consonnes[:3]).ljust(4, "_")


# --------------------------------------------------------------------------
# Comparaison
# --------------------------------------------------------------------------

def similarite(a, b):
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def distance_km(lat1, lon1, lat2, lon2):
    try:
        lat1, lon1, lat2, lon2 = map(float, (lat1, lon1, lat2, lon2))
    except (TypeError, ValueError):
        return None
    r = 6371.0
    dlat, dlon = radians(lat2 - lat1), radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return 2 * r * asin(sqrt(a))


def scorer(a, b):
    """Score 0-100 et motifs. Pondérations documentées dans docs/scoring.md."""
    score, motifs = 0, []

    s_nom = similarite(a["_nom_norm"], b["_nom_norm"])
    s_pre = similarite(a["_prenom_norm"], b["_prenom_norm"])
    score += 30 * s_nom + 25 * s_pre
    if s_nom > 0.85 and s_pre > 0.85:
        motifs.append("nom et prénom quasi identiques")
    elif s_nom > 0.85:
        motifs.append("nom identique, prénom divergent")

    if a["_tel"] and a["_tel"] == b["_tel"]:
        score += 20
        motifs.append("même numéro de téléphone")

    if a["_piece"] and a["_piece"] == b["_piece"]:
        score += 20
        motifs.append("même numéro de pièce d'identité")

    ecart = abs(a["_age"] - b["_age"]) if a["_age"] and b["_age"] else None
    if ecart is not None:
        if ecart <= 1:
            score += 10
        elif ecart <= 3:
            score += 6
            motifs.append(f"écart d'âge de {ecart} ans — cohérent avec un âge estimé")
        elif ecart > 8:
            score -= 12
            motifs.append(f"écart d'âge de {ecart} ans")

    d = distance_km(a["_lat"], a["_lon"], b["_lat"], b["_lon"])
    if d is not None:
        if d < 0.15:
            score += 12
            motifs.append("concessions distantes de moins de 150 m")
        elif d > 15:
            score -= 15
            motifs.append(f"concessions distantes de {d:.0f} km")

    if a.get("_village") and a["_village"] == b["_village"]:
        score += 5

    if a["_sexe"] != b["_sexe"]:
        score -= 25
        motifs.append("sexe différent")

    return max(0, min(100, round(score))), motifs


def preparer(df):
    d = df.copy()
    d["_nom_norm"] = d.get("cm_nom", "").map(normaliser)
    d["_prenom_norm"] = d.get("cm_prenom", "").map(normaliser)
    d["_bloc"] = d.get("commune", "").astype(str) + "|" \
        + d["_nom_norm"].map(code_phonetique) + "|" \
        + d.get("cm_sexe", "").astype(str)
    d["_tel"] = d.get("cm_telephone", "").astype(str).str.replace(
        r"\D", "", regex=True).replace("nan", "")
    d["_piece"] = d.get("cm_num_piece", "").astype(str).str.upper().str.replace(
        r"[^A-Z0-9]", "", regex=True).replace("NAN", "")
    d["_age"] = pd.to_numeric(d.get("cm_age_calc"), errors="coerce").fillna(0)
    d["_sexe"] = d.get("cm_sexe", "").astype(str)
    d["_village"] = d.get("village", "").astype(str).map(normaliser)
    if "gps" in d:
        coords = d["gps"].astype(str).str.split(" ", expand=True)
        d["_lat"] = pd.to_numeric(coords.get(0), errors="coerce")
        d["_lon"] = pd.to_numeric(coords.get(1), errors="coerce")
    else:
        d["_lat"] = d["_lon"] = None
    return d


def detecter(df, seuil=55):
    d = preparer(df)
    paires = []
    for bloc, groupe in d.groupby("_bloc"):
        if len(groupe) < 2:
            continue
        enrs = groupe.to_dict("records")
        for i in range(len(enrs)):
            for j in range(i + 1, len(enrs)):
                score, motifs = scorer(enrs[i], enrs[j])
                if score >= seuil:
                    paires.append({
                        "score": score,
                        "id_a": enrs[i].get("_id", i),
                        "id_b": enrs[j].get("_id", j),
                        "nom_a": f"{enrs[i].get('cm_nom','')} {enrs[i].get('cm_prenom','')}".strip(),
                        "nom_b": f"{enrs[j].get('cm_nom','')} {enrs[j].get('cm_prenom','')}".strip(),
                        "commune": enrs[i].get("commune", ""),
                        "village_a": enrs[i].get("village", ""),
                        "village_b": enrs[j].get("village", ""),
                        "agent_a": enrs[i].get("code_enqueteur", ""),
                        "agent_b": enrs[j].get("code_enqueteur", ""),
                        "motifs": " ; ".join(motifs),
                        "bloc": bloc,
                    })
    return pd.DataFrame(paires).sort_values("score", ascending=False) \
        if paires else pd.DataFrame()


# --------------------------------------------------------------------------
# Jeu d'essai
# --------------------------------------------------------------------------

def jeu_demo():
    return pd.DataFrame([
        # doublon franc : même ménage, deux orthographes, deux agents
        {"_id": 1, "cm_nom": "ABDOULLAYE", "cm_prenom": "Mahamadou",
         "cm_sexe": "M", "cm_age_calc": 47, "cm_telephone": "96123456",
         "cm_num_piece": "NE-2019-4471", "commune": "NE006_09_01",
         "village": "Karma", "gps": "13.6512 1.9284 210 5",
         "code_enqueteur": "ENQ-014"},
        {"_id": 2, "cm_nom": "Abdoulaye", "cm_prenom": "Mohamed",
         "cm_sexe": "M", "cm_age_calc": 49, "cm_telephone": "96123456",
         "cm_num_piece": "NE20194471", "commune": "NE006_09_01",
         "village": "KARMA", "gps": "13.6513 1.9285 208 4",
         "code_enqueteur": "ENQ-021"},
        # même patronyme, ménages réellement distincts (frères)
        {"_id": 3, "cm_nom": "Abdoulaye", "cm_prenom": "Issoufou",
         "cm_sexe": "M", "cm_age_calc": 31, "cm_telephone": "90887766",
         "cm_num_piece": "NE-2021-8890", "commune": "NE006_09_01",
         "village": "Karma", "gps": "13.6702 1.9401 205 6",
         "code_enqueteur": "ENQ-014"},
        # ménage polygame : deux épouses déclarées séparément
        {"_id": 4, "cm_nom": "Illa", "cm_prenom": "Fatouma", "cm_sexe": "F",
         "cm_age_calc": 34, "cm_telephone": "89445566", "cm_num_piece": "",
         "commune": "NE004_08_01", "village": "Guidan Ider",
         "gps": "13.4901 7.1122 380 8", "code_enqueteur": "ENQ-007"},
        {"_id": 5, "cm_nom": "ILLA", "cm_prenom": "Fatimata", "cm_sexe": "F",
         "cm_age_calc": 36, "cm_telephone": "89445566", "cm_num_piece": "",
         "commune": "NE004_08_01", "village": "Guidan Ider",
         "gps": "13.4902 7.1123 379 7", "code_enqueteur": "ENQ-009"},
        # homonyme lointain : même nom, autre commune
        {"_id": 6, "cm_nom": "Abdoulaye", "cm_prenom": "Mahamane",
         "cm_sexe": "M", "cm_age_calc": 45, "cm_telephone": "94112233",
         "cm_num_piece": "NE-2018-1102", "commune": "NE007_08_01",
         "village": "Dan Barto", "gps": "13.0055 8.9987 450 9",
         "code_enqueteur": "ENQ-032"},
    ])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("fichier", nargs="?", help="CSV produit par kobo_export.py")
    p.add_argument("--demo", action="store_true", help="utiliser le jeu d'essai")
    p.add_argument("--seuil", type=int, default=55, help="score minimal (défaut 55)")
    p.add_argument("--sortie", default="exports/suspects_doublons.csv")
    args = p.parse_args()

    if args.demo:
        df = jeu_demo()
        print("Jeu d'essai : 6 ménages fictifs.\n")
    elif args.fichier:
        df = pd.read_csv(args.fichier, dtype=str)
    else:
        sys.exit("Indiquer un fichier CSV, ou utiliser --demo.")

    suspects = detecter(df, args.seuil)
    if suspects.empty:
        print("Aucune paire suspecte au-dessus du seuil.")
        return

    print(f"{len(suspects)} paire(s) à arbitrer :\n")
    for _, r in suspects.iterrows():
        print(f"  [{r['score']:>3}] {r['nom_a']}  ↔  {r['nom_b']}")
        print(f"        {r['village_a']} / {r['village_b']} — "
              f"agents {r['agent_a']} et {r['agent_b']}")
        print(f"        {r['motifs']}\n")

    chemin = RACINE / args.sortie
    chemin.parent.mkdir(parents=True, exist_ok=True)
    suspects.to_csv(chemin, index=False)
    print(f"Liste écrite dans {chemin}")
    print("Arbitrage manuel obligatoire : aucune fusion automatique.")


if __name__ == "__main__":
    main()
