"""Déduplication : normalisation des noms, blocage et score."""

import pandas as pd
import pytest

from dedup_menages import (RACINES, code_phonetique, detecter, jeu_demo, normaliser,
                           preparer, scorer)


@pytest.mark.parametrize("a, b", [
    ("Abdoullaye", "Abdoulaye"),        # consonne doublée
    ("Mahamadou", "Mohammed"),          # variantes de transcription
    ("Hassane", "Alhassane"), ("El Hassane", "Hassan"),
    ("Aïssa", "Aichatou"), ("Issouf", "Youssouf"),
    ("Ag Mohamed", "Mohamed"), ("Ould Ahmed", "AHMED"),  # particules, casse
    ("N'Diaye", "Ndiaye"),              # apostrophe
    ("Issa Garba", "Garba Issa"),       # ordre des prénoms
    ("Zénabou", "Zeinabou"),            # accents
])
def test_meme_nom(a, b):
    assert normaliser(a) == normaliser(b) != ""


@pytest.mark.parametrize("racine, variante",
                         [(r, v) for r, variantes in RACINES.items() for v in variantes])
def test_chaque_variante_de_la_table_est_retrouvee(racine, variante):
    assert normaliser(variante) == normaliser(racine)


@pytest.mark.parametrize("a, b", [("Garba", "Moussa"), ("Issoufou", "Abdou")])
def test_noms_differents(a, b):
    assert normaliser(a) != normaliser(b)


@pytest.mark.parametrize("vide", ["", None, float("nan")])
def test_nom_absent(vide):
    assert normaliser(vide) == "" and code_phonetique(vide) == "___"


def test_sons_proches_dans_le_meme_bloc_meme_a_l_initiale():
    assert code_phonetique("Garba") == code_phonetique("Karba")
    assert code_phonetique("Zeinabou") == code_phonetique("Seinabou")


def test_jeu_de_demonstration():
    """Les résultats annoncés dans le README."""
    suspects = detecter(jeu_demo())
    assert [tuple(p) for p in suspects[["score", "id_a", "id_b", "rapprochees_par"]].values] == [
        (100, 1, 2, "nom et commune"),   # doublon franc
        (98, 4, 5, "nom et commune"),    # coépouses
        (66, 7, 8, "téléphone"),         # ménage déplacé, deux communes
    ]


def test_freres_sous_le_seuil():
    fiches = preparer(jeu_demo()).set_index("_id").to_dict("index")
    assert scorer(fiches[2], fiches[3])[0] < 55


def test_donnees_brutes_de_l_api():
    """Texte partout, colonnes absentes, refus sans nom : rien ne plante."""
    df = pd.DataFrame([
        {"_id": 1, "consentement": "0"}, {"_id": 2, "consentement": "0"},
        {"_id": 3, "consentement": "1", "cm_nom": "Garba", "cm_prenom": "Fati",
         "cm_sexe": "F", "cm_age_calc": "28", "commune": "NE001006001"},
        {"_id": 4, "consentement": "1", "cm_nom": "GARBA", "cm_prenom": "Fatouma",
         "cm_sexe": "F", "cm_age_calc": "29", "commune": "NE001006001"},
    ])
    suspects = detecter(df)
    assert list(suspects[["id_a", "id_b", "score"]].iloc[0]) == [3, 4, 65]
    assert len(suspects) == 1


def test_une_paire_n_est_signalee_qu_une_fois():
    """Même nom, même téléphone et même pièce : trois raisons, une seule ligne."""
    assert len(detecter(jeu_demo().head(2))) == 1


def test_piece_ecrite_differemment():
    a, b = preparer(jeu_demo()).head(2).to_dict("records")
    assert a["cm_num_piece"] != b["cm_num_piece"] and a["_piece"] == b["_piece"]
