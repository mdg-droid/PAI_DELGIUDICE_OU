"""Tests de la lecture des données, sur des entreprises fictives."""

from pathlib import Path

import pandas as pd
import pytest

from aerospace_ma.donnees import (
    charger_donnees,
    convertir_nombres,
    derniere_valeur,
    extraire_annees,
    lire_csv,
    trouver_homonymes,
)

ENTETE = "NAME;VAT NUMBER;CITY;DESCRIPTION;{cible};{annee};REVENUES 2022;REVENUES 2023"


@pytest.fixture
def dossier(tmp_path: Path) -> Path:
    """Deux fichiers qui se recoupent, avec des titres et encodages différents."""
    (tmp_path / "Data1.csv").write_text(
        "\n".join(
            [
                ENTETE.format(cible="M&A Target", annee="Year of acquisation/merger"),
                "Alfa Aero S.p.A.;00000000001;Torino (TO);Moteurs;0;0;€1 000,00;€2 500,50",
                "Beta Spazio;00000000002;Roma (RM);Satellites;1;November 2021;€10,00;n.a.",
                "Gamma Volo;00000000003;Bari (BA);Città;1;2019;n.a.;n.a.",
                ";00000000009;Milano (MI);Sans nom;0;0;€1,00;€1,00",
            ]
        ),
        encoding="cp1252",
    )
    (tmp_path / "Newdata.csv").write_text(
        "\n".join(
            [
                ENTETE.format(cible="Target M&A", annee="Year of acquisition/merger"),
                "ALFA AERO SPA;IT00000000001;Torino (TO);Moteurs;0;0;€1,00;€1,00",
                "Gamma volo;00000000003;Bari (BA);;0;0;€7,00;n.a.",
                "BETA SPAZIO;00000000004;Pesaro (PS);Drones;1;2021;€3,00;n.a.",
                "Delta;;n.a.;;0;0;n.a.;n.a.",
            ]
        ),
        encoding="utf-8-sig",
    )
    return tmp_path


def fiche(dossier: Path, identifiant: str) -> dict:
    """Charge le dossier et renvoie une entreprise sous forme de dictionnaire."""
    return charger_donnees(dossier).entreprises.to_dict("index")[identifiant]


@pytest.mark.parametrize(
    "texte,attendu",
    [
        ("€14 279 486,00", 14279486.0),
        ("-€318 554,00", -318554.0),
        ("€1.234,50", 1234.5),
        ("-12,25%", -0.1225),
        ("-0,33x", -0.33),
    ],
)
def test_convertir_nombres(texte: str, attendu: float):
    assert convertir_nombres(pd.Series([texte]))[0] == pytest.approx(attendu)


@pytest.mark.parametrize("texte", ["n.a.", "31/12/2023", "", None])
def test_convertir_nombres_manquants(texte: str | None):
    assert convertir_nombres(pd.Series([texte])).isna().all()


def test_extraire_annees():
    textes = pd.Series(["2014", "November 2025", "December 31, 2014", "0", None])
    annees = extraire_annees(textes)
    assert annees[:3].tolist() == [2014, 2025, 2014]
    assert annees[3:].isna().all()


@pytest.mark.parametrize("separateur", [";", ",", "\t"])
def test_lire_csv_detecte_le_separateur(tmp_path: Path, separateur: str):
    chemin = tmp_path / "essai.csv"
    chemin.write_text(separateur.join(["NAME", "CITY", "ATECO"]) + "\n")
    assert lire_csv(chemin).columns.tolist() == ["NAME", "CITY", "ATECO"]


def test_charger_fusionne_les_doublons(dossier: Path):
    entreprises = charger_donnees(dossier).entreprises
    assert entreprises.index.tolist() == [
        "00000000001",
        "00000000002",
        "00000000003",
        "00000000004",
        "DELTA",
    ]


def test_newdata_corrige_et_les_vides_sont_completes(dossier: Path):
    gamma = fiche(dossier, "00000000003")
    assert not gamma["cible"]
    assert pd.isna(gamma["annee_operation"])
    assert gamma["chiffre_affaires"] == 7
    assert gamma["description"] == "Città"


def test_cible_ville_et_province(dossier: Path):
    beta = fiche(dossier, "00000000002")
    assert beta["cible"]
    assert beta["annee_operation"] == 2021
    assert (beta["ville"], beta["province"]) == ("Roma", "RM")


def test_homonymes_restent_deux_entreprises(dossier: Path):
    homonymes = trouver_homonymes(charger_donnees(dossier).entreprises)
    assert homonymes.index.tolist() == ["00000000002", "00000000004"]
    assert homonymes["ville"].tolist() == ["Roma", "Pesaro"]


def test_positions(dossier: Path):
    assert fiche(dossier, "00000000002")["region"] == "Lazio"
    assert fiche(dossier, "00000000004")["province"] == "PU"
    delta = fiche(dossier, "DELTA")
    assert pd.isna(delta["ville"]) and pd.isna(delta["latitude"])


def test_derniere_valeur(dossier: Path):
    chiffres = derniere_valeur(charger_donnees(dossier).indicateurs, "REVENUES")
    assert chiffres["00000000001"] == 1
    assert chiffres["00000000002"] == 10


def test_dossier_vide(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        charger_donnees(tmp_path)
