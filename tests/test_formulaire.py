"""Le référentiel, le formulaire et son fichier média : contenu, cohérence et
comportement réel dans le moteur d'ODK Collect."""

import re
import shutil
import subprocess
from pathlib import Path

import openpyxl
import pytest
import pyxform
from pyxform.xls2xform import convert

import build_communes
import build_xlsform
from referentiel import departements, incoherences, lire_referentiel, regions

RACINE = Path(__file__).resolve().parent.parent
FORMULAIRE = RACINE / "form" / "rsu_menage_niger.xlsx"
JAR = Path(pyxform.__file__).parent / "validators/odk_validate/bin/ODK_Validate.jar"

sans_java = pytest.mark.skipif(shutil.which("javac") is None or not JAR.exists(),
                               reason="demande un JDK 11 ou plus récent")


def feuille(nom):
    lignes = openpyxl.load_workbook(FORMULAIRE)[nom].iter_rows(values_only=True)
    entetes = next(lignes)
    return [dict(zip(entetes, ligne)) for ligne in lignes]


# --- référentiel -----------------------------------------------------------

def test_referentiel_complet():
    lignes = lire_referentiel()
    assert len(lignes) == 266
    assert len(regions(lignes)) == 8
    noms = [nom for _, nom, _ in departements(lignes)]
    villes = [n for n in noms if n.startswith("Ville de ")]
    assert (len(noms) - len(villes), len(villes)) == (63, 4)


@pytest.mark.parametrize("modification, message", [
    ({"commune": ""}, "valeur manquante"),
    ({"code_commune": "NE006008004"}, "non emboîtés"),
    ({"departement": "Autre nom"}, "deux noms"),
])
def test_referentiel_incoherent_signale(modification, message):
    lignes = lire_referentiel()[:3]
    lignes[2] = {**lignes[2], **modification}
    assert any(message in e for e in incoherences(lignes))


def test_code_commune_en_double_signale():
    lignes = lire_referentiel()[:2]
    assert any("en double" in e for e in incoherences(lignes + lignes[:1]))


# --- formulaire et fichier média -------------------------------------------

def test_fichiers_livres_a_jour(tmp_path, monkeypatch):
    """Le classeur et communes.csv correspondent à ce que les scripts génèrent."""
    monkeypatch.setattr(build_xlsform, "SORTIE", tmp_path / "form.xlsx")
    build_xlsform.ecrire()
    build_communes.ecrire(tmp_path / "communes.csv")

    livre, genere = (openpyxl.load_workbook(f) for f in (FORMULAIRE, tmp_path / "form.xlsx"))
    assert livre.sheetnames == genere.sheetnames
    for nom in livre.sheetnames:
        assert list(livre[nom].values) == list(genere[nom].values), nom
    assert ((RACINE / "data/communes.csv").read_bytes()
            == (tmp_path / "communes.csv").read_bytes())


def test_aucune_liste_de_la_cascade_n_est_vide():
    choix = feuille("choices")
    codes_regions = {c["name"] for c in choix if c["list_name"] == "region"}
    deps = {c["name"]: c["region"] for c in choix if c["list_name"] == "departement"}
    communes = build_communes.lignes_communes(lire_referentiel())
    assert set(deps.values()) == codes_regions
    assert {c["departement"] for c in communes} == set(deps)


def test_listes_de_choix_sans_doublon():
    vus = [(c["list_name"], c["name"]) for c in feuille("choices")]
    assert len(vus) == len(set(vus))


def test_formulaire_accepte_par_odk_validate():
    convert(str(FORMULAIRE), validate=shutil.which("java") is not None)


def test_chiffres_du_readme():
    """Le README annonce ce que contient vraiment le classeur."""
    readme = (RACINE / "README.md").read_text(encoding="utf-8")
    metadonnees = {"start", "end", "today", "deviceid", "username"}
    questionnaire = [q for q in feuille("survey") if q["type"] not in metadonnees]
    sections = [q for q in questionnaire if q["type"] == "begin_group"]
    annonce = re.search(r"(\d+) lignes de questionnaire, (\d+) sections, "
                        r"(\d+) modalités", readme)
    assert [int(n) for n in annonce.groups()] == [
        len(questionnaire), len(sections), len(feuille("choices"))]


# --- comportement dans le moteur d'ODK Collect ------------------------------

