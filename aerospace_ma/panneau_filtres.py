"""Panneau des filtres, commun à la carte et à la liste (E7, E12 à E14)."""

from collections.abc import Callable, Mapping

import pandas as pd
from nicegui import ui

from aerospace_ma.filtres import Filtres, filtrer
from aerospace_ma.indicateurs import TRANCHES_TAILLE

COLONNES_BORNES = {
    "chiffre_affaires": ("CA (M€)", 1e6),
    "ebitda": ("EBITDA (M€)", 1e6),
    "score": ("Score (%)", 0.01),
    "annee_operation": ("Année de l'opération", 1),
}
"""Filtres numériques (E12) : titre et valeur d'une unité saisie."""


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


class PanneauFiltres:
    """Champs de filtrage ; prévient les onglets abonnés à chaque changement."""

    def __init__(self, entreprises: pd.DataFrame) -> None:
        self.entreprises = entreprises
        self.abonnes: list[Callable[[pd.DataFrame], None]] = []
        self.bornes: dict[str, tuple[ui.number, ui.number]] = {}
        self.textes: dict[str, ui.input] = {}
        self.listes: dict[str, ui.select] = {}
        self.cases: dict[str, dict[object, ui.checkbox]] = {}
        ui.label("Filtres").classes("text-lg")
        for colonne, titre in (("nom", "Nom contient"), ("ville", "Ville contient")):
            self.textes[colonne] = ui.input(titre, on_change=self._prevenir).props(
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
                on_change=self._prevenir,
            ).classes("w-full")
        for colonne, (titre, _) in COLONNES_BORNES.items():
            ui.label(titre).classes("text-sm mt-2")
            with ui.row().classes("no-wrap"):
                champs = tuple(
                    ui.number(nom, on_change=self._prevenir)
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
                valeur: ui.checkbox(texte, on_change=self._prevenir)
                for valeur, texte in valeurs.items()
            }
        ui.button("Réinitialiser", on_click=self.reinitialiser)

    def abonner(self, fonction: Callable[[pd.DataFrame], None]) -> None:
        """Appelle la fonction maintenant, puis à chaque changement de filtre."""
        self.abonnes.append(fonction)
        fonction(self.choisies())

    def choisies(self) -> pd.DataFrame:
        """Les entreprises retenues par les filtres."""
        return filtrer(self.entreprises, self.filtres())

    def _prevenir(self) -> None:
        choisies = self.choisies()
        for fonction in self.abonnes:
            fonction(choisies)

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
