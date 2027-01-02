"""Onglet « Modèle » : évaluation des deux modèles et saisie d'une entreprise (E9, E10).

Les calculs sont dans :mod:`aerospace_ma.modele` ; ce module ne fait que l'affichage.
"""

from typing import Any, cast

import numpy as np
import pandas as pd
from nicegui import ui

from aerospace_ma import modele
from aerospace_ma.donnees import Donnees

EXPLICATION = (
    "Les comptes utilisés précèdent l'année de l'opération. Les résultats portent sur "
    "des entreprises absentes de l'apprentissage. La probabilité est relative à cette "
    "base : elle aide à comparer des entreprises, ce n'est pas une prévision fiable."
)

MESURES = {
    "auc_roc": "Aire sous la courbe ROC",
    "auc_pr": "Aire sous la courbe précision-rappel",
    "precision": "Précision",
    "rappel": "Rappel",
}


def nombre(valeur: float) -> str:
    """Écrit une mesure avec deux décimales, à la française.

    Args:
        valeur: nombre entre 0 et 1.

    Examples:
        >>> nombre(0.7421)
        '0,74'

    Returns:
        Le texte à afficher.
    """
    return f"{valeur:.2f}".replace(".", ",")


def lignes_mesures(resultat: modele.Modele, repetitions: pd.DataFrame) -> list[dict]:
    """Prépare le tableau des mesures.

    Args:
        resultat: modèle évalué sur un découpage.
        repetitions: résultat de :func:`aerospace_ma.modele.stabilite`.

    Returns:
        Une ligne par mesure de :data:`MESURES`.
    """
    tableau = cast("dict[str, dict[str, float]]", repetitions.to_dict())
    return [
        {
            "mesure": titre,
            "test": nombre(resultat.mesures[cle]),
            "mediane": nombre(tableau[cle]["médiane"]),
            "etendue": f"{nombre(tableau[cle]['min'])} à {nombre(tableau[cle]['max'])}",
        }
        for cle, titre in MESURES.items()
    ]


def _courbe(
    titre: str,
    axes: tuple[str, str],
    points: tuple[np.ndarray, np.ndarray],
    hasard: list[list[float]],
) -> dict:
    """Options ECharts d'une courbe comparée à un classement au hasard."""
    return {
        "title": {"text": titre, "left": "center"},
        "grid": {"left": 55, "right": 20, "bottom": 50},
        "xAxis": {
            "type": "value",
            "name": axes[0],
            "nameLocation": "middle",
            "nameGap": 28,
            "min": 0,
            "max": 1,
        },
        "yAxis": {"type": "value", "name": axes[1], "min": 0, "max": 1},
        "series": [
            {
                "type": "line",
                "name": "Modèle",
                "showSymbol": False,
                "data": [[float(x), float(y)] for x, y in zip(*points, strict=True)],
            },
            {
                "type": "line",
                "name": "Hasard",
                "showSymbol": False,
                "lineStyle": {"type": "dashed", "color": "#999"},
                "data": hasard,
            },
        ],
    }


def options_roc(resultat: modele.Modele) -> dict:
    """Courbe ROC des données de test.

    Args:
        resultat: modèle évalué.

    Returns:
        Les options ECharts.
    """
    return _courbe(
        "Courbe ROC",
        ("Faux positifs", "Vrais positifs"),
        resultat.roc,
        [[0, 0], [1, 1]],
    )


def options_precision_rappel(resultat: modele.Modele) -> dict:
    """Courbe précision-rappel des données de test.

    Args:
        resultat: modèle évalué.

    Returns:
        Les options ECharts. La ligne « hasard » est la proportion de cibles.
    """
    total, cibles = resultat.effectifs["test"]
    part = cibles / total
    return _courbe(
        "Courbe précision-rappel",
        ("Rappel", "Précision"),
        resultat.precision_rappel,
        [[0, part], [1, part]],
    )


def tableau_saisie(valeurs: dict[str, float | None]) -> pd.DataFrame:
    """Transforme les champs saisis en une ligne de variables.

    Args:
        valeurs: par poste, la valeur saisie ; les pourcentages sont en points.

    Examples:
        >>> ligne = tableau_saisie({"ROE": 12.0, "REVENUES": 5e6, "EBIT": None})
        >>> float(ligne.at[0, "ROE"]), bool(ligne["EBIT"].isna().all())
        (0.12, True)

    Returns:
        Un tableau d'une ligne avec les colonnes :data:`~aerospace_ma.modele.POSTES`.
    """
    ligne = pd.DataFrame([valeurs]).reindex(columns=list(modele.POSTES))
    ligne = ligne.astype("float64")
    for poste in modele.POSTES_EN_POURCENT:
        ligne[poste] = ligne[poste] / 100
    return ligne


def comptes_des_entreprises(donnees: Donnees) -> pd.DataFrame:
    """Comptes servant à préremplir la saisie.

    Args:
        donnees: base chargée.

    Returns:
        Les variables de chaque entreprise, avant l'opération pour les cibles, dans les
        unités de la saisie.
    """
    entreprises = donnees.entreprises
    reference = (
        entreprises["annee_operation"].astype("float64").where(entreprises["cible"])
    )
    reference = reference.fillna(float("inf"))
    comptes = modele.variables(donnees.indicateurs, reference)
    for poste in modele.POSTES_EN_POURCENT:
        comptes[poste] = comptes[poste] * 100
    return comptes


