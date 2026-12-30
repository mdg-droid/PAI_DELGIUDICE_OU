import pandas as pd
import pytest

from aerospace_ma.indicateurs import calculer_indicateurs, classer_taille


def comptes(valeurs: list[tuple[str, str, int, float]]) -> pd.DataFrame:
    return pd.DataFrame(valeurs, columns=["id", "indicateur", "annee", "valeur"])


def test_derniere_annee_et_ratios():
    resume = calculer_indicateurs(
        comptes(
            [
                ("A", "REVENUES", 2022, 100.0),
                ("A", "REVENUES", 2023, 150.0),
                ("A", "EBITDA", 2023, 30.0),
                ("A", "NFP", 2023, 60.0),
                ("A", "Operating Revenues (Turnover)", 2023, 200.0),
                # Sans chiffre d'affaires, 2024 n'est pas l'année retenue.
                ("A", "EBITDA", 2024, 99.0),
            ]
        )
    )
    assert resume.at["A", "annee_comptes"] == 2023
    assert resume.at["A", "croissance_ca"] == pytest.approx(0.5)
    assert resume.at["A", "marge_ebitda"] == pytest.approx(0.15)
    assert resume.at["A", "dette_nette_ebitda"] == pytest.approx(2)


def test_la_marge_de_la_base_est_gardee():
    resume = calculer_indicateurs(
        comptes(
            [
                ("A", "REVENUES", 2023, 100.0),
                ("A", "EBITDA", 2023, 30.0),
                ("A", "EBITDA MARGIN", 2023, 0.25),
                ("A", "Operating Revenues (Turnover)", 2023, 100.0),
            ]
        )
    )
    assert resume.loc["A", "marge_ebitda"] == 0.25


@pytest.mark.parametrize("ebitda", [0.0, -5.0])
def test_dette_sur_ebitda_negatif_ou_nul_est_manquante(ebitda: float):
    resume = calculer_indicateurs(
        comptes(
            [
                ("A", "REVENUES", 2023, 100.0),
                ("A", "EBITDA", 2023, ebitda),
                ("A", "NFP", 2023, 60.0),
            ]
        )
    )
    assert resume["dette_nette_ebitda"].isna().all()


@pytest.mark.parametrize("annee, avant", [(2021, 100.0), (2022, 0.0)])
def test_croissance_inconnue(annee: int, avant: float):
    """Il faut l'année juste précédente, avec un chiffre d'affaires non nul."""
    resume = calculer_indicateurs(
        comptes([("A", "REVENUES", annee, avant), ("A", "REVENUES", 2023, 150.0)])
    )
    assert resume["croissance_ca"].isna().all()


def test_taille_inconnue():
    assert classer_taille(pd.Series([float("nan")])).isna().all()
