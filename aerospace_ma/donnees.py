"""Lecture et nettoyage des fichiers CSV DeepTree.

Les fichiers ont une ligne par entreprise et une colonne par indicateur et par année
(``REVENUES 2023``). Ce module en tire deux tableaux plus simples à exploiter, réunis
dans :class:`Donnees` : les entreprises d'un côté, leurs indicateurs annuels de l'autre.
"""

import csv
import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from aerospace_ma.villes import localiser

DOSSIER_DONNEES = Path("data")

ENCODAGES = ("utf-8-sig", "cp1252", "latin-1")
"""Encodages essayés dans l'ordre. Le dernier accepte n'importe quel fichier."""

COLONNES_CIBLE = ("m&a target", "target m&a")
COLONNES_ANNEE_OPERATION = (
    "year of acquisation/merger",
    "year of acquisition/merger",
    "year of merger/acquisition",
)
"""Orthographes rencontrées dans les fichiers, en minuscules."""


@dataclass
class Donnees:
    """Base de données nettoyée."""

    entreprises: pd.DataFrame
    """Une ligne par entreprise, indexée par son identifiant ``id``."""
    indicateurs: pd.DataFrame
    """Une ligne par entreprise, indicateur et année, avec les colonnes ``id``,
    ``indicateur``, ``annee`` et ``valeur``."""


def lire_csv(chemin: Path) -> pd.DataFrame:
    """Lit un CSV en détectant son encodage et son séparateur.

    Args:
        chemin: fichier à lire.

    Returns:
        Le contenu brut du fichier, toutes les valeurs étant du texte.
    """
    octets = chemin.read_bytes()
    encodage = ENCODAGES[-1]
    for candidat in ENCODAGES:
        try:
            octets.decode(candidat)
        except UnicodeDecodeError:
            continue
        encodage = candidat
        break
    entete = octets.decode(encodage).split("\n", 1)[0]
    separateur = csv.Sniffer().sniff(entete, delimiters=";,\t|").delimiter
    return pd.read_csv(chemin, sep=separateur, encoding=encodage, dtype=str)


def convertir_nombres(textes: pd.Series) -> pd.Series:
    """Convertit des nombres écrits au format italien.

    Les pourcentages deviennent des fractions. Tout ce qui n'est pas un nombre
    (``n.a.``, dates) devient une valeur manquante.

    Args:
        textes: valeurs telles qu'écrites dans le CSV.

    Examples:
        >>> convertir_nombres(pd.Series(["-€14 279,50", "25,00%", "-0,33x"])).tolist()
        [-14279.5, 0.25, -0.33]

    Returns:
        Les valeurs numériques, avec le même index.
    """
    propres = textes.astype("string").str.replace(r"[€\s]", "", regex=True)
    pourcentages = propres.str.endswith("%").fillna(False).astype(bool)
    propres = (
        propres.str.replace(r"[%x]$", "", regex=True)
        .str.replace(".", "", regex=False)
        .str.replace(",", ".", regex=False)
    )
    nombres = pd.to_numeric(propres, errors="coerce").astype("float64")
    return nombres.where(~pourcentages, nombres / 100)


def extraire_annees(textes: pd.Series) -> pd.Series:
    """Extrait l'année d'un texte libre.

    Args:
        textes: dates écrites de façon variable.

    Examples:
        >>> extraire_annees(pd.Series(["2014", "December 31, 2014", "0"])).tolist()
        [2014, 2014, <NA>]

    Returns:
        Les années, manquantes quand le texte n'en contient pas.
    """
    annees = textes.astype("string").str.extract(r"((?:19|20)\d{2})", expand=False)
    return annees.astype("Int64")


def normaliser_nom(nom: str) -> str:
    """Réduit un nom d'entreprise à une forme comparable.

    Args:
        nom: nom écrit dans la base.

    Examples:
        >>> normaliser_nom("Alfa  Aero S.p.A.")
        'ALFA AERO S P A'

    Returns:
        Le nom en majuscules, sans ponctuation ni espace superflu.
    """
    return " ".join(re.sub(r"[^A-Z0-9]", " ", nom.upper()).split())


def identifier(noms: pd.Series, numeros_tva: pd.Series) -> pd.Series:
    """Donne à chaque ligne l'identifiant de son entreprise.

    Le numéro de TVA est préféré au nom, car deux sociétés différentes peuvent porter
    le même nom. Le nom normalisé ne sert que si le numéro manque.

    Args:
        noms: noms des entreprises.
        numeros_tva: numéros de TVA, avec ou sans le préfixe ``IT``.

    Examples:
        >>> noms = pd.Series(["Alfa S.r.l.", "Alfa srl", "Beta"])
        >>> numeros = pd.Series(["IT00000000001", "00000000001", None])
        >>> identifier(noms, numeros).tolist()
        ['00000000001', '00000000001', 'BETA']

    Returns:
        Les identifiants, avec le même index.
    """
    numeros = numeros_tva.astype("string").str.extract(r"(\d{11})\s*$", expand=False)
    return numeros.fillna(noms.map(normaliser_nom).astype("string"))


