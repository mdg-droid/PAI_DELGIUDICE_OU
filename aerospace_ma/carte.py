"""Calculs et options de la carte d'Italie (exigences E2 à E5).

La carte est un graphique ECharts ordinaire : la longitude en abscisse, la latitude en
ordonnée, et le contour du pays tracé à partir d'un fichier local. Aucune tuile ni
service externe n'est appelé.
"""

import json
from functools import lru_cache
from html import escape
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

FICHIER_CONTOUR = Path(__file__).with_name("italie.json")

LONGITUDES = (6.3, 18.8)
LATITUDES = (35.3, 47.3)
"""Étendue de la carte, îles comprises."""

RAYON_RECHERCHE = 1.0
"""Demi-hauteur, en degrés, de la vue centrée sur une entreprise."""

ECARTEMENT = 0.012
"""Distance, en degrés, entre deux entreprises d'une même ville."""


REPERES = {
    "Torino": (7.69, 45.07),
    "Milano": (9.19, 45.46),
    "Genova": (8.93, 44.41),
    "Venezia": (12.33, 45.44),
    "Bologna": (11.34, 44.49),
    "Firenze": (11.25, 43.77),
    "Roma": (12.48, 41.89),
    "Napoli": (14.25, 40.84),
    "Bari": (16.87, 41.12),
    "Palermo": (13.36, 38.12),
    "Catania": (15.09, 37.50),
    "Cagliari": (9.11, 39.22),
}
"""Grandes villes nommées sur la carte pour se repérer après un zoom."""


@lru_cache
def lire_contour() -> list[list[list[float]]]:
    """Lit les anneaux ``[longitude, latitude]`` qui dessinent l'Italie."""
    return json.loads(FICHIER_CONTOUR.read_text(encoding="utf-8"))


def montant(valeur: Any) -> str:
    """Écrit un montant en euros, ou « n.c. » s'il est inconnu.

    Examples:
        >>> montant(1234567.0), montant(float("nan"))
        ('1 234 567 €', 'n.c.')
    """
    if pd.isna(valeur):
        return "n.c."
    return f"{valeur:,.0f} €".replace(",", " ")


def pourcentage(valeur: Any) -> str:
    """Écrit une fraction en pourcentage, ou « n.c. » si elle est inconnue.

    Examples:
        >>> pourcentage(0.125), pourcentage(pd.NA)
        ('12,5 %', 'n.c.')
    """
    if pd.isna(valeur):
        return "n.c."
    return f"{100 * valeur:.1f} %".replace(".", ",")


def positions(entreprises: pd.DataFrame) -> pd.DataFrame:
    """Place chaque entreprise près de la ville de son siège.

    Les entreprises d'une même ville ont les mêmes coordonnées : elles sont réparties
    en spirale autour du centre pour que chaque bulle reste visible et cliquable.

    Args:
        entreprises: toutes les entreprises, pour que les places ne changent pas quand
            on filtre.

    Returns:
        Les colonnes ``x`` (longitude) et ``y`` (latitude), sans les entreprises dont
        la ville n'est pas située.
    """
    situees = entreprises.dropna(subset=["latitude", "longitude"])
    rang = situees.groupby(["latitude", "longitude"]).cumcount()
    rayon = ECARTEMENT * np.sqrt(rang)
    angle = rang * np.pi * (3 - np.sqrt(5))
    cosinus = np.cos(np.radians(situees["latitude"]))
    return pd.DataFrame(
        {
            "x": situees["longitude"] + rayon * np.cos(angle) / cosinus,
            "y": situees["latitude"] + rayon * np.sin(angle),
        }
    )


def taille_bulle(chiffre_affaires: float) -> float:
    """Diamètre d'une bulle en pixels, sur une échelle logarithmique.

    Les chiffres d'affaires vont de quelques euros à plusieurs milliards : une échelle
    proportionnelle rendrait presque toutes les bulles invisibles.

    Examples:
        >>> taille_bulle(1e6), taille_bulle(1e8), taille_bulle(float("nan"))
        (14.0, 24.0, 4.0)
    """
    if not chiffre_affaires > 0:
        return 4.0
    return round(float(max(4.0, 4 + 5 * (np.log10(chiffre_affaires) - 4))), 1)


def infobulle(ligne: pd.Series) -> str:
    """Texte affiché au survol : nom, ville, chiffre d'affaires et score."""
    ville = "n.c." if pd.isna(ligne["ville"]) else str(ligne["ville"])
    return "<br/>".join(
        [
            f"<b>{escape(str(ligne['nom']))}</b>",
            escape(ville),
            f"CA : {montant(ligne['chiffre_affaires'])}",
            f"Score : {pourcentage(ligne.get('score', np.nan))}",
        ]
    )


def fenetre_autour(
    longitude: float, latitude: float
) -> tuple[tuple[float, float], tuple[float, float]]:
    """Vue centrée sur un point, avec les mêmes proportions que la carte entière."""
    demi_largeur = (
        RAYON_RECHERCHE
        * (LONGITUDES[1] - LONGITUDES[0])
        / (LATITUDES[1] - LATITUDES[0])
    )
    return (
        (longitude - demi_largeur, longitude + demi_largeur),
        (latitude - RAYON_RECHERCHE, latitude + RAYON_RECHERCHE),
    )


