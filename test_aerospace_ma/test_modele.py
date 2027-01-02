import numpy as np
import pandas as pd
import pytest

from aerospace_ma import modele
from aerospace_ma.donnees import Donnees, extraire_indicateurs
from aerospace_ma.onglet_modele import (
    comptes_des_entreprises,
    lignes_mesures,
    options_precision_rappel,
    options_roc,
    tableau_saisie,
)


@pytest.fixture(scope="module")
def donnees() -> Donnees:
    """200 entreprises fictives ; les 60 cibles ont un EBITDA plus élevé."""
    hasard = np.random.default_rng(1)
    ids = [f"F{i:03d}" for i in range(200)]
    cible = [i < 60 for i in range(200)]
    entreprises = pd.DataFrame(
        {
            "nom": [f"Fictive {i}" for i in ids],
            "ville": "Torino",
            "cible": cible,
            "annee_operation": pd.array(
                [2023 + i % 3 if c else pd.NA for i, c in enumerate(cible)],
                dtype="Int64",
            ),
        },
        index=pd.Index(ids, name="id"),
    )
    lignes = []
    for identifiant, rachetee in zip(ids, cible, strict=True):
        for annee in (2021, 2022, 2023, 2024):
            lignes.append((identifiant, "REVENUES", annee, hasard.uniform(1e6, 2e6)))
            lignes.append(
                (identifiant, "EBITDA", annee, hasard.normal(3e5 if rachetee else 1e5))
            )
    indicateurs = pd.DataFrame(lignes, columns=["id", "indicateur", "annee", "valeur"])
    return Donnees(entreprises, indicateurs)


@pytest.fixture(scope="module")
def jeu(donnees: Donnees) -> tuple[pd.DataFrame, pd.Series]:
    return modele.preparer(donnees)


def test_symbole_delta_perdu_a_l_export():
    brut = pd.DataFrame(
        {"id": ["A"], "(?WC) 2021": [None], "(∆WC) 2021": ["€1,00"], "? Debt 2022": "2"}
    )
    assert extraire_indicateurs(brut)["indicateur"].tolist() == ["(∆WC)", "∆ Debt"]


def test_dates_reference():
    entreprises = pd.DataFrame(
        {
            "cible": [True, True, True, False],
            "annee_operation": pd.array([2023, 2019, pd.NA, pd.NA], dtype="Int64"),
        },
        index=pd.Index(["recente", "ancienne", "sans_date", "autre"], name="id"),
    )
    reference = modele.dates_reference(entreprises)
    assert reference.to_dict() == {"autre": 2023.0, "recente": 2023.0}


def test_aucune_donnee_posterieure_a_l_operation():
    indicateurs = pd.DataFrame(
        {
            "id": ["A"] * 4 + ["B"],
            "indicateur": ["REVENUES", "REVENUES", "REVENUES", "yoy % Sales", "EBIT"],
            "annee": [2021, 2022, 2023, 2022, 2025],
            "valeur": [1.0, 2.0, 3.0, 4.0, 5.0],
        }
    )
    x = modele.variables(indicateurs, pd.Series({"A": 2023.0, "B": 2026.0}))
    # L'année de l'opération est exclue, et B n'a rien dans la fenêtre.
    assert x.index.tolist() == ["A"]
    assert x.at["A", "REVENUES"] == 2.0
    assert list(x.columns) == list(modele.POSTES)


def test_une_ligne_par_entreprise(jeu):
    x, y = jeu
    assert x.index.is_unique
    assert (x.index == y.index).all()
    assert int(y.sum()) == 60


@pytest.mark.parametrize("nom", modele.MODELES)
def test_entrainer(nom, jeu):
    x, y = jeu
    resultat = modele.entrainer(nom, x, y)
    # Les trois groupes sont disjoints et couvrent tout.
    assert sum(total for total, _ in resultat.effectifs.values()) == len(x)
    assert resultat.matrice.sum() == resultat.effectifs["test"][0]
    assert resultat.mesures["auc_roc"] > 0.7
    probabilites = resultat.probabilite(x)
    assert ((probabilites >= 0) & (probabilites <= 1)).all()
    assert options_roc(resultat)["series"][0]["data"][-1] == [1.0, 1.0]
    assert options_precision_rappel(resultat)["series"][1]["data"][0][1] < 0.5
    repetitions = modele.stabilite(nom, x, y, graines=(1, 2))
    assert list(repetitions.index) == ["médiane", "min", "max"]
    assert len(lignes_mesures(resultat, repetitions)) == 4


def test_entrainer_refuse(jeu):
    x, y = jeu
    with pytest.raises(ValueError, match="inconnu"):
        modele.entrainer("Forêt", x, y)
    with pytest.raises(ValueError, match="Pas assez"):
        modele.entrainer("XGBoost", x, y * 0)


def test_saisie_et_preremplissage(donnees):
    ligne = tableau_saisie({"REVENUES": 1e6, "ROIC": 5})
    assert ligne.at[0, "ROIC"] == pytest.approx(0.05)
    comptes = comptes_des_entreprises(donnees)
    # F000 est rachetée en 2023 : ses comptes 2023 et 2024 ne sont pas proposés.
    revenus = donnees.indicateurs.query(
        "id == 'F000' and indicateur == 'REVENUES' and annee == 2022"
    )["valeur"].iloc[0]
    assert comptes.at["F000", "REVENUES"] == revenus
