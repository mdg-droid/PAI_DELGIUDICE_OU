"""Fenêtre principale de l'application (exigence E1).

Le point d'entrée ``aerospace-ma`` appelle la fonction :func:`run` de ce module
(voir la section ``scripts`` de ``pyproject.toml``).
"""

from nicegui import ui

TITRE = "M&A dans l'aérospatial italien"

ONGLETS = {
    "Carte": "map",
    "Entreprises": "business",
    "Modèle": "insights",
}
"""Nom de chaque onglet, dans l'ordre d'affichage, associé à son icône."""


def construire_interface() -> None:
    """Construit l'en-tête et les trois onglets de la fenêtre."""
    with ui.header().classes("items-center"):
        ui.label(TITRE).classes("text-xl")
        with ui.tabs() as onglets:
            for nom, icone in ONGLETS.items():
                ui.tab(nom, icon=icone)

    with ui.tab_panels(onglets, value="Carte").classes("w-full"):
        for nom in ONGLETS:
            with ui.tab_panel(nom):
                ui.label(f"Onglet {nom} : contenu à venir")


def run(native: bool = True, reload: bool = False) -> None:
    """Lance l'application.

    Args:
        native: ouvre une fenêtre dédiée si vrai, un onglet de navigateur sinon.
        reload: recharge l'interface quand le code change (développement).
    """
    construire_interface()
    ui.run(title=TITRE, native=native, reload=reload, language="fr")


if __name__ in {"__main__", "__mp_main__"}:
    run(native=False, reload=True)
