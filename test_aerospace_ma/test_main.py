import pandas as pd

from aerospace_ma.main import COLONNES_LISTE, ONGLETS, preparer_lignes


def test_onglets_du_cahier_des_charges():
    assert list(ONGLETS) == ["Carte", "Entreprises", "Modèle"]


def test_preparer_lignes_remplace_les_valeurs_manquantes():
    entreprises = pd.DataFrame(
        {
            "nom": ["Beta"],
            "ville": ["Roma"],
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
    assert ligne["cible"] == "Non"
