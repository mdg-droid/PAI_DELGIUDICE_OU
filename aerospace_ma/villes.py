"""Table locale des communes italiennes : province, région et coordonnées.

Aucun service externe n'est appelé : tout vient de ``villes.csv``, fourni avec le
package. Ce fichier est construit par ``outils/construire_villes.py`` à partir de
données libres (ISTAT et GeoNames), sans aucune donnée d'entreprise.
"""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import pandas as pd

FICHIER_VILLES = Path(__file__).parent / "villes.csv"

AUTRES_NOMS = {
    "REGGIO CALABRIA": "REGGIO DI CALABRIA",
    "REGGIO EMILIA": "REGGIO NELL EMILIA",
}
"""Noms courants, associés au nom officiel normalisé."""


def normaliser_ville(nom: str) -> str:
    """Réduit un nom de ville à une forme comparable.

    Args:
        nom: nom de ville, avec ou sans accents.

    Examples:
        >>> normaliser_ville("Forlì")
        'FORLI'
        >>> normaliser_ville("Reggio Emilia")
        'REGGIO NELL EMILIA'

    Returns:
        Le nom officiel en majuscules, sans accent ni ponctuation.
    """
    sans_accent = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode()
    cle = " ".join(re.sub(r"[^A-Z0-9]", " ", sans_accent.upper()).split())
    return AUTRES_NOMS.get(cle, cle)


@lru_cache(maxsize=1)
def lire_villes() -> pd.DataFrame:
    """Lit la table des communes, une seule fois par exécution.

    Returns:
        Les colonnes ``ville``, ``province`` (sigle), ``region``, ``latitude`` et
        ``longitude``, avec une ligne par commune.
    """
    # keep_default_na=False : sinon la province de Naples, « NA », serait vide.
    villes = pd.read_csv(FICHIER_VILLES, keep_default_na=False, dtype=str)
    for colonne in ("latitude", "longitude"):
        villes[colonne] = pd.to_numeric(villes[colonne], errors="coerce")
    return villes


def localiser(lieux: pd.DataFrame) -> pd.DataFrame:
    """Associe à chaque lieu sa province actuelle, sa région et ses coordonnées.

    La recherche porte d'abord sur la ville et la province. À défaut, le nom seul
    suffit s'il désigne une unique commune en Italie : cela couvre les sigles de
    province qui ont changé (Pesaro, « PS » devenu « PU »).

    Args:
        lieux: tableau avec les colonnes ``ville`` et ``province``.

    Examples:
        >>> lieux = pd.DataFrame({"ville": ["Pesaro"], "province": ["PS"]})
        >>> localiser(lieux)[["province", "region"]].values.tolist()
        [['PU', 'Marche']]

    Returns:
        Les colonnes ``province``, ``region``, ``latitude`` et ``longitude``, avec
        l'index de ``lieux``. Un lieu inconnu garde sa province et n'a pas de région.
    """
    colonnes = ["province", "region", "latitude", "longitude"]
    villes = lire_villes()
    cles = villes["ville"].map(normaliser_ville)
    par_lieu = villes[colonnes].set_index(
        pd.MultiIndex.from_arrays([cles, villes["province"]])
    )
    uniques = villes[~cles.duplicated(keep=False)]
    par_nom = uniques[colonnes].set_index(cles[uniques.index])

    noms = lieux["ville"].map(normaliser_ville, na_action="ignore")
    exact = par_lieu.reindex(pd.MultiIndex.from_arrays([noms, lieux["province"]]))
    exact.index = lieux.index
    approche = par_nom.reindex(noms)
    approche.index = lieux.index

    trouves = exact.where(exact["region"].notna(), approche)
    trouves["province"] = trouves["province"].fillna(lieux["province"])
    return trouves