MENAGE = """
code_enqueteur=ENQ-014
consentement=1
milieu=rural
region=NE006
departement=NE006008
commune=NE006008004
village=Karma
gps=13.65 1.92 210 5
cm_nom=ABDOULAYE
cm_prenom=Issa
cm_sexe=M
cm_date_connue=0
!cm_age=9
cm_age=47
cm_matrimonial=marie_polygame
cm_nb_epouses=2
cm_instruction=coranique
cm_activite=agriculture
cm_piece=aucune
cm_operateur=airtel
!cm_telephone=1234
cm_telephone=96123456
taille_menage=5
m_nom_complet=Membre
m_lien=enfant
m_sexe=M
m_scolarise=1
m_oedemes=0
!membres.1.m_handicap=aucun vue
m_handicap=aucun
membres.1.m_age=47
membres.2.m_age=0
!membres.2.m_age_mois=14
membres.2.m_age_mois=2
membres.3.m_age=1
membres.3.m_age_mois=14
membres.3.m_pb=112
membres.4.m_age=4
membres.4.m_age_mois=50
membres.4.m_pb=140
membres.5.m_age=10
membres.5.m_scolarise=0
statut_residence=pdi
cause_deplacement=insecurite
deja_assiste=0
occupation_logement=site
nb_pieces=1
materiau_mur=paille
materiau_toit=bache
source_eclairage=aucun
combustible=bois
source_eau=mare_fleuve
temps_eau=60
type_latrine=nature
!biens_possedes=aucun radio
biens_possedes=aucun
terre_agricole=0
nb_bovins=0
nb_camelins=0
nb_ovins_caprins=0
nb_asins_equins=0
nb_volaille=0
sources_revenu=aide
source_principale=aide
revenu_mensuel=0
stock_cereales=aucun
nb_repas_adulte=1
nb_repas_enfant=1
!strategies=aucune vente_actif
strategies=emprunt_nourriture reduire_portions reduire_repas vente_actif
dette_alimentaire=1
besoins=nourriture abri eau
compte_mobile=0
validation_agent=1
"""


def jouer(tmp_path, reponses):
    (tmp_path / "form.xml").write_text(convert(str(FORMULAIRE)).xform, encoding="utf-8")
    (tmp_path / "reponses.txt").write_text(reponses, encoding="utf-8")
    resultat = subprocess.run(
        ["java", "-cp", str(JAR), str(RACINE / "tests" / "JoueFormulaire.java"),
         str(tmp_path / "form.xml"), str(RACINE / "data"), str(tmp_path / "reponses.txt")],
        capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert resultat.returncode == 0, resultat.stderr[-2000:]
    lignes = resultat.stdout.splitlines()
    valeurs = dict(ligne[7:].split("=", 1) for ligne in lignes if ligne.startswith("valeur "))
    return lignes, valeurs


@sans_java
def test_interview_complete(tmp_path):
    lignes, valeurs = jouer(tmp_path, MENAGE)

    # cascade : 8 régions, 13 départements de Tillabéri, 11 communes de Kollo
    for attendu in ("question region 8 choix", "question departement 13 choix",
                    "question commune 11 choix"):
        assert attendu in lignes

    # périmètre brachial : demandé de 6 à 59 mois, pas au nourrisson de 2 mois
    assert "question membres.2.m_pb" not in lignes
    assert "question membres.3.m_pb" in lignes and "question membres.4.m_pb" in lignes
    assert [valeurs[f"membres.{i}.m_mas"] for i in range(1, 6)] == ["0", "0", "1", "0", "0"]
    assert "note membres.3.note_referencement_mas" in lignes

    # score : ce ménage cumule presque tout ce que l'indice mesure
    points = {bloc: int(valeurs[f"pts_{bloc}"]) for bloc in
              ("demographie", "habitat", "actifs", "alimentaire", "choc")}
    assert points == {"demographie": 32, "habitat": 27, "actifs": 24,
                      "alimentaire": 35, "choc": 12}
    assert valeurs["score_vulnerabilite"] == "130"
    assert valeurs["categorie_vulnerabilite"] == "tres_eleve"
    assert valeurs["cle_menage"] == "abdoul|issa|M|47|NE006008004"


@sans_java
def test_refus_termine_l_entretien(tmp_path):
    lignes, valeurs = jouer(tmp_path, "code_enqueteur=ENQ-014\nconsentement=0\n")
    questions = [ligne for ligne in lignes if ligne.startswith("question ")]
    assert questions == ["question code_enqueteur", "question consentement 2 choix"]
    assert "note note_fin_refus" in lignes
    assert "cm_nom" not in valeurs
