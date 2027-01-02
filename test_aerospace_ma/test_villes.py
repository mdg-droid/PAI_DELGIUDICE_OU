"""Tests de la table locale des communes."""

import pandas as pd
import pytest

from aerospace_ma.villes import lire_villes, localiser


def chercher(ville: str | None, province: str | None) -> dict:
    """Localise un seul lieu et renvoie le résultat sous forme de dictionnaire."""
    lieux = pd.DataFrame({"ville": [ville], "province": [province]}, index=["x"])
    return localiser(lieux).to_dict("index")["x"]


def test_table_coherente():
    villes = lire_villes()
    assert len(villes) > 7800
    assert villes["region"].nunique() == 20
    assert not villes.duplicated(["ville", "province"]).any()
    assert (villes["province"].str.len() == 2).all()
    assert villes["latitude"].dropna().between(35, 47.5).all()
    assert villes["longitude"].dropna().between(6, 19).all()
    assert villes["latitude"].isna().mean() < 0.05


@pytest.mark.parametrize(
    "ville,province,region,latitude,longitude",
    [
        ("Roma", "RM", "Lazio", 41.89, 12.48),
        ("Napoli", "NA", "Campania", 40.85, 14.27),
        ("Reggio Emilia", "RE", "Emilia-Romagna", 44.70, 10.63),
        ("Forli'", "FC", "Emilia-Romagna", 44.22, 12.04),
        ("Peschiera Borromeo", "MI", "Lombardia", 45.43, 9.31),
    ],
)
def test_villes_connues(
    ville: str, province: str, region: str, latitude: float, longitude: float
):
    lieu = chercher(ville, province)
    assert lieu["region"] == region
    assert lieu["latitude"] == pytest.approx(latitude, abs=0.05)
    assert lieu["longitude"] == pytest.approx(longitude, abs=0.05)


def test_ancien_sigle_de_province():
    assert chercher("Andria", "BA")["province"] == "BT"


@pytest.mark.parametrize("ville,province", [("Tallinn", None), (None, None)])
def test_lieu_inconnu(ville: str | None, province: str | None):
    lieu = chercher(ville, province)
    assert pd.isna(lieu["region"]) and pd.isna(lieu["latitude"])


def test_homonymes_sans_province_ne_sont_pas_devines():
    noms = lire_villes()["ville"]
    double = noms[noms.duplicated()].iloc[0]
    assert pd.isna(chercher(double, None)["region"])
