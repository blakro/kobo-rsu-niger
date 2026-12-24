#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Génère le XLSForm d'enrôlement ménage RSU / Niger.

Sortie : form/rsu_menage_niger.xlsx  (feuilles survey, choices, settings)

Le référentiel administratif (régions / départements) est écrit dans la feuille
`choices`. Les 266 communes sont servies par un fichier média externe
(data/communes.csv) via select_one_from_file — voir scripts/build_communes.py.
"""

from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "form" / "rsu_menage_niger.xlsx"

LG = "Français (fr)"  # langue unique de cette version — cf. README, section Traduction

COLS_SURVEY = [
    "type", "name", f"label::{LG}", f"hint::{LG}", "required",
    f"required_message::{LG}", "relevant", "constraint",
    f"constraint_message::{LG}", "appearance", "calculation",
    "choice_filter", "repeat_count", "default", "read_only",
]

COLS_CHOICES = ["list_name", "name", f"label::{LG}", "region", "departement"]


def q(type_, name, label, hint="", required="", req_msg="", relevant="",
      constraint="", cons_msg="", appearance="", calculation="",
      choice_filter="", repeat_count="", default="", read_only=""):
    return dict(zip(COLS_SURVEY, [type_, name, label, hint, required, req_msg,
                                  relevant, constraint, cons_msg, appearance,
                                  calculation, choice_filter, repeat_count,
                                  default, read_only]))


# ---------------------------------------------------------------------------
# 1. RÉFÉRENTIEL ADMINISTRATIF
#    8 régions, 63 départements (découpage issu de la loi de 2011).
#    À revalider contre le référentiel officiel INS avant tout usage réel.
# ---------------------------------------------------------------------------

REGIONS = [
    ("NE001", "Agadez"), ("NE002", "Diffa"), ("NE003", "Dosso"),
    ("NE004", "Maradi"), ("NE005", "Tahoua"), ("NE006", "Tillabéri"),
    ("NE007", "Zinder"), ("NE008", "Niamey"),
]

DEPARTEMENTS = {
    "NE001": ["Agadez", "Aderbissinat", "Arlit", "Bilma", "Iférouane",
              "Ingall", "Tchirozérine"],
    "NE002": ["Diffa", "Bosso", "Goudoumaria", "Maïné-Soroa", "N'Guigmi",
              "N'Gourti"],
    "NE003": ["Dosso", "Boboye", "Dioundiou", "Dogondoutchi", "Falmey",
              "Gaya", "Loga", "Tibiri"],
    "NE004": ["Maradi", "Aguié", "Bermo", "Dakoro", "Gazaoua",
              "Guidan Roumdji", "Madarounfa", "Mayahi", "Tessaoua"],
    "NE005": ["Tahoua", "Abalak", "Bagaroua", "Birni N'Konni", "Bouza",
              "Illéla", "Keita", "Madaoua", "Malbaza", "Tassara",
              "Tchintabaraden", "Tillia"],
    "NE006": ["Tillabéri", "Abala", "Ayérou", "Balleyara", "Banibangou",
              "Bankilaré", "Filingué", "Gothèye", "Kollo", "Ouallam",
              "Say", "Téra", "Torodi"],
    "NE007": ["Zinder", "Belbedji", "Damagaram Takaya", "Dungass", "Gouré",
              "Kantché", "Magaria", "Mirriah", "Takeita", "Tanout", "Tesker"],
    "NE008": ["Niamey I", "Niamey II", "Niamey III", "Niamey IV", "Niamey V"],
}


def code_dep(code_region, index):
    return f"{code_region}_{index:02d}"


# ---------------------------------------------------------------------------
# 2. LISTES DE CHOIX
# ---------------------------------------------------------------------------

CHOIX = {
    "oui_non": [("1", "Oui"), ("0", "Non")],
    "oui_non_nsp": [("1", "Oui"), ("0", "Non"), ("98", "Ne sait pas"),
                    ("99", "Refus de répondre")],
    "sexe": [("M", "Masculin"), ("F", "Féminin")],
    "milieu": [("urbain", "Urbain"), ("rural", "Rural"),
               ("periurbain", "Périurbain")],
    "piece": [
        ("cni", "Carte nationale d'identité"),
        ("acte_naissance", "Acte / extrait de naissance"),
        ("passeport", "Passeport"),
        ("carte_electeur", "Carte d'électeur"),
        ("carte_refugie", "Carte de réfugié / attestation HCR"),
        ("attestation_pdi", "Attestation de déplacé interne"),
        ("aucune", "Aucune pièce"),
    ],
    "operateur": [
        ("airtel", "Airtel"), ("zamani", "Zamani Telecom"),
        ("moov", "Moov Africa"), ("niger_telecoms", "Niger Telecoms"),
        ("aucun", "Pas de téléphone"),
    ],
    "situation_matrimoniale": [
        ("celibataire", "Célibataire"),
        ("marie_monogame", "Marié(e) — monogamie"),
        ("marie_polygame", "Marié(e) — polygamie"),
        ("divorce", "Divorcé(e) / séparé(e)"),
        ("veuf", "Veuf / veuve"),
    ],
    "lien_parente": [
        ("cm", "Chef de ménage"),
        ("epoux", "Époux / épouse"),
        ("enfant", "Fils / fille"),
        ("petit_enfant", "Petit-fils / petite-fille"),
        ("parent", "Père / mère"),
        ("frere_soeur", "Frère / sœur"),
        ("neveu", "Neveu / nièce"),
        ("autre_parent", "Autre parent"),
        ("confie", "Enfant confié"),
        ("sans_lien", "Sans lien de parenté"),
    ],
    "instruction": [
        ("aucune", "Aucune"),
        ("coranique", "École coranique / medersa"),
        ("alpha", "Alphabétisé en langue nationale"),
        ("primaire", "Primaire"),
        ("secondaire1", "Secondaire 1er cycle"),
        ("secondaire2", "Secondaire 2nd cycle"),
        ("superieur", "Supérieur"),
    ],
    "activite": [
        ("agriculture", "Agriculture pluviale"),
        ("maraichage", "Cultures irriguées / maraîchage"),
        ("elevage", "Élevage / transhumance"),
        ("commerce", "Petit commerce"),
        ("artisanat", "Artisanat"),
        ("journalier", "Main-d'œuvre journalière"),
        ("salarie_prive", "Salarié du privé"),
        ("fonctionnaire", "Agent de l'État"),
        ("exode", "En exode / migration de travail"),
        ("eleve", "Élève / étudiant"),
        ("sans_activite", "Sans activité"),
    ],
    "handicap": [
        ("aucun", "Aucune difficulté"),
        ("vue", "Vue"), ("audition", "Audition"),
        ("mobilite", "Mobilité"), ("cognition", "Mémoire / concentration"),
        ("soins", "Soins personnels"), ("communication", "Communication"),
    ],
    "statut_residence": [
        ("residant", "Résidant non déplacé"),
        ("pdi", "Personne déplacée interne (PDI)"),
        ("refugie", "Réfugié"),
        ("retourne", "Retourné"),
        ("hote", "Ménage hôte de déplacés"),
    ],
    "cause_deplacement": [
        ("insecurite", "Insécurité / conflit armé"),
        ("inondation", "Inondation"),
        ("secheresse", "Sécheresse / perte de moyens d'existence"),
        ("conflit_foncier", "Conflit foncier ou intercommunautaire"),
        ("autre", "Autre"),
    ],
    "statut_occupation": [
        ("proprietaire", "Propriétaire"),
        ("locataire", "Locataire"),
        ("heberge", "Hébergé à titre gratuit"),
        ("site", "Site de déplacés / abri d'urgence"),
    ],
    "mur": [
        ("banco", "Banco / terre"),
        ("banco_ciment", "Banco amélioré (crépi ciment)"),
        ("ciment", "Ciment / parpaing"),
        ("paille", "Paille / secko / nattes"),
        ("bache", "Bâche / matériaux de récupération"),
    ],
    "toit": [
        ("paille", "Paille / chaume"),
        ("banco", "Terrasse en banco"),
        ("tole", "Tôle"),
        ("beton", "Béton / dalle"),
        ("bache", "Bâche plastique"),
    ],
    "eclairage": [
        ("nigelec", "Électricité NIGELEC"),
        ("solaire", "Kit solaire / lampe solaire"),
        ("groupe", "Groupe électrogène"),
        ("torche", "Torche à pile"),
        ("petrole", "Lampe à pétrole"),
        ("bois", "Feu de bois"),
        ("aucun", "Aucun éclairage"),
    ],
    "eau": [
        ("robinet_log", "Robinet dans le logement / la concession"),
        ("borne_fontaine", "Borne fontaine"),
        ("forage", "Forage / pompe à motricité humaine"),
        ("puits_protege", "Puits protégé"),
        ("puits_non_protege", "Puits non protégé"),
        ("mare_fleuve", "Mare / fleuve / koris"),
        ("revendeur", "Revendeur / charretier"),
    ],
    "latrine": [
        ("latrine_amelioree", "Latrine améliorée (VIP / dalle lavable)"),
        ("latrine_trad", "Latrine traditionnelle"),
        ("partagee", "Latrine partagée entre plusieurs ménages"),
        ("nature", "Défécation à l'air libre"),
    ],
    "cuisson": [
        ("bois", "Bois de chauffe"),
        ("charbon", "Charbon de bois"),
        ("gaz", "Gaz butane"),
        ("bouse", "Bouse / résidus de récolte"),
    ],
    "biens": [
        ("radio", "Radio"), ("tv", "Téléviseur"),
        ("telephone_simple", "Téléphone simple"),
        ("smartphone", "Smartphone"),
        ("refrigerateur", "Réfrigérateur"),
        ("velo", "Vélo"), ("moto", "Motocyclette"),
        ("charrette", "Charrette"), ("charrue", "Charrue / matériel attelé"),
        ("motopompe", "Motopompe"), ("voiture", "Voiture"),
        ("panneau_solaire", "Panneau solaire"),
        ("aucun", "Aucun de ces biens"),
    ],
    "duree_stock": [
        ("aucun", "Aucun stock"),
        ("moins_1", "Moins d'un mois"),
        ("1_3", "1 à 3 mois"),
        ("3_6", "3 à 6 mois"),
        ("plus_6", "Plus de 6 mois"),
    ],
    "source_revenu": [
        ("vente_recolte", "Vente de la récolte"),
        ("vente_betail", "Vente de bétail"),
        ("journalier", "Travail journalier"),
        ("petit_commerce", "Petit commerce"),
        ("transfert_exode", "Transferts de l'exode / diaspora"),
        ("salaire", "Salaire"),
        ("aide", "Aide humanitaire / transferts sociaux"),
        ("mendicite", "Mendicité / dons"),
    ],
    "strategie_survie": [
        ("aliments_moins_chers", "Consommer des aliments moins chers"),
        ("emprunt_nourriture", "Emprunter de la nourriture"),
        ("reduire_portions", "Réduire la taille des portions"),
        ("reduire_repas", "Réduire le nombre de repas"),
        ("adulte_prive", "Adulte se prive au profit des enfants"),
        ("vente_actif", "Vendre un actif productif"),
        ("descolarisation", "Retirer un enfant de l'école"),
        ("aucune", "Aucune stratégie appliquée"),
    ],
    "besoin": [
        ("nourriture", "Nourriture"), ("cash", "Argent / cash"),
        ("abri", "Abri / matériel d'abri"),
        ("eau", "Eau potable"), ("sante", "Santé"),
        ("education", "Éducation"), ("intrants", "Intrants agricoles"),
        ("betail", "Appui à l'élevage"), ("papiers", "Documents d'état civil"),
        ("protection", "Protection"),
    ],
}


def lignes_choices():
    lignes = []
    for lst, items in CHOIX.items():
        for name, label in items:
            lignes.append([lst, name, label, "", ""])
    for code_r, nom_r in REGIONS:
        lignes.append(["region", code_r, nom_r, "", ""])
    for code_r, _ in REGIONS:
        for i, nom_d in enumerate(DEPARTEMENTS[code_r], start=1):
            lignes.append(["departement", code_dep(code_r, i), nom_d, code_r, ""])
    return lignes


# ---------------------------------------------------------------------------
# 3. QUESTIONNAIRE
# ---------------------------------------------------------------------------

def lignes_survey():
    s = []

    # --- métadonnées ------------------------------------------------------
    s += [
        q("start", "debut", ""),
        q("end", "fin", ""),
        q("today", "date_jour", ""),
        q("deviceid", "id_appareil", ""),
        q("username", "utilisateur", ""),
    ]

    # --- section 0 : consentement ----------------------------------------
    s.append(q("begin_group", "s0_consentement", "0. Identification de l'entretien",
               appearance="field-list"))
    s += [
        q("text", "code_enqueteur", "Code de l'agent enquêteur",
          hint="Format ENQ-000, tel que remis lors de la formation",
          required="yes", constraint="regex(., '^ENQ-[0-9]{3}$')",
          cons_msg="Code attendu au format ENQ-000."),
        q("note", "note_consentement",
          "Lire au répondant : « Cet entretien s'inscrit dans le recensement des "
          "ménages du Registre Social Unifié. Vos réponses servent à déterminer "
          "l'éligibilité aux programmes de protection sociale. Elles restent "
          "confidentielles et ne sont partagées qu'avec les institutions "
          "habilitées. Vous pouvez refuser de répondre ou interrompre à tout "
          "moment, sans conséquence sur vos droits. »"),
        q("select_one oui_non", "consentement",
          "Le répondant donne-t-il son consentement éclairé ?", required="yes"),
        q("note", "note_fin_refus",
          "⛔ Enquête close. Remercier le répondant et enregistrer le formulaire.",
          relevant="${consentement} = '0'"),
        q("select_one milieu", "milieu", "Milieu de résidence",
          required="yes", relevant="${consentement} = '1'"),
    ]
    s.append(q("end_group", "s0_fin", ""))

    # tout le reste est conditionné au consentement
    rel = "${consentement} = '1'"

    # --- section 1 : localisation ----------------------------------------
    s.append(q("begin_group", "s1_localisation", "1. Localisation", relevant=rel))
    s += [
        q("select_one region", "region", "Région", required="yes",
          appearance="minimal"),
        q("select_one departement", "departement", "Département", required="yes",
          appearance="minimal", choice_filter="region=${region}"),
        q("select_one_from_file communes.csv", "commune", "Commune",
          required="yes", appearance="minimal",
          choice_filter="departement=${departement}",
          hint="Liste chargée depuis le référentiel des 266 communes"),
        q("text", "village", "Village / quartier administratif", required="yes"),
        q("text", "grappe", "Code grappe / zone de dénombrement",
          hint="Reporter le code figurant sur la fiche de zone"),
        q("geopoint", "gps", "Position GPS de la concession",
          required="yes",
          hint="Se placer devant l'entrée principale, attendre une précision "
               "inférieure à 10 m"),
    ]
    s.append(q("end_group", "s1_fin", ""))

    # --- section 2 : chef de ménage --------------------------------------
    s.append(q("begin_group", "s2_chef", "2. Chef de ménage", relevant=rel))
    s += [
        q("text", "cm_nom", "Nom de famille", required="yes",
          hint="En majuscules, orthographe de la pièce d'identité si elle existe"),
        q("text", "cm_prenom", "Prénom(s)", required="yes"),
        q("text", "cm_surnom", "Surnom / nom d'usage au village",
          hint="Champ décisif pour retrouver le ménage lors des visites de suivi"),
        q("select_one sexe", "cm_sexe", "Sexe", required="yes"),
        q("select_one oui_non", "cm_date_connue",
          "La date de naissance exacte est-elle connue ?", required="yes"),
        q("date", "cm_date_naissance", "Date de naissance",
          relevant="${cm_date_connue} = '1'", required="yes",
          constraint=".  <= today() and . >= date('1900-01-01')",
          cons_msg="Date invalide : elle ne peut être postérieure à aujourd'hui."),
        q("integer", "cm_age", "Âge déclaré (années révolues)",
          relevant="${cm_date_connue} = '0'", required="yes",
          constraint=". >= 12 and . <= 120",
          cons_msg="Âge attendu entre 12 et 120 ans pour un chef de ménage."),
        q("calculate", "cm_age_calc", "",
          calculation="if(${cm_date_connue} = '1', "
                      "int((today() - ${cm_date_naissance}) div 365.25), "
                      "${cm_age})"),
        q("select_one situation_matrimoniale", "cm_matrimonial",
          "Situation matrimoniale", required="yes"),
        q("integer", "cm_nb_epouses", "Nombre d'épouses",
          relevant="${cm_matrimonial} = 'marie_polygame'", required="yes",
          constraint=". >= 2 and . <= 4",
          cons_msg="Saisir un nombre compris entre 2 et 4."),
        q("select_one instruction", "cm_instruction",
          "Niveau d'instruction le plus élevé atteint", required="yes"),
        q("select_one activite", "cm_activite",
          "Activité principale des 12 derniers mois", required="yes"),
        q("select_one piece", "cm_piece", "Pièce d'identité détenue",
          required="yes"),
        q("text", "cm_num_piece", "Numéro de la pièce",
          relevant="${cm_piece} != 'aucune'",
          hint="Recopier caractère par caractère, sans espace"),
        q("select_one operateur", "cm_operateur", "Opérateur téléphonique",
          required="yes"),
        q("text", "cm_telephone", "Numéro de téléphone",
          relevant="${cm_operateur} != 'aucun'", required="yes",
          constraint="regex(., '^[7-9][0-9]{7}$')",
          cons_msg="Numéro attendu : 8 chiffres commençant par 7, 8 ou 9."),
        q("text", "cm_telephone_alt", "Second numéro joignable",
          hint="Numéro d'un proche — indispensable pour le paiement mobile "
               "si le chef de ménage change de puce",
          constraint="regex(., '^[7-9][0-9]{7}$') or string-length(.) = 0",
          cons_msg="Numéro attendu : 8 chiffres commençant par 7, 8 ou 9."),
        # clé de rapprochement — normalisation légère côté formulaire,
        # la normalisation complète est faite dans scripts/dedup_menages.py
        q("calculate", "cle_menage", "",
          calculation="concat(substr(translate(${cm_nom}, "
                      "'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
                      "'abcdefghijklmnopqrstuvwxyz'), 0, 6), '|', "
                      "substr(translate(${cm_prenom}, "
                      "'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
                      "'abcdefghijklmnopqrstuvwxyz'), 0, 6), '|', "
                      "${cm_sexe}, '|', ${cm_age_calc}, '|', ${commune})"),
    ]
    s.append(q("end_group", "s2_fin", ""))

    # --- section 3 : composition du ménage --------------------------------
    s.append(q("begin_group", "s3_composition", "3. Composition du ménage",
               relevant=rel))
    s.append(q("integer", "taille_menage",
               "Nombre total de personnes vivant et mangeant dans ce ménage",
               hint="Y compris le chef de ménage. Exclure les personnes en "
                    "exode depuis plus de 6 mois.",
               required="yes", constraint=". >= 1 and . <= 40",
               cons_msg="Taille attendue entre 1 et 40 personnes. Vérifier "
                        "s'il s'agit d'une concession regroupant plusieurs "
                        "ménages."))
    s.append(q("begin_repeat", "membres", "Membre du ménage",
               repeat_count="${taille_menage}"))
    s += [
        q("text", "m_nom_complet", "Nom et prénom du membre", required="yes"),
        q("select_one lien_parente", "m_lien",
          "Lien avec le chef de ménage", required="yes"),
        q("select_one sexe", "m_sexe", "Sexe", required="yes"),
        q("integer", "m_age", "Âge (années révolues)", required="yes",
          constraint=". >= 0 and . <= 120",
          cons_msg="Âge attendu entre 0 et 120 ans."),
        q("select_one instruction", "m_instruction", "Niveau d'instruction",
          relevant="${m_age} >= 6"),
        q("select_one oui_non", "m_scolarise",
          "Fréquente actuellement l'école ?",
          relevant="${m_age} >= 6 and ${m_age} <= 17", required="yes"),
        q("select_one activite", "m_activite", "Activité principale",
          relevant="${m_age} >= 15"),
        q("select_multiple handicap", "m_handicap",
          "Difficultés fonctionnelles déclarées",
          hint="Questions courtes du Washington Group",
          appearance="minimal"),
        q("select_one oui_non", "m_chronique",
          "Souffre d'une maladie chronique ou invalidante ?"),
        q("select_one oui_non", "m_enceinte", "Est enceinte ou allaitante ?",
          relevant="${m_sexe} = 'F' and ${m_age} >= 12 and ${m_age} <= 55"),
        q("integer", "m_pb", "Périmètre brachial (mm)",
          hint="Mesurer au bras gauche, à mi-hauteur, bras relâché",
          relevant="${m_age} < 5", required="yes",
          constraint=". >= 60 and . <= 250",
          cons_msg="Valeur attendue entre 60 et 250 mm. Reprendre la mesure."),
        q("select_one oui_non", "m_oedemes", "Œdèmes bilatéraux prenant le godet ?",
          relevant="${m_age} < 5", required="yes"),
        # indicateurs calculés dans le repeat puis agrégés par sum() :
        # les prédicats du type count(${membres}[...]) ne sont pas portables
        # entre Enketo (web) et ODK Collect (terrain).
        q("calculate", "m_mas", "",
          calculation="if(${m_age} < 5 and (${m_pb} < 115 or "
                      "${m_oedemes} = '1'), 1, 0)"),
        q("calculate", "m_est_enfant5", "", calculation="if(${m_age} < 5, 1, 0)"),
        q("calculate", "m_est_scolarisable", "",
          calculation="if(${m_age} >= 6 and ${m_age} <= 17, 1, 0)"),
        q("calculate", "m_non_scolarise", "",
          calculation="if(${m_age} >= 6 and ${m_age} <= 17 and "
                      "${m_scolarise} = '0', 1, 0)"),
        q("calculate", "m_a_handicap", "",
          calculation="if(string-length(${m_handicap}) > 0 and "
                      "not(selected(${m_handicap}, 'aucun')), 1, 0)"),
        q("calculate", "m_est_actif", "",
          calculation="if(${m_age} >= 15 and ${m_age} <= 64, 1, 0)"),
        q("note", "note_referencement_mas",
          "⚠️ Cas de malnutrition aiguë sévère. Référer immédiatement au CRENAS "
          "ou au centre de santé intégré le plus proche et le consigner sur la "
          "fiche de référencement papier.",
          relevant="${m_mas} = 1"),
    ]
    s.append(q("end_repeat", "membres_fin", ""))
    s += [
        q("calculate", "nb_enfants_5", "", calculation="sum(${m_est_enfant5})"),
        q("calculate", "nb_scolarisables", "",
          calculation="sum(${m_est_scolarisable})"),
        q("calculate", "nb_non_scolarises", "",
          calculation="sum(${m_non_scolarise})"),
        q("calculate", "nb_handicap", "", calculation="sum(${m_a_handicap})"),
        q("calculate", "nb_mas", "", calculation="sum(${m_mas})"),
        q("calculate", "nb_actifs", "", calculation="sum(${m_est_actif})"),
        q("calculate", "ratio_dependance", "",
          calculation="if(${nb_actifs} > 0, "
                      "(${taille_menage} - ${nb_actifs}) div ${nb_actifs}, "
                      "${taille_menage})"),
    ]
    s.append(q("end_group", "s3_fin", ""))

    # --- section 4 : déplacement ------------------------------------------
    s.append(q("begin_group", "s4_deplacement",
               "4. Statut de résidence et déplacement", relevant=rel))
    s += [
        q("select_one statut_residence", "statut_residence",
          "Statut de résidence du ménage", required="yes"),
        q("select_one cause_deplacement", "cause_deplacement",
          "Cause principale du déplacement", required="yes",
          relevant="selected(${statut_residence}, 'pdi') or "
                   "selected(${statut_residence}, 'refugie') or "
                   "selected(${statut_residence}, 'retourne')"),
        q("date", "date_arrivee", "Date d'arrivée dans la localité actuelle",
          relevant="selected(${statut_residence}, 'pdi') or "
                   "selected(${statut_residence}, 'refugie') or "
                   "selected(${statut_residence}, 'retourne')",
          constraint=". <= today()",
          cons_msg="La date d'arrivée ne peut être postérieure à aujourd'hui."),
        q("select_one region", "region_origine", "Région d'origine",
          appearance="minimal",
          relevant="selected(${statut_residence}, 'pdi') or "
                   "selected(${statut_residence}, 'retourne')"),
        q("integer", "nb_heberges", "Nombre de personnes déplacées hébergées",
          relevant="selected(${statut_residence}, 'hote')",
          constraint=". >= 1 and . <= 60",
          cons_msg="Nombre attendu entre 1 et 60."),
        q("select_one oui_non", "deja_assiste",
          "Le ménage a-t-il déjà reçu une assistance au cours des 12 derniers "
          "mois ?", required="yes"),
        q("text", "structure_assistance", "Structure ayant fourni l'assistance",
          relevant="${deja_assiste} = '1'"),
    ]
    s.append(q("end_group", "s4_fin", ""))

    # --- section 5 : habitat et actifs ------------------------------------
    s.append(q("begin_group", "s5_habitat", "5. Habitat et actifs", relevant=rel))
    s += [
        q("select_one statut_occupation", "occupation_logement",
          "Statut d'occupation du logement", required="yes"),
        q("integer", "nb_pieces", "Nombre de pièces à usage d'habitation",
          required="yes", constraint=". >= 1 and . <= 20",
          cons_msg="Nombre attendu entre 1 et 20."),
        q("select_one mur", "materiau_mur", "Matériau principal des murs",
          required="yes"),
        q("select_one toit", "materiau_toit", "Matériau principal du toit",
          required="yes"),
        q("select_one eclairage", "source_eclairage",
          "Source principale d'éclairage", required="yes"),
        q("select_one cuisson", "combustible", "Combustible de cuisson",
          required="yes"),
        q("select_one eau", "source_eau",
          "Source principale d'eau de boisson en saison sèche", required="yes"),
        q("integer", "temps_eau", "Temps d'aller-retour au point d'eau (minutes)",
          required="yes", constraint=". >= 0 and . <= 480",
          cons_msg="Durée attendue entre 0 et 480 minutes."),
        q("select_one latrine", "type_latrine", "Type d'aisance utilisé",
          required="yes"),
        q("select_multiple biens", "biens_possedes",
          "Biens durables possédés par le ménage",
          hint="Cocher tout ce qui fonctionne actuellement",
          required="yes", appearance="minimal"),
        q("select_one oui_non", "terre_agricole",
          "Le ménage exploite-t-il une terre agricole ?", required="yes"),
        q("decimal", "superficie", "Superficie exploitée (hectares)",
          relevant="${terre_agricole} = '1'", required="yes",
          constraint=". > 0 and . <= 50",
          cons_msg="Superficie attendue entre 0 et 50 ha."),
        q("note", "note_cheptel",
          "Cheptel possédé par le ménage — inscrire 0 en l'absence d'animaux."),
        q("integer", "nb_bovins", "Bovins", default="0",
          constraint=". >= 0 and . <= 500", cons_msg="Valeur entre 0 et 500."),
        q("integer", "nb_camelins", "Camelins", default="0",
          constraint=". >= 0 and . <= 200", cons_msg="Valeur entre 0 et 200."),
        q("integer", "nb_ovins_caprins", "Ovins et caprins", default="0",
          constraint=". >= 0 and . <= 1000", cons_msg="Valeur entre 0 et 1000."),
        q("integer", "nb_asins_equins", "Ânes et chevaux", default="0",
          constraint=". >= 0 and . <= 100", cons_msg="Valeur entre 0 et 100."),
        q("integer", "nb_volaille", "Volaille", default="0",
          constraint=". >= 0 and . <= 500", cons_msg="Valeur entre 0 et 500."),
        # UBT : coefficients usuels en zone sahélienne
        q("calculate", "ubt", "",
          calculation="(${nb_bovins} * 0.7) + (${nb_camelins} * 1.0) + "
                      "(${nb_ovins_caprins} * 0.1) + (${nb_asins_equins} * 0.5) "
                      "+ (${nb_volaille} * 0.01)"),
        q("calculate", "ubt_par_tete", "",
          calculation="${ubt} div ${taille_menage}"),
    ]
    s.append(q("end_group", "s5_fin", ""))

    # --- section 6 : sécurité alimentaire ---------------------------------
    s.append(q("begin_group", "s6_secu_alim",
               "6. Moyens d'existence et sécurité alimentaire", relevant=rel))
    s += [
        q("select_multiple source_revenu", "sources_revenu",
          "Sources de revenu des 12 derniers mois", required="yes",
          appearance="minimal"),
        q("select_one source_revenu", "source_principale",
          "Source de revenu la plus importante", required="yes",
          choice_filter="", appearance="minimal"),
        q("integer", "revenu_mensuel",
          "Revenu monétaire moyen du ménage le mois dernier (FCFA)",
          required="yes", constraint=". >= 0 and . <= 5000000",
          cons_msg="Montant attendu entre 0 et 5 000 000 FCFA."),
        q("calculate", "revenu_par_tete", "",
          calculation="${revenu_mensuel} div ${taille_menage}"),
        q("select_one duree_stock", "stock_cereales",
          "Durée de couverture du stock céréalier actuel",
          hint="Estimer à partir du grenier et des achats déjà effectués",
          required="yes"),
        q("integer", "nb_repas_adulte",
          "Nombre de repas pris hier par les adultes", required="yes",
          constraint=". >= 0 and . <= 6", cons_msg="Valeur entre 0 et 6."),
        q("integer", "nb_repas_enfant",
          "Nombre de repas pris hier par les enfants de moins de 5 ans",
          relevant="${nb_enfants_5} > 0", required="yes",
          constraint=". >= 0 and . <= 8", cons_msg="Valeur entre 0 et 8."),
        q("select_multiple strategie_survie", "strategies",
          "Stratégies d'adaptation appliquées les 7 derniers jours",
          required="yes", appearance="minimal"),
        q("select_one oui_non", "dette_alimentaire",
          "Le ménage a-t-il contracté une dette pour se nourrir depuis le début "
          "de la soudure ?", required="yes"),
    ]
    s.append(q("end_group", "s6_fin", ""))

    # --- section 7 : besoins ----------------------------------------------
    s.append(q("begin_group", "s7_besoins", "7. Besoins prioritaires", relevant=rel))
    s += [
        q("select_multiple besoin", "besoins", "Trois besoins prioritaires",
          required="yes", constraint="count-selected(.) <= 3",
          cons_msg="Sélectionner trois besoins au maximum.",
          appearance="minimal"),
        q("select_one oui_non", "compte_mobile",
          "Un membre du ménage dispose-t-il d'un compte de monnaie électronique ?",
          hint="Condition d'un transfert monétaire par téléphone",
          required="yes"),
        q("text", "observations", "Observations de l'agent enquêteur",
          appearance="multiline"),
    ]
    s.append(q("end_group", "s7_fin", ""))

    # --- section 8 : score de vulnérabilité --------------------------------
    # Indice additif TRANSPARENT et PROVISOIRE. Les coefficients d'un PMT
    # opérationnel se dérivent d'une régression sur données de consommation
    # (ECVMA / EHCVM, INS Niger) — voir docs/scoring.md.
    s.append(q("begin_group", "s8_score", "8. Synthèse", relevant=rel))
    s += [
        q("calculate", "pts_demographie", "",
          calculation="(if(${ratio_dependance} >= 2, 15, "
                      "if(${ratio_dependance} >= 1, 8, 0))) + "
                      "(if(${cm_sexe} = 'F' and "
                      "(${cm_matrimonial} = 'veuf' or "
                      "${cm_matrimonial} = 'divorce'), 10, 0)) + "
                      "(if(${nb_handicap} > 0, 8, 0)) + "
                      "(if(${nb_mas} > 0, 12, 0)) + "
                      "(if(${nb_non_scolarises} > 0, 5, 0))"),
        q("calculate", "pts_habitat", "",
          calculation="(if(${materiau_toit} = 'paille' or "
                      "${materiau_toit} = 'bache', 6, 0)) + "
                      "(if(${materiau_mur} = 'paille' or "
                      "${materiau_mur} = 'bache', 6, 0)) + "
                      "(if(${type_latrine} = 'nature', 5, 0)) + "
                      "(if(${source_eau} = 'mare_fleuve' or "
                      "${source_eau} = 'puits_non_protege', 6, 0)) + "
                      "(if(${source_eclairage} = 'aucun' or "
                      "${source_eclairage} = 'bois', 4, 0))"),
        q("calculate", "pts_actifs", "",
          calculation="(if(${ubt_par_tete} < 0.1, 10, "
                      "if(${ubt_par_tete} < 0.5, 5, 0))) + "
                      "(if(${terre_agricole} = '0', 6, "
                      "if(${superficie} < 1, 4, 0))) + "
                      "(if(selected(${biens_possedes}, 'aucun'), 8, 0))"),
        q("calculate", "pts_alimentaire", "",
          calculation="(if(${stock_cereales} = 'aucun', 12, "
                      "if(${stock_cereales} = 'moins_1', 8, "
                      "if(${stock_cereales} = '1_3', 4, 0)))) + "
                      "(if(${nb_repas_adulte} <= 1, 10, "
                      "if(${nb_repas_adulte} = 2, 4, 0))) + "
                      "(if(count-selected(${strategies}) >= 4, 8, "
                      "if(count-selected(${strategies}) >= 2, 4, 0))) + "
                      "(if(${dette_alimentaire} = '1', 5, 0))"),
        q("calculate", "pts_choc", "",
          calculation="if(${statut_residence} = 'pdi' or "
                      "${statut_residence} = 'refugie', 12, "
                      "if(${statut_residence} = 'retourne', 8, "
                      "if(${statut_residence} = 'hote', 5, 0)))"),
        q("calculate", "score_vulnerabilite", "",
          calculation="${pts_demographie} + ${pts_habitat} + ${pts_actifs} + "
                      "${pts_alimentaire} + ${pts_choc}"),
        q("calculate", "categorie_vulnerabilite", "",
          calculation="if(${score_vulnerabilite} >= 70, 'tres_eleve', "
                      "if(${score_vulnerabilite} >= 50, 'eleve', "
                      "if(${score_vulnerabilite} >= 30, 'modere', 'faible')))"),
        q("note", "affichage_score",
          "Score provisoire : **${score_vulnerabilite} / 148** — catégorie "
          "**${categorie_vulnerabilite}**. Ce score est indicatif ; le "
          "classement définitif est arrêté après validation communautaire et "
          "recalcul central.", read_only="yes"),
        q("select_one oui_non", "validation_agent",
          "L'agent confirme-t-il que les données ont été relues avec le "
          "répondant ?", required="yes"),
    ]
    s.append(q("end_group", "s8_fin", ""))

    return [list(r.values()) for r in s]


# ---------------------------------------------------------------------------
# 4. ÉCRITURE DU CLASSEUR
# ---------------------------------------------------------------------------

def ecrire():
    wb = Workbook()
    entete_font = Font(name="Arial", bold=True, color="FFFFFF", size=10)
    entete_fill = PatternFill("solid", fgColor="1F4E5F")
    corps_font = Font(name="Arial", size=10)

    def feuille(nom, colonnes, lignes, largeurs):
        ws = wb.create_sheet(nom)
        ws.append(colonnes)
        for c in range(1, len(colonnes) + 1):
            cell = ws.cell(row=1, column=c)
            cell.font = entete_font
            cell.fill = entete_fill
            cell.alignment = Alignment(vertical="center")
        for ligne in lignes:
            ws.append(ligne)
        for r in ws.iter_rows(min_row=2):
            for cell in r:
                cell.font = corps_font
                cell.alignment = Alignment(vertical="top", wrap_text=True)
        for i, w in enumerate(largeurs, start=1):
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.freeze_panes = "A2"
        return ws

    wb.remove(wb.active)

    feuille("survey", COLS_SURVEY, lignes_survey(),
            [26, 24, 60, 42, 10, 24, 34, 34, 40, 16, 60, 26, 16, 10, 10])
    feuille("choices", COLS_CHOICES, lignes_choices(), [24, 22, 46, 12, 14])
    feuille("settings",
            ["form_title", "form_id", "version", "default_language",
             "style", "instance_name"],
            [["Enrôlement ménage — Registre Social Unifié (Niger)",
              "rsu_menage_niger", "2026080401", LG, "pages",
              "concat(${cm_nom}, ' ', ${cm_prenom}, ' — ', ${village})"]],
            [52, 24, 14, 20, 14, 52])

    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    wb.save(SORTIE)
    print(f"XLSForm écrit : {SORTIE}")


if __name__ == "__main__":
    ecrire()
