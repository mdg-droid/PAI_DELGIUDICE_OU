"""Fenêtre principale de l'application (exigence E1).

Le point d'entrée ``aerospace-ma`` appelle la fonction :func:`run` de ce module
(voir la section ``scripts`` de ``pyproject.toml``).
"""

import pandas as pd
from nicegui import ui

from aerospace_ma.donnees import DOSSIER_DONNEES, Donnees, charger_donnees

TITRE = "M&A dans l'aérospatial italien"

ONGLETS = {
    "Carte": "map",
    "Entreprises": "business",
    "Modèle": "insights",
}
"""Nom de chaque onglet, dans l'ordre d'affichage, associé à son icône."""


COLONNES_LISTE = {
    "nom": "Nom",
    "ville": "Ville",
    "chiffre_affaires": "Chiffre d'affaires (€)",
    "cible": "Cible connue",
    "annee_operation": "Année de l'opération",
}
"""Colonnes affichées dans la liste, associées à leur titre."""


def preparer_lignes(entreprises: pd.DataFrame) -> list[dict[str, object]]:
    """Convertit les entreprises en lignes affichables par ``ui.table``.

    Args:
        entreprises: tableau ``entreprises`` de :class:`~aerospace_ma.donnees.Donnees`.

    Returns:
        Un dictionnaire par entreprise, où ``None`` remplace les valeurs manquantes.
    """
    colonnes = ["id", *COLONNES_LISTE]
    lignes = entreprises.reset_index()[colonnes].astype(object)
    lignes["cible"] = lignes["cible"].map({True: "Oui", False: "Non"})
    propres = lignes.where(lignes.notna(), None)
    return [dict(zip(colonnes, ligne)) for ligne in propres.values.tolist()]


def construire_liste(entreprises: pd.DataFrame) -> None:
    """Affiche la liste triable des entreprises (début de l'exigence E6).

    Args:
        entreprises: tableau ``entreprises`` de :class:`~aerospace_ma.donnees.Donnees`.
    """
    ui.label(f"{len(entreprises)} entreprises").classes("text-lg")
    colonnes = [
        {"name": nom, "label": titre, "field": nom, "sortable": True, "align": "left"}
        for nom, titre in COLONNES_LISTE.items()
    ]
    liste = ui.table(
        columns=colonnes,
        rows=preparer_lignes(entreprises),
        row_key="id",
        pagination=15,
    ).classes("w-full")
    liste.add_slot(
        "body-cell-chiffre_affaires",
        """<q-td :props="props">{{ props.value === null ? "n.c."
        : Math.round(props.value).toLocaleString("fr-FR") }}</q-td>""",
    )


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
                construire_liste(donnees.entreprises)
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
