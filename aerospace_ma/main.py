"""Fenêtre principale de l'application (exigence E1).

Le point d'entrée ``aerospace-ma`` appelle la fonction :func:`run` de ce module
(voir la section ``scripts`` de ``pyproject.toml``).
"""

from nicegui import ui

from aerospace_ma.donnees import DOSSIER_DONNEES, Donnees, charger_donnees
from aerospace_ma.onglet_entreprises import OngletEntreprises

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

    with ui.tab_panels(onglets, value="Entreprises").classes("w-full"):
        with ui.tab_panel("Carte"):
            ui.label("Carte à venir")
        with ui.tab_panel("Entreprises"):
            if donnees is None:
                ui.label(f"Aucun CSV trouvé dans {DOSSIER_DONNEES.resolve()}")
            else:
                OngletEntreprises(donnees)
        with ui.tab_panel("Modèle"):
            ui.label("Modèle à venir")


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