def options_carte(
    entreprises: pd.DataFrame,
    places: pd.DataFrame,
    annee: int | None = None,
    selection: str | None = None,
    fenetre: tuple[tuple[float, float], tuple[float, float]] | None = None,
) -> dict:
    """Options ECharts de la carte.

    Args:
        entreprises: entreprises filtrées.
        places: résultat de :func:`positions` sur toutes les entreprises.
        annee: si elle est donnée, seules les opérations de cette année sont mises en
            avant et les autres entreprises sont estompées.
        selection: identifiant de l'entreprise à entourer, même si elle est filtrée.
        fenetre: vue à imposer ; ``None`` garde le zoom choisi par l'utilisateur.

    Returns:
        Les options du graphique.
    """
    visibles = entreprises.join(places, how="inner")
    if annee is None:
        en_avant = visibles["cible"].astype(bool)
        noms = ("Autre", "Cible connue")
    else:
        en_avant = visibles["annee_operation"].eq(annee).fillna(False).astype(bool)
        noms = ("Autre", f"Opération en {annee}")
    avec_score = "score" in visibles.columns

    def bulle(identifiant: str, ligne: pd.Series) -> dict:
        valeurs = [round(float(ligne["x"]), 4), round(float(ligne["y"]), 4)]
        if avec_score:
            valeurs.append(round(float(ligne["score"]), 3))
        return {
            "id": identifiant,
            "value": valeurs,
            "symbolSize": taille_bulle(ligne["chiffre_affaires"]),
            "info": infobulle(ligne),
        }

    contours = [
        {
            "type": "line",
            "data": anneau,
            "showSymbol": False,
            "silent": True,
            "lineStyle": {"color": "#999", "width": 1},
        }
        for anneau in lire_contour()
    ]
    reperes = {
        "type": "scatter",
        "symbolSize": 3,
        "silent": True,
        "itemStyle": {"color": "#777"},
        "label": {
            "show": True,
            "formatter": "{b}",
            "position": "right",
            "color": "#777",
        },
        "data": [{"name": v, "value": list(p)} for v, p in REPERES.items()],
    }
    styles = (
        {"color": "#5b8fd1", "opacity": 0.55 if annee is None else 0.15},
        {"color": "#d62728", "opacity": 0.85},
    )
    nuages = []
    for nom, groupe, style in zip(
        noms, (visibles[~en_avant], visibles[en_avant]), styles
    ):
        if avec_score and annee is None:
            style = {"opacity": 0.8}
            if nom == noms[1]:
                style |= {"borderColor": "#000", "borderWidth": 1.5}
        nuages.append(
            {
                "name": nom,
                "type": "scatter",
                "itemStyle": style,
                "data": [bulle(str(i), ligne) for i, ligne in groupe.iterrows()],
            }
        )
    entouree = []
    if selection in places.index:
        entouree = [places.loc[[selection], ["x", "y"]].to_numpy()[0].tolist()]
    repere = {
        "type": "scatter",
        "symbol": "circle",
        "symbolSize": 40,
        "itemStyle": {"color": "transparent", "borderColor": "#000", "borderWidth": 2},
        "silent": True,
        "data": entouree,
    }

    zooms = []
    for axe, cle in enumerate(("xAxisIndex", "yAxisIndex")):
        zoom = {"type": "inside", cle: 0, "filterMode": "none"}
        if fenetre is not None:
            zoom["startValue"], zoom["endValue"] = fenetre[axe]
        zooms.append(zoom)

    options = {
        "animation": False,
        "grid": {"left": 5, "top": 40, "width": 470, "height": 607},
        "legend": {"top": 0, "data": list(noms)},
        "tooltip": {":formatter": "p => p.data.info"},
        "xAxis": {"min": LONGITUDES[0], "max": LONGITUDES[1], "show": False},
        "yAxis": {"min": LATITUDES[0], "max": LATITUDES[1], "show": False},
        "dataZoom": zooms,
        "series": [*contours, reperes, *nuages, repere],
    }
    if avec_score and annee is None:
        options["visualMap"] = {
            "min": 0,
            "max": 1,
            "dimension": 2,
            "seriesIndex": [len(contours) + 1, len(contours) + 2],
            "inRange": {"color": ["#2c7bb6", "#ffffbf", "#d7191c"]},
            "right": 0,
            "text": ["Score 100 %", "0 %"],
        }
    return options


def classement(entreprises: pd.DataFrame, nombre: int = 15) -> pd.DataFrame:
    """Les plus grandes opérations, classées par chiffre d'affaires de la cible.

    La base ne contient pas le montant des opérations : le chiffre d'affaires de
    l'entreprise rachetée en tient lieu.

    Args:
        entreprises: entreprises filtrées.
        nombre: longueur du classement.

    Returns:
        Les cibles au plus grand chiffre d'affaires, de la plus grande à la plus
        petite.
    """
    cibles = entreprises[entreprises["cible"].astype(bool)]
    return cibles.dropna(subset=["chiffre_affaires"]).nlargest(
        nombre, "chiffre_affaires"
    )


def fiche(ligne: Any) -> list[tuple[str, str]]:
    """Les indicateurs clés d'une entreprise, prêts à afficher (E4)."""
    annee = ligne["annee_operation"]
    return [
        ("Ville", "n.c." if pd.isna(ligne["ville"]) else str(ligne["ville"])),
        ("Comptes de l'année", ecrire_annee(ligne["annee_comptes"])),
        ("Chiffre d'affaires", montant(ligne["chiffre_affaires"])),
        ("EBITDA", montant(ligne["ebitda"])),
        ("Marge d'EBITDA", pourcentage(ligne["marge_ebitda"])),
        ("Résultat net", montant(ligne["resultat_net"])),
        ("Croissance du CA", pourcentage(ligne["croissance_ca"])),
        ("Score de rachat", pourcentage(ligne.get("score", np.nan))),
        ("Cible connue", "Oui" if ligne["cible"] else "Non"),
        ("Année de l'opération", ecrire_annee(annee)),
    ]


def ecrire_annee(annee: Any) -> str:
    """Écrit une année sans décimale, ou « n.c. »."""
    return "n.c." if pd.isna(annee) else str(int(annee))
