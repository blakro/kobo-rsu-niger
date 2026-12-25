"""Extraction : l'API v2 est simulée, avec des réponses en texte comme la vraie."""

import sqlite3
import sys

import pandas as pd
import pytest

import kobo_export
from kobo_export import aplatir, controles_qualite, recuperer, vers_rsu_dedup

CFG = {"serveur": "https://kobo.exemple", "token": "jeton", "uid": "aXYZ"}


def soumission(numero, duree="00:25:00", **reponses):
    """Une fiche complète, telle que la renvoie /api/v2/assets/{uid}/data/."""
    fiche = {
        "_id": numero, "_submission_time": f"2026-08-03T1{numero}:00:00",
        "debut": "2026-08-03T09:00:00.000+01:00",
        "fin": f"2026-08-03T09:{duree[3:]}.000+01:00",
        "s0_consentement/code_enqueteur": "ENQ-014", "s0_consentement/consentement": "1",
        "s1_localisation/commune": "NE006008004", "s1_localisation/village": "Karma",
        "s1_localisation/gps": "13.65 1.92 210 5",
        "s2_chef/cm_nom": "ABDOULAYE", "s2_chef/cm_prenom": f"Prénom {numero}",
        "s2_chef/cm_sexe": "M", "s2_chef/cm_age_calc": "47",
        "s2_chef/cm_telephone": f"9612345{numero}", "s2_chef/cle_menage": f"cle-{numero}",
        "s3_composition/taille_menage": "2", "s3_composition/nb_mas": "0",
        "s3_composition/membres": [
            {"s3_composition/membres/m_nom_complet": "A", "s3_composition/membres/m_age": "47",
             "s3_composition/membres/m_a_handicap": "0"},
            {"s3_composition/membres/m_nom_complet": "B", "s3_composition/membres/m_age": "3",
             "s3_composition/membres/m_pb": "112", "s3_composition/membres/m_mas": "1"},
        ],
        "_attachments": [], "_geolocation": [13.65, 1.92], "_validation_status": {},
    }
    fiche.update(reponses)
    return fiche


def refus(numero):
    return {"_id": numero, "_submission_time": "2026-08-03T10:00:00",
            "debut": "2026-08-03T10:00:00.000+01:00", "fin": "2026-08-03T10:02:00.000+01:00",
            "s0_consentement/code_enqueteur": "ENQ-014", "s0_consentement/consentement": "0"}


class FausseSession:
    def __init__(self, pages, statut=200):
        self.pages, self.statut, self.appels = pages, statut, []

    def get(self, url, headers, params, timeout):
        self.appels.append((url, params))
        numero = len(self.appels) - 1
        suite = f"{url}?page={numero + 2}" if numero + 1 < len(self.pages) else None

        class Reponse:
            status_code = self.statut
            raise_for_status = staticmethod(lambda: None)
            json = staticmethod(lambda: {"results": self.pages[numero], "next": suite})
        return Reponse


def test_toutes_les_pages_sont_lues():
    session = FausseSession([[soumission(1), soumission(2)], [soumission(3)]])
    assert [s["_id"] for s in recuperer(CFG, session=session)] == [1, 2, 3]
    # les paramètres ne partent qu'au premier appel : `next` les contient déjà
    assert session.appels[0][1]["limit"] == 1000 and session.appels[1][1] is None


@pytest.mark.parametrize("statut, message", [(401, "jeton invalide"), (404, "introuvable")])
def test_erreurs_courantes_expliquees(statut, message):
    with pytest.raises(SystemExit, match=message):
        recuperer(CFG, session=FausseSession([[]], statut))


def test_menages_et_membres_separes():
    menages, membres = aplatir([soumission(1), refus(2)])
    assert len(menages) == 2 and list(membres["_parent_index"]) == [1, 1]
    assert menages.loc[0, "cm_nom"] == "ABDOULAYE"
    assert "_attachments" not in menages


def test_controles_sans_anomalie():
    """Aucune fausse alerte, y compris pour les refus : courts, sans clé ménage."""
    assert controles_qualite(*aplatir([soumission(1), soumission(2), refus(3), refus(4)])) == []


def test_controles_signalent_les_anomalies():
    alertes = " ".join(controles_qualite(*aplatir([
        soumission(1, **{"s3_composition/taille_menage": "6", "s3_composition/nb_mas": "1"}),
        soumission(2, duree="00:06:00", **{"s2_chef/cle_menage": "cle-1",
                                           "s2_chef/cm_telephone": "96123451"}),
    ])))
    assert "2 soumissions partagent une clé ménage" in alertes
    assert "1 ménages où la taille déclarée" in alertes
    assert "1 numéros de téléphone partagés" in alertes
    assert "ENQ-014 (1)" in alertes
    assert "1 cas de MAS" in alertes


def test_format_rsu_dedup():
    ligne, = vers_rsu_dedup(*aplatir([soumission(1), refus(2)])).to_dict("records")
    assert ligne["submission_id"] == "1" and ligne["commune_code"] == "NE006008004"
    assert (ligne["latitude"], ligne["longitude"]) == ("13.65", "1.92")
    assert ligne["date_soumission"] == "2026-08-03T11:00:00+00:00"
    assert (ligne["membre_2_nom_complet"], ligne["membre_2_perimetre_brachial"]) == ("B", "112")
    # question non posée : case vide, et non « nan »
    assert ligne["surnom"] == "" and ligne["membre_1_scolarise"] == ""


@pytest.mark.parametrize("fiches, tables", [
    ([soumission(1), refus(2)], {"menages", "membres"}),
    ([refus(1)], {"menages"}),  # un jour où tout le monde refuse
])
def test_script_complet(tmp_path, monkeypatch, fiches, tables):
    monkeypatch.setenv("KOBO_TOKEN", "jeton")
    monkeypatch.setenv("KOBO_ASSET_UID", "aXYZ")
    monkeypatch.setattr(kobo_export, "nouvelle_session", lambda: FausseSession([fiches]))
    monkeypatch.setattr(sys, "argv", ["kobo_export.py", "--sortie", str(tmp_path)])
    kobo_export.main()

    prefixes = {f.name.split("_2")[0] for f in tmp_path.glob("*.csv")}
    assert prefixes == {"menages", "membres", "rsu_dedup"}
    with sqlite3.connect(tmp_path / "rsu.sqlite") as conn:
        assert {n for n, in conn.execute("select name from sqlite_master")} == tables
        assert pd.read_sql("select * from menages", conn).shape[0] == len(fiches)


def test_configuration_absente(monkeypatch):
    monkeypatch.delenv("KOBO_TOKEN", raising=False)
    monkeypatch.setenv("KOBO_ASSET_UID", "aXYZ")
    with pytest.raises(SystemExit, match="KOBO_TOKEN"):
        kobo_export.config()
