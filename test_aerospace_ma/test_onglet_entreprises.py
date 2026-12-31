import pandas as pd

from aerospace_ma.onglet_entreprises import (
    COLONNES_LISTE,
    construire_filtres,
    preparer_lignes,
)


def test_la_liste_a_tous_les_attributs_demandes():
    assert set(COLONNES_LISTE) == {
        "nom",
        "ville",
        "chiffre_affaires",
        "ebitda",
        "marge_ebitda",
        "resultat_net",
        "dette_nette_ebitda",
        "roic",
        "croissance_ca",
        "score",
        "cible",
        "annee_operation",
        "description",
    }


def test_preparer_lignes_remplace_les_valeurs_manquantes():
    entreprises = pd.DataFrame(
        {
            "nom": ["Beta"],
            "chiffre_affaires": [float("nan")],
            "cible": [False],
            "annee_operation": pd.array([pd.NA], dtype="Int64"),
        },
        index=pd.Index(["BETA"], name="id"),
    )
    (ligne,) = preparer_lignes(entreprises)
    assert set(ligne) == {"id", *COLONNES_LISTE}
    assert ligne["chiffre_affaires"] is None
    assert ligne["annee_operation"] is None
    assert ligne["score"] is None
    assert ligne["cible"] == "Non"


def test_construire_filtres_convertit_les_unites():
    filtres = construire_filtres(
        {"chiffre_affaires": (2, None), "score": (None, 50), "ebitda": (None, None)},
        {"nom": "alfa", "ville": None},
        {"region": [], "cible": [True]},
    )
    assert filtres.bornes == {"chiffre_affaires": (2e6, None), "score": (None, 0.5)}
    assert filtres.textes == {"nom": "alfa"}
    assert filtres.choix == {"cible": {True}}
