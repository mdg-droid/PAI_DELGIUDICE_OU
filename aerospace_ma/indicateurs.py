"""Indicateurs d'une entreprise sur sa dernière année de comptes (exigence E6).

Tous les montants d'une entreprise viennent de la même année : la plus récente pour
laquelle son chiffre d'affaires est connu.
"""

import numpy as np
import pandas as pd

TRANCHES_TAILLE = {
    "Micro (≤ 2 M€)": 2e6,
    "Petite (2 à 10 M€)": 10e6,
    "Moyenne (10 à 50 M€)": 50e6,
    "Grande (> 50 M€)": np.inf,
}
"""Tranches de taille et leur chiffre d'affaires maximal en euros, borne comprise.

Les seuils sont ceux de la définition européenne des PME (recommandation 2003/361/CE),
limitée ici au chiffre d'affaires.
"""

COLONNES_BASE = {
    "REVENUES": "chiffre_affaires",
    "EBITDA": "ebitda",
    "EBITDA MARGIN": "marge_ebitda",
    "NET PROFIT": "resultat_net",
    "NFP": "dette_nette",
    "ROIC": "roic",
    "Operating Revenues (Turnover)": "produits_exploitation",
}
"""Indicateurs lus dans la base, associés au nom de colonne utilisé ensuite."""


def classer_taille(chiffres_affaires: pd.Series) -> pd.Series:
    """Range chaque chiffre d'affaires dans une tranche de taille.

    Args:
        chiffres_affaires: chiffres d'affaires en euros.

    Examples:
        >>> classer_taille(pd.Series([2e6, 2e6 + 1, 80e6])).tolist()
        ['Micro (≤ 2 M€)', 'Petite (2 à 10 M€)', 'Grande (> 50 M€)']

    Returns:
        Les noms de tranche, manquants si le chiffre d'affaires est inconnu.
    """
    tranches = pd.cut(
        chiffres_affaires,
        bins=[-np.inf, *TRANCHES_TAILLE.values()],
        labels=list(TRANCHES_TAILLE),
    )
    return tranches.astype("string")


def calculer_indicateurs(indicateurs: pd.DataFrame) -> pd.DataFrame:
    """Résume les comptes de chaque entreprise en une ligne.

    La marge d'EBITDA de la base est rapportée aux produits d'exploitation ; elle est
    recalculée de la même façon quand elle manque. La dette nette rapportée à l'EBITDA
    n'a pas de sens si l'EBITDA est négatif ou nul : elle est alors manquante. La
    croissance compare le chiffre d'affaires à celui de l'année précédente.

    Args:
        indicateurs: tableau ``indicateurs`` de
            :class:`~aerospace_ma.donnees.Donnees`.

    Returns:
        Un tableau indexé par ``id`` avec ``annee_comptes``, ``chiffre_affaires``,
        ``ebitda``, ``marge_ebitda``, ``resultat_net``, ``dette_nette``,
        ``dette_nette_ebitda``, ``roic``, ``croissance_ca`` et ``tranche_taille``.
    """
    annuel = (
        indicateurs.pivot_table(
            index=["id", "annee"],
            columns="indicateur",
            values="valeur",
            aggfunc="first",
        )
        .reindex(columns=list(COLONNES_BASE))
        .rename(columns=COLONNES_BASE)
    )
    connus = annuel.dropna(subset=["chiffre_affaires"]).reset_index()
    dernier = connus.sort_values("annee").groupby("id").tail(1).set_index("id")

    precedentes = pd.MultiIndex.from_arrays([dernier.index, dernier["annee"] - 1])
    avant = annuel["chiffre_affaires"].reindex(precedentes).to_numpy()
    avant = pd.Series(avant, index=dernier.index).replace(0, np.nan)

    produits = dernier["produits_exploitation"]
    marge = dernier["ebitda"] / produits.where(produits > 0)
    ebitda_positif = dernier["ebitda"].where(dernier["ebitda"] > 0)

    resultat = dernier.drop(columns="produits_exploitation").rename(
        columns={"annee": "annee_comptes"}
    )
    resultat["marge_ebitda"] = resultat["marge_ebitda"].fillna(marge)
    resultat["dette_nette_ebitda"] = resultat["dette_nette"] / ebitda_positif
    resultat["croissance_ca"] = (resultat["chiffre_affaires"] - avant) / avant.abs()
    resultat["tranche_taille"] = classer_taille(resultat["chiffre_affaires"])
    resultat.columns.name = None
    return resultat
