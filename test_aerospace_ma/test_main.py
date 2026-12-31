from aerospace_ma.main import ONGLETS


def test_onglets_du_cahier_des_charges():
    assert list(ONGLETS) == ["Carte", "Entreprises", "Modèle"]
