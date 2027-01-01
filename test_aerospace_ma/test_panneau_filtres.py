from aerospace_ma.panneau_filtres import construire_filtres


def test_construire_filtres_convertit_les_unites():
    filtres = construire_filtres(
        {"chiffre_affaires": (2, None), "score": (None, 50), "ebitda": (None, None)},
        {"nom": "alfa", "ville": None},
        {"region": [], "cible": [True]},
    )
    assert filtres.bornes == {"chiffre_affaires": (2e6, None), "score": (None, 0.5)}
    assert filtres.textes == {"nom": "alfa"}
    assert filtres.choix == {"cible": {True}}
