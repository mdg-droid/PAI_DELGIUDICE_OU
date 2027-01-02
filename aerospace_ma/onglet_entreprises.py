"""Onglet « Entreprises » : liste triable et graphiques (E6 et E8).

Les calculs sont dans
:mod:`aerospace_ma.graphiques` ; ce module ne fait que l'affichage.
"""

import pandas as pd
from nicegui import ui

from aerospace_ma import graphiques
from aerospace_ma.donnees import Donnees
from aerospace_ma.panneau_filtres import PanneauFiltres

_MONTANT = 'v => v === null ? "n.c." : Math.round(v).toLocaleString("fr-FR")'
_POURCENT = (
    'v => v === null ? "n.c." : (100 * v).toLocaleString("fr-FR", '
    '{maximumFractionDigits: 1}) + " %"'
)
_RATIO = (
    'v => v === null ? "n.c." : v.toLocaleString("fr-FR", {maximumFractionDigits: 2})'
)
_TEXTE = 'v => v === null ? "n.c." : v'

COLONNES_LISTE = {
    "nom": ("Nom", _TEXTE),
    "ville": ("Ville", _TEXTE),
    "chiffre_affaires": ("CA (€)", _MONTANT),
    "ebitda": ("EBITDA (€)", _MONTANT),
    "marge_ebitda": ("Marge d'EBITDA", _POURCENT),
    "resultat_net": ("Résultat net (€)", _MONTANT),
    "dette_nette_ebitda": ("Dette nette / EBITDA", _RATIO),
    "roic": ("ROIC", _POURCENT),
    "croissance_ca": ("Croissance du CA", _POURCENT),
    "score": ("Score", _POURCENT),
    "cible": ("Cible connue", _TEXTE),
    "annee_operation": ("Année de l'opération", _TEXTE),
    "description": ("Description", _TEXTE),
}
"""Colonnes de la liste (E6) : titre et mise en forme JavaScript."""


def preparer_lignes(entreprises: pd.DataFrame) -> list[dict[str, object]]:
    """Convertit les entreprises en lignes affichables par ``ui.table``.

    Args:
        entreprises: tableau ``entreprises`` de :class:`~aerospace_ma.donnees.Donnees`.

    Returns:
        Un dictionnaire par entreprise, où ``None`` remplace les valeurs manquantes,
        dont le score tant qu'aucun modèle ne l'a calculé.
    """
    colonnes = ["id", *COLONNES_LISTE]
    lignes = entreprises.reset_index().reindex(columns=colonnes).astype(object)
    lignes["cible"] = lignes["cible"].map({True: "Oui", False: "Non"})
    propres = lignes.where(lignes.notna(), None)
    return [dict(zip(colonnes, ligne)) for ligne in propres.values.tolist()]


class OngletEntreprises:
    """Construit l'onglet et le met à jour quand un filtre change."""

    def __init__(self, donnees: Donnees, panneau: PanneauFiltres) -> None:
        self.donnees = donnees
        self.choisies = donnees.entreprises
        self._contenu()
        panneau.abonner(self.filtrer)

    def filtrer(self, choisies: pd.DataFrame) -> None:
        """Reçoit les entreprises retenues par le panneau."""
        self.choisies = choisies
        self.actualiser()

    def _contenu(self) -> None:
        """Liste et graphiques."""
        self.compteur = ui.label().classes("text-lg")
        colonnes = [
            {
                "name": nom,
                "label": titre,
                "field": nom,
                "sortable": True,
                "align": "left",
                ":format": mise_en_forme,
            }
            for nom, (titre, mise_en_forme) in COLONNES_LISTE.items()
        ]
        self.liste = ui.table(
            columns=colonnes, rows=[], row_key="id", pagination=10
        ).classes("w-full")
        self.liste.add_slot(
            "body-cell-description",
            """<q-td :props="props"><div class="ellipsis" style="max-width: 20rem"
            :title="props.value">{{ props.value ?? "n.c." }}</div></q-td>""",
        )
        with ui.grid(columns=2).classes("w-full"):
            self.graphiques = [ui.echart({}).classes("h-96") for _ in range(3)]
            with ui.column().classes("w-full"):
                self.indicateur = ui.select(
                    graphiques.INDICATEURS_EVOLUTION,
                    value="REVENUES",
                    label="Indicateur de la courbe",
                    on_change=self.actualiser,
                ).classes("w-64")
                self.graphiques.append(ui.echart({}).classes("w-full h-80"))

    def actualiser(self) -> None:
        """Met à jour la liste et les graphiques."""
        choisies = self.choisies
        self.compteur.text = (
            f"{len(choisies)} entreprises sur {len(self.donnees.entreprises)}"
        )
        self.liste.rows = preparer_lignes(choisies)
        self.liste.update()
        options = [
            graphiques.nuage(choisies),
            graphiques.histogramme_scores(choisies),
            graphiques.camembert_tailles(choisies),
            graphiques.evolution_mediane(
                self.donnees.indicateurs, choisies.index, str(self.indicateur.value)
            ),
        ]
        for graphique, nouvelles in zip(self.graphiques, options):
            graphique.options.clear()
            graphique.options.update(nouvelles)
            graphique.update()
