import pandas as pd
import pytest

from aerospace_ma import carte


@pytest.fixture
def entreprises() -> pd.DataFrame:
    """Entreprises fictives : deux à Torino, une sans position."""
    return pd.DataFrame(
        {
            "nom": ["Alfa <i>", "Beta", "Gamma"],
            "ville": ["Torino", "Torino", pd.NA],
            "latitude": [45.07, 45.07, float("nan")],
            "longitude": [7.69, 7.69, float("nan")],
            "chiffre_affaires": [1e6, 5e8, 2e6],
            "ebitda": [1e5, 2e7, float("nan")],
            "marge_ebitda": [0.1, 0.04, float("nan")],
            "resultat_net": [1e4, 1e6, float("nan")],
            "croissance_ca": [0.2, -0.1, float("nan")],
            "annee_comptes": [2024, 2024, 2023],
            "cible": [True, True, False],
            "annee_operation": pd.array([2022, 2023, pd.NA], dtype="Int64"),
        },
        index=pd.Index(["A", "B", "C"], name="id"),
    )


def series(options: dict) -> list[dict]:
    """Les deux nuages de bulles, sans les contours ni le repère."""
    return [s for s in options["series"] if s.get("name")]


def test_le_contour_reste_dans_l_etendue():
    for longitude, latitude in (p for anneau in carte.lire_contour() for p in anneau):
        assert carte.LONGITUDES[0] < longitude < carte.LONGITUDES[1]
        assert carte.LATITUDES[0] < latitude < carte.LATITUDES[1]


def test_positions_separe_les_entreprises_d_une_ville(entreprises: pd.DataFrame):
    places = carte.positions(entreprises)
    assert list(places.index) == ["A", "B"]
    assert places.at["A", "x"] == 7.69
    assert places.at["B", "y"] != places.at["A", "y"]
    assert abs(float(places["y"].diff().iloc[1])) < 0.02


def test_carte_des_cibles(entreprises: pd.DataFrame):
    places = carte.positions(entreprises)
    autres, cibles = series(carte.options_carte(entreprises, places))
    assert autres["data"] == []
    assert [b["id"] for b in cibles["data"]] == ["A", "B"]
    assert "Alfa &lt;i&gt;" in cibles["data"][0]["info"]
    assert "Score : n.c." in cibles["data"][0]["info"]


def test_carte_d_une_annee(entreprises: pd.DataFrame):
    places = carte.positions(entreprises)
    autres, annee = series(carte.options_carte(entreprises, places, annee=2023))
    assert [b["id"] for b in annee["data"]] == ["B"]
    assert [b["id"] for b in autres["data"]] == ["A"]


def test_selection_et_vue(entreprises: pd.DataFrame):
    places = carte.positions(entreprises)
    fenetre = carte.fenetre_autour(7.69, 45.07)
    options = carte.options_carte(entreprises, places, selection="A", fenetre=fenetre)
    assert options["series"][-1]["data"] == [[7.69, 45.07]]
    assert options["dataZoom"][1]["startValue"] == pytest.approx(44.07)
    libre = carte.options_carte(entreprises, places, selection="C")
    assert libre["series"][-1]["data"] == []
    assert "startValue" not in libre["dataZoom"][0]


def test_carte_coloree_par_score(entreprises: pd.DataFrame):
    avec = entreprises.assign(score=[0.9, 0.2, 0.5])
    options = carte.options_carte(avec, carte.positions(avec))
    assert series(options)[1]["data"][0]["value"][2] == 0.9
    assert options["visualMap"]["dimension"] == 2


def test_classement(entreprises: pd.DataFrame):
    assert list(carte.classement(entreprises).index) == ["B", "A"]
    assert list(carte.classement(entreprises, 1).index) == ["B"]


def test_fiche(entreprises: pd.DataFrame):
    contenu = dict(carte.fiche(entreprises.loc["C"]))
    assert contenu["Ville"] == "n.c."
    assert contenu["Année de l'opération"] == "n.c."
    assert contenu["Cible connue"] == "Non"
    assert contenu["Chiffre d'affaires"] == "2 000 000 €"
