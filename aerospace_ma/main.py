"""Fenêtre principale de l'application (exigence E1).

Le point d'entrée ``aerospace-ma`` appelle la fonction :func:`run` de ce module
(voir la section ``scripts`` de ``pyproject.toml``).
"""

from nicegui import ui

from aerospace_ma.donnees import DOSSIER_DONNEES, Donnees, charger_donnees
from aerospace_ma.onglet_carte import OngletCarte
from aerospace_ma.onglet_entreprises import OngletEntreprises
from aerospace_ma.onglet_modele import OngletModele
from aerospace_ma.panneau_filtres import PanneauFiltres

TITRE = "M&A dans l'aérospatial italien"

ONGLETS = {
    "Carte": "map",
    "Entreprises": "business",
    "Modèle": "insights",
}
"""Nom de chaque onglet, dans l'ordre d'affichage, associé à son icône."""


def construire_interface(donnees: Donnees | None) -> None:
    """Construit l'en-tête et les trois onglets de la fenêtre.

    Args:
        donnees: base à afficher, ou ``None`` si aucun fichier n'a été trouvé.
    """
    with ui.header().classes("items-center"):
        ui.label(TITRE).classes("text-xl")
        with ui.tabs() as onglets:
            for nom, icone in ONGLETS.items():
                ui.tab(nom, icon=icone)

    with ui.row().classes("w-full no-wrap items-start"):
        panneau = None
        if donnees is not None:
            with ui.card().classes("w-72 shrink-0") as carte_filtres:
                panneau = PanneauFiltres(donnees.entreprises)
            carte_filtres.bind_visibility_from(
                onglets, "value", lambda nom: nom != "Modèle"
            )
        with ui.tab_panels(onglets, value="Carte").classes("grow min-w-0"):
            for nom, onglet in (
                ("Carte", OngletCarte),
                ("Entreprises", OngletEntreprises),
            ):
                with ui.tab_panel(nom):
                    if donnees is None or panneau is None:
                        ui.label(f"Aucun CSV trouvé dans {DOSSIER_DONNEES.resolve()}")
                    else:
                        onglet(donnees, panneau)
            with ui.tab_panel("Modèle"):
                if donnees is None:
                    ui.label(f"Aucun CSV trouvé dans {DOSSIER_DONNEES.resolve()}")
                else:
                    onglet_modele = OngletModele(donnees)

                    def entrainer_si_ouvert() -> None:
                        # L'entraînement prend quelques secondes : à la demande.
                        if onglets.value == "Modèle" and not onglet_modele.resultats:
                            onglet_modele.afficher()

                    onglets.on_value_change(entrainer_si_ouvert)


def run(native: bool = True, reload: bool = False) -> None:
    """Lance l'application.

    Args:
        native: ouvre une fenêtre dédiée si vrai, un onglet de navigateur sinon.
        reload: recharge l'interface quand le code change (développement).
    """
    try:
        donnees = charger_donnees()
    except FileNotFoundError:
        donnees = None
    construire_interface(donnees)
    ui.run(title=TITRE, native=native, reload=reload, language="fr")


if __name__ in {"__main__", "__mp_main__"}:
    run(native=False, reload=True)
