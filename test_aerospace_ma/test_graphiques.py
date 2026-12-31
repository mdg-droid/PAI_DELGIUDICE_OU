import pandas as pd
import pytest

from aerospace_ma import graphiques


@pytest.fixture
def entreprises() -> pd.DataFrame:
    """Entreprises fictives, la troisième hors cadre."""
    return pd.DataFrame(
        {
            "nom": ["Alfa <b>", "Beta", "Gamma"],
            "cible": [True, False, False],
            "croissance_ca": [0.1, 0.2, 50.0],
            "marge_ebitda": [0.3, 0.1, 0.1],
            "tranche_taille": ["Grande (> 50 M€)", "Micro (≤ 2 M€)", pd.NA],
        }
    )


def test_nuage_borne_les_axes(entreprises: pd.DataFrame):
    options = graphiques.nuage(entreprises)
    cibles, autres = options["series"]
    assert cibles["data"] == [{"name": "Alfa &lt;b&gt;", "value": [10.0, 30.0]}]
    assert len(autres["data"]) == 1
    assert options["title"]["subtext"] == "1 point(s) hors cadre"


def test_nuage_colore_par_score(entreprises: pd.DataFrame):
    options = graphiques.nuage(entreprises.assign(score=[0.9, 0.2, 0.1]))
    assert options["series"][0]["data"][0]["value"] == [10.0, 30.0, 0.9]
    assert options["visualMap"]["dimension"] == 2


def test_histogramme(entreprises: pd.DataFrame):
    sans = graphiques.histogramme_scores(entreprises)
    assert "subtext" in sans["title"]
    avec = graphiques.histogramme_scores(entreprises.assign(score=[0.05, 1.0, 0.07]))
    assert avec["series"][0]["data"] == [2, 0, 0, 0, 0, 0, 0, 0, 0, 1]


def test_camembert(entreprises: pd.DataFrame):
    parts = graphiques.camembert_tailles(entreprises)["series"][0]["data"]
    assert [p["name"] for p in parts] == [
        "Micro (≤ 2 M€)",
        "Grande (> 50 M€)",
        "Inconnue",
    ]


def test_evolution_mediane_des_entreprises_filtrees():
    indicateurs = pd.DataFrame(
        {
            "id": ["A", "B", "C", "A"],
            "indicateur": ["ROIC"] * 4,
            "annee": [2022, 2022, 2022, 2023],
            "valeur": [0.1, 0.3, 9.0, 0.2],
        }
    )
    options = graphiques.evolution_mediane(indicateurs, pd.Index(["A", "B"]), "ROIC")
    assert options["xAxis"]["data"] == ["2022", "2023"]
    assert [p["value"] for p in options["series"][0]["data"]] == [20.0, 20.0]