def trouver_homonymes(entreprises: pd.DataFrame) -> pd.DataFrame:
    """Liste les entreprises différentes qui portent le même nom.

    Dans la base, le statut de cible semble avoir été reporté d'après le nom : quand
    deux homonymes sont tous deux déclarés cibles, un seul l'est peut-être vraiment.

    Args:
        entreprises: tableau ``entreprises`` de :class:`Donnees`.

    Returns:
        Les lignes concernées, triées par nom.
    """
    noms = entreprises["nom"].map(normaliser_nom)
    ordre = noms[noms.duplicated(keep=False)].sort_values(kind="stable").index
    return entreprises.loc[ordre]


def _premiere_colonne(brut: pd.DataFrame, candidates: tuple[str, ...]) -> pd.Series:
    """Renvoie la colonne dont le nom figure parmi les candidates, vide sinon."""
    for colonne in brut.columns:
        if str(colonne).lower() in candidates:
            return brut[colonne]
    return pd.Series(pd.NA, index=brut.index, dtype="string")


def _uniformiser(brut: pd.DataFrame, prioritaire: bool) -> pd.DataFrame:
    """Ajoute à un fichier brut les colonnes communes à tous les fichiers."""
    brut = brut[brut["NAME"].notna()].copy()
    brut["id"] = identifier(brut["NAME"], _premiere_colonne(brut, ("vat number",)))
    brut["annee_operation"] = extraire_annees(
        _premiere_colonne(brut, COLONNES_ANNEE_OPERATION)
    )
    declaree = convertir_nombres(_premiere_colonne(brut, COLONNES_CIBLE)) == 1
    brut["cible"] = declaree | brut["annee_operation"].notna()
    brut["prioritaire"] = prioritaire
    return brut


def extraire_indicateurs(brut: pd.DataFrame) -> pd.DataFrame:
    """Passe d'une colonne par année à une ligne par année.

    Args:
        brut: tableau avec une colonne ``id`` et des colonnes comme ``EBITDA 2021``.

    Examples:
        >>> brut = pd.DataFrame({"id": ["A"], "EBITDA 2021": ["€5,00"]})
        >>> extraire_indicateurs(brut).values.tolist()
        [['A', 'EBITDA', 2021, 5.0]]

    Returns:
        Les colonnes ``id``, ``indicateur``, ``annee`` et ``valeur``, sans les valeurs
        manquantes.
    """
    annuelles = [c for c in brut.columns if re.search(r" (19|20)\d{2}$", str(c))]
    long = brut.melt("id", annuelles, var_name="colonne", value_name="texte")
    morceaux = long["colonne"].astype("string").str.rsplit(" ", n=1, expand=True)
    return (
        long.assign(
            indicateur=morceaux[0],
            annee=morceaux[1].astype("int64"),
            valeur=convertir_nombres(long["texte"]),
        )
        .loc[:, ["id", "indicateur", "annee", "valeur"]]
        .dropna(subset=["valeur"])
        .reset_index(drop=True)
    )


def derniere_valeur(indicateurs: pd.DataFrame, indicateur: str) -> pd.Series:
    """Donne la valeur la plus récente d'un indicateur pour chaque entreprise.

    Args:
        indicateurs: tableau ``indicateurs`` de :class:`Donnees`.
        indicateur: nom de l'indicateur, par exemple ``REVENUES``.

    Returns:
        Les valeurs, indexées par identifiant d'entreprise.
    """
    choisis = indicateurs[indicateurs["indicateur"] == indicateur]
    return choisis.sort_values("annee").groupby("id")["valeur"].last()


def charger_donnees(dossier: Path = DOSSIER_DONNEES) -> Donnees:
    """Charge et fusionne tous les CSV d'un dossier.

    Une entreprise présente plusieurs fois (même numéro de TVA) ne donne qu'une ligne et
    reçoit la position de sa ville. Les fichiers
    ``Newdata`` corrigent les autres, puis une ligne marquée comme cible l'emporte ;
    les champs vides sont complétés par les doublons.

    Args:
        dossier: dossier contenant les fichiers CSV.

    Raises:
        FileNotFoundError: si le dossier ne contient aucun CSV.

    Returns:
        La base nettoyée.
    """
    chemins = sorted(dossier.glob("*.csv"))
    if not chemins:
        raise FileNotFoundError(f"Aucun fichier CSV dans {dossier.resolve()}")
    brut = pd.concat(
        [
            _uniformiser(lire_csv(chemin), chemin.name.lower().startswith("newdata"))
            for chemin in chemins
        ],
        ignore_index=True,
    )
    brut = brut.sort_values(
        ["prioritaire", "cible"], ascending=False, kind="stable"
    ).drop(columns="prioritaire")
    fusion = brut.groupby("id", sort=True).first()

    villes = fusion["CITY"].astype("string")
    villes = villes.where(villes != "n.a.")
    lieux = villes.str.extract(r"^(?P<ville>.*?)\s*(?:\((?P<province>\w{2})\))?$")
    positions = localiser(lieux)
    indicateurs = extraire_indicateurs(fusion.reset_index())
    entreprises = pd.DataFrame(
        {
            "nom": fusion["NAME"],
            "ville": lieux["ville"],
            "province": positions["province"],
            "region": positions["region"],
            "latitude": positions["latitude"],
            "longitude": positions["longitude"],
            "description": fusion["DESCRIPTION"],
            "cible": fusion["cible"].astype(bool),
            "annee_operation": fusion["annee_operation"].where(fusion["cible"]),
            "chiffre_affaires": derniere_valeur(indicateurs, "REVENUES"),
        },
        index=fusion.index,
    )
    return Donnees(entreprises, indicateurs)
