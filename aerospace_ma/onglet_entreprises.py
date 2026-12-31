"""Onglet « Entreprises » : filtres, liste triable et graphiques (E6 à E8, E12 à E14).

Les calculs sont dans :mod:`aerospace_ma.filtres` et
:mod:`aerospace_ma.graphiques` ; ce module ne fait que l'affichage.
"""

from collections.abc import Callable, Mapping

import pandas as pd
from nicegui import ui

from aerospace_ma import graphiques
from aerospace_ma.donnees import Donnees
from aerospace_ma.filtres import Filtres, filtrer
from aerospace_ma.indicateurs import TRANCHES_TAILLE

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

COLONNES_BORNES = {
    "chiffre_affaires": ("CA (M€)", 1e6),
    "ebitda": ("EBITDA (M€)", 1e6),
    "score": ("Score (%)", 0.01),
    "annee_operation": ("Année de l'opération", 1),
}
"""Filtres numériques (E12) : titre et valeur d'une unité saisie."""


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


def construire_filtres(
    bornes: Mapping[str, tuple[float | None, float | None]],
    textes: Mapping[str, str | None],
    choix: Mapping[str, object],
) -> Filtres:
    """Traduit les valeurs saisies dans le panneau en critères.

    Args:
        bornes: par colonne, les bornes dans l'unité affichée.
        textes: par colonne, le texte saisi.
        choix: par colonne, les valeurs cochées ou sélectionnées.

    Returns:
        Les critères, sans les champs laissés vides.
    """
    criteres = Filtres()
    for colonne, (basse, haute) in bornes.items():
        unite = COLONNES_BORNES[colonne][1]
        if basse is not None or haute is not None:
            criteres.bornes[colonne] = (
                None if basse is None else basse * unite,
                None if haute is None else haute * unite,
            )
    criteres.textes = {c: t for c, t in textes.items() if t}
    criteres.choix = {c: set(v) for c, v in choix.items() if isinstance(v, list) and v}
    return criteres


class OngletEntreprises:
    """Construit l'onglet et le met à jour quand un filtre change."""

    def __init__(self, donnees: Donnees) -> None:
        self.donnees = donnees
        self.bornes: dict[str, tuple[ui.number, ui.number]] = {}
        self.textes: dict[str, ui.input] = {}
        self.listes: dict[str, ui.select] = {}
        self.cases: dict[str, dict[object, ui.checkbox]] = {}
        with ui.row().classes("w-full no-wrap items-start"):
            with ui.card().classes("w-72 shrink-0"):
                self._panneau()
            with ui.column().classes("grow min-w-0"):
                self._contenu()

    def _panneau(self) -> None:
        """Panneau des filtres."""
        entreprises = self.donnees.entreprises
        ui.label("Filtres").classes("text-lg")
        for colonne, titre in (("nom", "Nom contient"), ("ville", "Ville contient")):
            self.textes[colonne] = ui.input(titre, on_change=self.actualiser).props(
                "clearable debounce=300"
            )
        for colonne, titre in (
            ("annee_operation", "Année de l'opération"),
            ("ville", "Ville"),
            ("region", "Région"),
        ):
            valeurs = sorted(entreprises[colonne].dropna().unique().tolist())
            self.listes[colonne] = ui.select(
                valeurs,
                label=titre,
                multiple=True,
                with_input=True,
                on_change=self.actualiser,
            ).classes("w-full")
        for colonne, (titre, _) in COLONNES_BORNES.items():
            ui.label(titre).classes("text-sm mt-2")
            with ui.row().classes("no-wrap"):
                champs = tuple(
                    ui.number(nom, on_change=self.actualiser)
                    .props("clearable debounce=400")
                    .classes("w-28")
                    for nom in ("min", "max")
                )
            if colonne not in entreprises.columns:
                for champ in champs:
                    champ.disable()
            self.bornes[colonne] = (champs[0], champs[1])
        for colonne, titre, valeurs in (
            ("cible", "Cible connue", {True: "Oui", False: "Non"}),
            ("tranche_taille", "Taille", {t: t for t in TRANCHES_TAILLE}),
        ):
            ui.label(titre).classes("text-sm mt-2")
            self.cases[colonne] = {
                valeur: ui.checkbox(texte, on_change=self.actualiser)
                for valeur, texte in valeurs.items()
            }
        ui.button("Réinitialiser", on_click=self.reinitialiser)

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
        self.actualiser()

    def filtres(self) -> Filtres:
        """Lit les critères du panneau."""
        choix: dict[str, object] = {c: liste.value for c, liste in self.listes.items()}
        for colonne, cases in self.cases.items():
            choix[colonne] = [v for v, case in cases.items() if case.value]
        return construire_filtres(
            {c: (bas.value, haut.value) for c, (bas, haut) in self.bornes.items()},
            {c: champ.value for c, champ in self.textes.items()},
            choix,
        )

    def actualiser(self) -> None:
        """Applique les filtres à la liste et aux graphiques."""
        if not hasattr(self, "indicateur"):
            return
        choisies = filtrer(self.donnees.entreprises, self.filtres())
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

    def reinitialiser(self) -> None:
        """Vide tous les champs du panneau."""
        champs: list[tuple[Callable[[object], object], object]] = []
        champs += [(c.set_value, "") for c in self.textes.values()]
        champs += [(c.set_value, []) for c in self.listes.values()]
        champs += [(c.set_value, None) for paire in self.bornes.values() for c in paire]
        champs += [
            (c.set_value, False)
            for cases in self.cases.values()
            for c in cases.values()
        ]
        for vider, valeur in champs:
            vider(valeur)
