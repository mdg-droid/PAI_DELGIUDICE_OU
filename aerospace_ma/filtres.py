"""Filtres sur la liste des entreprises (exigences E7, E12, E13 et E14).

Les filtres se cumulent : une entreprise est gardée si elle les passe tous. La liste,
la carte et les graphiques utiliseront la même fonction.
"""

import unicodedata
from dataclasses import dataclass, field

import pandas as pd


@dataclass
class Filtres:
    """Critères choisis par l'utilisateur. Un critère vide ne filtre rien."""

    bornes: dict[str, tuple[float | None, float | None]] = field(default_factory=dict)
    """Par colonne numérique, les bornes basse et haute, comprises (E12).
    ``None`` laisse un côté ouvert."""
    textes: dict[str, str] = field(default_factory=dict)
    """Par colonne de texte, le fragment qu'elle doit contenir (E13)."""
    choix: dict[str, set[object]] = field(default_factory=dict)
    """Par colonne, les valeurs cochées (E14) ou choisies : année de l'opération,
    ville, région (E7)."""


def simplifier(texte: str) -> str:
    """Retire les accents et la casse pour comparer deux textes.

    Args:
        texte: texte saisi ou lu dans la base.

    Examples:
        >>> simplifier("Forlì")
        'forli'

    Returns:
        Le texte en minuscules, sans accent.
    """
    decompose = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in decompose if not unicodedata.combining(c)).casefold()


def filtrer(entreprises: pd.DataFrame, filtres: Filtres) -> pd.DataFrame:
    """Garde les entreprises qui satisfont tous les critères.

    Une valeur inconnue ne satisfait aucun critère posé sur sa colonne.

    Args:
        entreprises: tableau ``entreprises`` de
            :class:`~aerospace_ma.donnees.Donnees`.
        filtres: critères à appliquer.

    Examples:
        >>> table = pd.DataFrame({"nom": ["Alfa", "Beta"], "ca": [1.0, 5.0]})
        >>> filtrer(table, Filtres(bornes={"ca": (2, None)}))["nom"].tolist()
        ['Beta']

    Returns:
        Les lignes retenues, dans leur ordre d'origine.
    """
    garde = pd.Series(True, index=entreprises.index)
    for colonne, (basse, haute) in filtres.bornes.items():
        if basse is not None:
            garde &= (entreprises[colonne] >= basse).fillna(False).astype(bool)
        if haute is not None:
            garde &= (entreprises[colonne] <= haute).fillna(False).astype(bool)
    for colonne, fragment in filtres.textes.items():
        cherche = simplifier(fragment.strip())
        if cherche:
            textes = entreprises[colonne].fillna("").astype(str).map(simplifier)
            garde &= textes.str.contains(cherche, regex=False)
    for colonne, valeurs in filtres.choix.items():
        if valeurs:
            garde &= entreprises[colonne].isin(list(valeurs))
    return entreprises[garde]
