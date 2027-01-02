"""Onglet « Carte » : bulles, année des opérations, recherche et classement.

Les calculs sont dans :mod:`aerospace_ma.carte` ; ce module ne fait que l'affichage
(exigences E2 à E5 et E7).
"""

from typing import Any, cast

import pandas as pd
from nicegui import events, ui

from aerospace_ma import carte
from aerospace_ma.donnees import Donnees
from aerospace_ma.panneau_filtres import PanneauFiltres

DUREE_ANNEE = 1.0
"""Durée, en secondes, de chaque année pendant la lecture."""


class OngletCarte:
    """Construit l'onglet et le met à jour."""

    def __init__(self, donnees: Donnees, panneau: PanneauFiltres) -> None:
        self.entreprises = donnees.entreprises
        self.places = carte.positions(self.entreprises)
        self.choisies = self.entreprises
        self.selection: str | None = None
        annees = self.entreprises["annee_operation"].dropna()
        self.premiere = int(annees.min()) if len(annees) else 2020
        self.derniere = int(annees.max()) if len(annees) else 2020
        with ui.row().classes("w-full no-wrap items-start"):
            with ui.column().classes("shrink-0"):
                self._curseur()
                self.graphique = ui.echart(
                    {"series": []}, on_point_click=self._clic_bulle
                ).style("width: 490px; height: 670px")
            with ui.column().classes("grow min-w-0"):
                self._recherche()
                self._classement()
        self.chronometre = ui.timer(DUREE_ANNEE, self._avancer, active=False)
        panneau.abonner(self.filtrer)

    def _curseur(self) -> None:
        """Curseur d'année et bouton de lecture (E3)."""
        with ui.row().classes("items-center no-wrap"):
            self.par_annee = ui.checkbox("Par année", on_change=self.actualiser)
            self.annee = ui.slider(
                min=self.premiere,
                max=self.derniere,
                value=self.premiere,
                on_change=self.actualiser,
            ).classes("w-40")
            ui.label().classes("text-lg").bind_text_from(
                self.annee, "value", lambda v: str(int(v))
            )
            self.lecture = ui.button(icon="play_arrow", on_click=self._lire).props(
                "round dense"
            )

    def _recherche(self) -> None:
        """Recherche avec complétion et fiche de l'entreprise (E4)."""
        noms = {
            str(i): f"{ligne['nom']} — {ligne['ville']}"
            for i, ligne in self.entreprises.fillna({"ville": "n.c."}).iterrows()
        }
        with ui.row().classes("items-center w-full no-wrap"):
            self.recherche = ui.select(
                noms,
                label="Rechercher une entreprise",
                with_input=True,
                clearable=True,
                on_change=lambda e: self.choisir(e.value),
            ).classes("grow")
            ui.button("Toute l'Italie", on_click=self.vue_entiere).props("flat")
        self.fiche = ui.card().classes("w-full")
        self.fiche.set_visibility(False)

    def _classement(self) -> None:
        """Classement des plus grandes opérations (E5)."""
        ui.label("Plus grandes opérations (par CA de la cible)").classes("text-lg")
        colonnes = [
            {
                "name": nom,
                "label": titre,
                "field": nom,
                "align": "left",
                "classes": "text-no-wrap" if nom == "ca" else "",
            }
            for nom, titre in (
                ("rang", "Rang"),
                ("nom", "Nom"),
                ("ville", "Ville"),
                ("ca", "CA"),
                ("annee", "Année"),
            )
        ]
        self.tableau = (
            ui.table(columns=colonnes, rows=[], row_key="id")
            .classes("w-full cursor-pointer")
            .props("dense wrap-cells")
        )
        self.tableau.on("rowClick", self._clic_ligne)

    def _clic_ligne(self, evenement: events.GenericEventArguments) -> None:
        # Quasar envoie l'événement du navigateur, la ligne, puis son numéro.
        arguments = cast(Any, evenement.args)
        self.choisir(arguments[1]["id"])

    def filtrer(self, choisies: pd.DataFrame) -> None:
        """Reçoit les entreprises retenues par le panneau."""
        self.choisies = choisies
        self.tableau.rows = [
            {
                "id": str(i),
                "rang": rang,
                "nom": ligne["nom"],
                "ville": "n.c." if pd.isna(ligne["ville"]) else ligne["ville"],
                "ca": carte.montant(ligne["chiffre_affaires"]),
                "annee": carte.ecrire_annee(ligne["annee_operation"]),
            }
            for rang, (i, ligne) in enumerate(
                carte.classement(choisies).iterrows(), start=1
            )
        ]
        self.tableau.update()
        self.actualiser()

    def actualiser(self, fenetre: object = None) -> None:
        """Redessine la carte, en imposant la vue si elle est donnée."""
        options = carte.options_carte(
            self.choisies,
            self.places,
            annee=int(self.annee.value) if self.par_annee.value else None,
            selection=self.selection,
            fenetre=fenetre if isinstance(fenetre, tuple) else None,
        )
        self.graphique.options.clear()
        self.graphique.options.update(options)
        self.graphique.update()

    def choisir(self, identifiant: str | None) -> None:
        """Affiche la fiche d'une entreprise et centre la carte sur elle."""
        self.selection = identifiant
        self.fiche.clear()
        self.fiche.set_visibility(identifiant is not None)
        if identifiant is None:
            self.actualiser()
            return
        ligne = self.entreprises.loc[identifiant]
        with self.fiche:
            ui.label(str(ligne["nom"])).classes("text-lg font-bold")
            with ui.grid(columns=2).classes("gap-1"):
                for titre, valeur in carte.fiche(ligne):
                    ui.label(titre).classes("text-grey-7")
                    ui.label(valeur)
        if identifiant in self.places.index:
            x, y = self.places.loc[[identifiant], ["x", "y"]].to_numpy()[0]
            self.actualiser(carte.fenetre_autour(float(x), float(y)))
        else:
            with self.fiche:
                ui.label("Siège non situé : absent de la carte.")
            self.actualiser()

    def _clic_bulle(self, evenement: events.EChartPointClickEventArguments) -> None:
        bulle = cast(Any, evenement.data)
        if isinstance(bulle, dict) and "id" in bulle:
            self.choisir(bulle["id"])

    def vue_entiere(self) -> None:
        """Revient à la carte de toute l'Italie."""
        self.actualiser((carte.LONGITUDES, carte.LATITUDES))

    def _lire(self) -> None:
        """Démarre ou met en pause le défilement des années."""
        if self.chronometre.active:
            self._arreter()
            return
        if self.annee.value >= self.derniere:
            self.annee.value = self.premiere
        self.par_annee.value = True
        self.chronometre.activate()
        self.lecture.props("icon=pause")

    def _avancer(self) -> None:
        if self.annee.value >= self.derniere:
            self._arreter()
        else:
            self.annee.value += 1

    def _arreter(self) -> None:
        self.chronometre.deactivate()
        self.lecture.props("icon=play_arrow")