class OngletModele:
    """Choix du modèle, résultats sur les données de test et saisie d'une entreprise."""

    def __init__(self, donnees: Donnees) -> None:
        self.donnees = donnees
        self.resultats: dict[str, tuple[modele.Modele, pd.DataFrame]] = {}
        self.choix = ui.toggle(
            list(modele.MODELES), value=modele.MODELES[1], on_change=self.afficher
        )
        ui.label(EXPLICATION).classes("text-sm text-gray-600 max-w-3xl")
        self.zone = ui.column().classes("w-full")
        self.champs: dict[str, ui.number] = {}
        self._construire_saisie()

    def _construire_saisie(self) -> None:
        ui.label("Saisir les comptes d'une entreprise").classes("text-lg mt-6")
        self.comptes = comptes_des_entreprises(self.donnees)
        noms = self.donnees.entreprises.loc[self.comptes.index]
        options = {
            identifiant: f"{ligne['nom']} ({ligne['ville']})"
            for identifiant, ligne in noms.sort_values("nom").iterrows()
        }
        ui.select(
            options,
            label="Préremplir avec une entreprise de la base",
            with_input=True,
            on_change=lambda e: self.preremplir(e.value),
        ).classes("w-96")
        ui.label(
            "Montants en euros, marges et rentabilités en %, NFP / EBITDA en ratio. "
            "Un champ vide est une donnée manquante."
        ).classes("text-sm text-gray-600")
        with ui.grid(columns=3).classes("w-full gap-x-4 gap-y-0"):
            for poste in modele.POSTES:
                unite = " (%)" if poste in modele.POSTES_EN_POURCENT else ""
                self.champs[poste] = ui.number(poste + unite).props("dense clearable")
        with ui.row().classes("items-center mt-2"):
            ui.button("Calculer la probabilité", on_click=self.calculer)
            ui.button("Vider", on_click=lambda: self.preremplir(None)).props("flat")
            self.reponse = ui.label().classes("text-lg")

    def preremplir(self, identifiant: Any) -> None:
        """Recopie les comptes d'une entreprise, ou vide les champs."""
        comptes: dict[Any, Any] = {}
        if identifiant is not None:
            ligne = cast(pd.Series, self.comptes.loc[identifiant])
            comptes = ligne.dropna().to_dict()
        for poste, champ in self.champs.items():
            champ.set_value(round(comptes[poste], 2) if poste in comptes else None)
        self.reponse.set_text("")

    def _resultat(self) -> tuple[modele.Modele, pd.DataFrame]:
        """Entraîne le modèle choisi la première fois, puis le garde en mémoire."""
        nom = str(self.choix.value)
        if nom not in self.resultats:
            x, y = modele.preparer(self.donnees)
            self.resultats[nom] = (
                modele.entrainer(nom, x, y),
                modele.stabilite(nom, x, y),
            )
        return self.resultats[nom]

    def afficher(self) -> None:
        """Affiche la matrice de confusion, les mesures et les courbes."""
        self.zone.clear()
        self.reponse.set_text("")
        with self.zone:
            try:
                resultat, repetitions = self._resultat()
            except ValueError as erreur:
                ui.label(str(erreur))
                return
            effectifs = " · ".join(
                f"{groupe} : {total} entreprises dont {cibles} cibles"
                for groupe, (total, cibles) in resultat.effectifs.items()
            )
            ui.label(effectifs).classes("text-sm")
            with ui.row().classes("items-start gap-8"):
                self._matrice(resultat)
                ui.table(
                    columns=[
                        {"name": c, "label": t, "field": c, "align": "left"}
                        for c, t in (
                            ("mesure", "Mesure"),
                            ("test", "Ce découpage"),
                            ("mediane", "Médiane de 10"),
                            ("etendue", "Min à max"),
                        )
                    ],
                    rows=lignes_mesures(resultat, repetitions),
                ).props("dense flat bordered")
            with ui.row().classes("w-full no-wrap"):
                ui.echart(options_roc(resultat)).classes("w-1/2 h-80")
                ui.echart(options_precision_rappel(resultat)).classes("w-1/2 h-80")

    def _matrice(self, resultat: modele.Modele) -> None:
        with ui.column().classes("gap-1"):
            ui.label(
                f"Matrice de confusion (seuil {nombre(resultat.seuil)}, "
                "choisi sur la validation)"
            ).classes("text-sm")
            ui.table(
                columns=[
                    {"name": c, "label": t, "field": c, "align": "left"}
                    for c, t in (
                        ("reel", ""),
                        ("non", "Prédite non rachetée"),
                        ("oui", "Prédite rachetée"),
                    )
                ],
                rows=[
                    {"reel": titre, "non": int(ligne[0]), "oui": int(ligne[1])}
                    for titre, ligne in zip(
                        ("Non rachetée", "Rachetée"), resultat.matrice, strict=True
                    )
                ],
                row_key="reel",
            ).props("dense flat bordered")

    def calculer(self) -> None:
        """Affiche la probabilité de rachat des comptes saisis."""
        valeurs = {poste: champ.value for poste, champ in self.champs.items()}
        if valeurs["REVENUES"] is None:
            self.reponse.set_text("Renseigne au moins REVENUES.")
            return
        try:
            resultat, _ = self._resultat()
        except ValueError as erreur:
            self.reponse.set_text(str(erreur))
            return
        probabilite = float(resultat.probabilite(tableau_saisie(valeurs))[0])
        position = "au-dessus" if probabilite >= resultat.seuil else "en dessous"
        self.reponse.set_text(
            f"Probabilité de rachat ({resultat.nom}) : {100 * probabilite:.1f} %, "
            f"{position} du seuil de {100 * resultat.seuil:.1f} %".replace(".", ",")
        )
