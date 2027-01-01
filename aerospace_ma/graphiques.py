"""Options des graphiques de l'onglet Entreprises (exigence E8).

Chaque fonction renvoie le dictionnaire d'options d'un graphique ECharts, affiché
ensuite par ``ui.echart``. Elles se testent sans ouvrir la fenêtre.
"""

from html import escape

import numpy as np
import pandas as pd

from aerospace_ma.indicateurs import COLONNES_BASE, TRANCHES_TAILLE

INDICATEURS_EVOLUTION = {
    "REVENUES": "Chiffre d'affaires (€)",
    "EBITDA": "EBITDA (€)",
    "EBITDA MARGIN": "Marge d'EBITDA",
    "NET PROFIT": "Résultat net (€)",
    "NFP": "Dette nette (€)",
    "ROIC": "ROIC",
}
"""Indicateurs proposés pour la courbe des médianes."""

RATIOS = {
    nom
    for nom in INDICATEURS_EVOLUTION
    if COLONNES_BASE[nom] in ("marge_ebitda", "roic")
}
"""Indicateurs stockés en fractions et affichés en pourcentage."""

LIMITES_CROISSANCE = (-100, 200)
LIMITES_MARGE = (-50, 100)


def nuage(entreprises: pd.DataFrame) -> dict:
    """Croissance du chiffre d'affaires contre marge d'EBITDA, en pourcentage.

    Les points sont colorés par score quand la colonne ``score`` existe, sinon par
    statut de cible. Quelques entreprises au chiffre d'affaires minuscule ont des
    ratios énormes : les axes sont bornés et le nombre de points hors cadre est écrit
    sous le titre.

    Args:
        entreprises: entreprises filtrées.

    Returns:
        Les options du graphique.
    """
    points = entreprises.dropna(subset=["croissance_ca", "marge_ebitda"])
    x = points["croissance_ca"] * 100
    y = points["marge_ebitda"] * 100
    dedans = x.between(*LIMITES_CROISSANCE) & y.between(*LIMITES_MARGE)
    points = points[dedans]
    avec_score = "score" in points.columns

    def donnee(ligne: pd.Series) -> dict:
        valeurs = [
            round(ligne["croissance_ca"] * 100, 1),
            round(ligne["marge_ebitda"] * 100, 1),
        ]
        if avec_score:
            valeurs.append(round(float(ligne["score"]), 3))
        return {"name": escape(str(ligne["nom"])), "value": valeurs}

    if avec_score:
        groupes = {"Entreprises": points}
    else:
        groupes = {
            "Cible connue": points[points["cible"]],
            "Autre": points[~points["cible"]],
        }
    options = {
        "title": {
            "text": "Croissance du CA et marge d'EBITDA",
            "subtext": f"{(~dedans).sum()} point(s) hors cadre",
        },
        # Le nom est déjà échappé : le formateur JavaScript ne le refait pas.
        "tooltip": {
            ":formatter": 'p => p.name + "<br/>Croissance : " + p.value[0] + " %"'
            ' + "<br/>Marge : " + p.value[1] + " %"'
        },
        "grid": {"top": 80, "bottom": 70},
        "legend": {"bottom": 0},
        "xAxis": {
            "name": "Croissance (%)",
            "nameLocation": "middle",
            "nameGap": 28,
            "min": LIMITES_CROISSANCE[0],
            "max": LIMITES_CROISSANCE[1],
        },
        "yAxis": {
            "name": "Marge (%)",
            "min": LIMITES_MARGE[0],
            "max": LIMITES_MARGE[1],
        },
        "series": [
            {
                "name": nom,
                "type": "scatter",
                "symbolSize": 7,
                "data": [donnee(ligne) for _, ligne in groupe.iterrows()],
            }
            for nom, groupe in groupes.items()
        ],
    }
    if avec_score:
        options["visualMap"] = {"min": 0, "max": 1, "dimension": 2, "right": 0}
    return options


def histogramme_scores(entreprises: pd.DataFrame, classes: int = 10) -> dict:
    """Répartition des scores de rachat.

    Args:
        entreprises: entreprises filtrées.
        classes: nombre d'intervalles entre 0 et 1.

    Returns:
        Les options du graphique. Sans colonne ``score``, le titre l'indique.
    """
    scores = entreprises.get("score", pd.Series(dtype=float)).dropna()
    effectifs, bords = np.histogram(scores, bins=classes, range=(0, 1))
    titre = {"text": "Histogramme des scores"}
    if "score" not in entreprises.columns:
        titre["subtext"] = "Disponible quand le modèle aura calculé les scores"
    return {
        "title": titre,
        "tooltip": {},
        "xAxis": {
            "type": "category",
            "data": [f"{a:.1f}–{b:.1f}" for a, b in zip(bords, bords[1:])],
        },
        "yAxis": {"type": "value"},
        "series": [{"type": "bar", "data": effectifs.tolist()}],
    }


def camembert_tailles(entreprises: pd.DataFrame) -> dict:
    """Répartition des entreprises par tranche de taille.

    Args:
        entreprises: entreprises filtrées.

    Returns:
        Les options du graphique, les tailles inconnues formant leur propre part.
    """
    effectifs = entreprises["tranche_taille"].fillna("Inconnue").value_counts()
    ordre = [*TRANCHES_TAILLE, "Inconnue"]
    return {
        "title": {"text": "Tranches de taille"},
        "tooltip": {"formatter": "{b} : {c} ({d} %)"},
        "legend": {"bottom": 0},
        "series": [
            {
                "type": "pie",
                "radius": "55%",
                "label": {"show": False},
                "data": [
                    {"name": nom, "value": int(effectifs[nom])}
                    for nom in ordre
                    if nom in effectifs
                ],
            }
        ],
    }


def evolution_mediane(
    indicateurs: pd.DataFrame, identifiants: pd.Index, indicateur: str
) -> dict:
    """Médiane annuelle d'un indicateur sur les entreprises filtrées.

    Le nombre d'entreprises disponibles change beaucoup d'une année à l'autre : il
    figure dans l'infobulle.

    Args:
        indicateurs: tableau ``indicateurs`` de
            :class:`~aerospace_ma.donnees.Donnees`.
        identifiants: identifiants des entreprises filtrées.
        indicateur: une clé de :data:`INDICATEURS_EVOLUTION`.

    Returns:
        Les options du graphique.
    """
    choisis = indicateurs[
        (indicateurs["indicateur"] == indicateur) & indicateurs["id"].isin(identifiants)
    ]
    resume = choisis.groupby("annee")["valeur"].agg(["median", "size"])
    echelle = 100 if indicateur in RATIOS else 1
    unite = " (%)" if indicateur in RATIOS else ""
    return {
        "title": {
            "text": f"Médiane : {INDICATEURS_EVOLUTION[indicateur]}{unite}",
        },
        "tooltip": {},
        "grid": {"left": 80},
        "xAxis": {"type": "category", "data": [str(a) for a in resume.index]},
        "yAxis": {"type": "value"},
        "series": [
            {
                "type": "line",
                "data": [
                    {
                        "name": f"{annee} ({int(ligne['size'])} entreprises)",
                        "value": round(float(ligne["median"]) * echelle, 2),
                    }
                    for annee, ligne in resume.iterrows()
                ],
            }
        ],
    }
