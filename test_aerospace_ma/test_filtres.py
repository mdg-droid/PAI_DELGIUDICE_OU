import pandas as pd
import pytest

from aerospace_ma.filtres import Filtres, filtrer


@pytest.fixture
def entreprises() -> pd.DataFrame:
    """Entreprises fictives."""
    return pd.DataFrame(
        {
            "nom": ["Alfa Aero", "Beta Spazio", "Gamma Avio"],
            "ville": ["Forlì", "Torino", pd.NA],
            "region": ["Emilia-Romagna", "Piemonte", pd.NA],
            "chiffre_affaires": [1e6, 5e6, float("nan")],
            "cible": [True, False, False],
            "annee_operation": pd.array([2022, pd.NA, pd.NA], dtype="Int64"),
        }
    )


def noms(table: pd.DataFrame, filtres: Filtres) -> list[str]:
    return filtrer(table, filtres)["nom"].tolist()


def test_sans_critere(entreprises: pd.DataFrame):
    vides = Filtres(textes={"nom": "  "}, choix={"region": set()})
    assert len(filtrer(entreprises, vides)) == 3


def test_bornes_comprises_et_valeurs_inconnues(entreprises: pd.DataFrame):
    bornes = Filtres(bornes={"chiffre_affaires": (1e6, 5e6)})
    assert noms(entreprises, bornes) == ["Alfa Aero", "Beta Spazio"]
    haute = Filtres(bornes={"chiffre_affaires": (None, 2e6)})
    assert noms(entreprises, haute) == ["Alfa Aero"]
    annees = Filtres(bornes={"annee_operation": (2020, None)})
    assert noms(entreprises, annees) == ["Alfa Aero"]


@pytest.mark.parametrize(
    "colonne, fragment, attendu",
    [
        ("nom", "SPAZIO", ["Beta Spazio"]),
        ("ville", "forli", ["Alfa Aero"]),
        ("ville", "(", []),
    ],
)
def test_texte_contenu(
    entreprises: pd.DataFrame, colonne: str, fragment: str, attendu: list[str]
):
    assert noms(entreprises, Filtres(textes={colonne: fragment})) == attendu


@pytest.mark.parametrize(
    "colonne, valeurs, attendu",
    [
        ("cible", {False}, ["Beta Spazio", "Gamma Avio"]),
        ("region", {"Piemonte", "Emilia-Romagna"}, ["Alfa Aero", "Beta Spazio"]),
        ("ville", {"Torino"}, ["Beta Spazio"]),
        ("annee_operation", {2022}, ["Alfa Aero"]),
    ],
)
def test_cases_cochees(
    entreprises: pd.DataFrame,
    colonne: str,
    valeurs: set[object],
    attendu: list[str],
):
    assert noms(entreprises, Filtres(choix={colonne: valeurs})) == attendu


def test_les_criteres_se_cumulent(entreprises: pd.DataFrame):
    filtres = Filtres(textes={"nom": "a"}, choix={"cible": {False}})
    filtres.bornes["chiffre_affaires"] = (0, None)
    assert noms(entreprises, filtres) == ["Beta Spazio"]
