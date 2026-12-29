"""Construit ``aerospace_ma/villes.csv`` à partir de deux sources libres.

- Communes, provinces, régions : ISTAT (CC BY 3.0 IT), fichier ``comuni.json`` de
  https://github.com/matteocontrini/comuni-json
- Coordonnées : GeoNames (CC BY 4.0), fichier ``geonamescache/data/cities500.json``
  du package Python ``geonamescache``.

Usage : ``uv run python outils/construire_villes.py comuni.json cities500.json``
"""

import json
import sys
from collections import Counter, defaultdict
from math import asin, cos, radians, sin, sqrt
from pathlib import Path
from statistics import median

import pandas as pd

from aerospace_ma.villes import FICHIER_VILLES, normaliser_ville

ECART_MAXIMAL_KM = 90
"""Au-delà de cette distance au centre de la province, une position est refusée."""


CHOIX_MANUELS = {
    ("Corigliano-Rossano", "CS"): 2523577,  # Rossano Stazione
    ("Fonte Nuova", "RM"): 6534284,  # Tor Lupara
    ("Valsamoggia", "BO"): 3182260,  # Bazzano
    ("Pontecagnano Faiano", "SA"): 3170293,  # Pontecagnano
    ("Peschiera Borromeo", "MI"): 3171155,  # Bettola-Zeloforomagno
    ("Montoro", "AV"): 8199399,  # Torchiati
    ("Porto Mantovano", "MN"): 3167409,  # Sant'Antonio
    ("Vallefoglia", "PU"): 8949022,  # Bottega
    ("Curtatone", "MN"): 3173077,  # Montanara
    ("Borgo Virgilio", "MN"): 3179097,  # Cerese
    ("Borgo Valbelluna", "BL"): 3173644,  # Mel
    ("Cavallino-Treporti", "VE"): 8224698,  # Ca' Savio
    ("Sorbolo Mezzani", "PR"): 3166374,  # Sorbolo
    ("San Giovanni Teatino", "CH"): 8378897,  # Sambuceto
    ("Casciana Terme Lari", "PI"): 3179979,  # Casciana Terme
    ("Vecchiano", "PI"): 3164663,  # Vecchiano-Nodica
    ("Colli al Metauro", "PU"): 3181222,  # Calcinelli
    ("Valdilana", "BI"): 3165152,  # Trivero-Prativero-Ponzone
    ("Barberino Tavarnelle", "FI"): 6534685,  # Tavarnelle Val di Pesa
    ("Scarperia e San Piero", "FI"): 3166955,  # Scarperia
    ("Castel d'Azzano", "VR"): 6534219,  # Beccacivetta
    ("Fontanafredda", "PN"): 3164319,  # Vigonovo-Fontanafredda
    ("San Giorgio Bigarello", "MN"): 6534565,  # Mottella
    ("Noventa Padovana", "PD"): 6534220,  # Noventa
    ("Monte San Pietro", "BO"): 8199413,  # Calderino
    ("Granarolo dell'Emilia", "BO"): 3163830,  # Granarolo dell'Emilia e Viadagola
    ("Terre del Reno", "FE"): 3167629,  # Sant'Agostino
    ("Presicce-Acquarica", "LE"): 2523681,  # Presicce
    ("Casali del Manco", "CS"): 2523022,  # Spezzano Piccolo
    ("San Marcello Piteglio", "PT"): 3168093,  # San Marcello Pistoiese
    ("Gattatico", "RE"): 8948895,  # Praticello
    ("Gattico-Veruno", "NO"): 6535832,  # Gattico
    ("Valbrembo", "BG"): 6534517,  # Scano al Brembo
    ("Tignale", "BS"): 6534750,  # Gardola
    ("Vito d'Asio", "PN"): 3183071,  # Anduins
    ("Collio", "BS"): 3178305,  # Collio
    ("Pomaretto", "TO"): 3170351,  # Pomaretto
    ("Campodimele", "LT"): 6535623,  # Campodimele
    ("Parella", "TO"): 3171466,  # Parella
}
"""Lieu GeoNames retenu pour les communes issues de fusions, dont le nom officiel est
absent de GeoNames, et pour quelques homonymes d'une même région."""


def distance_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Distance à vol d'oiseau entre deux points (latitude, longitude)."""
    dlat, dlon = radians(b[0] - a[0]), radians(b[1] - a[1])
    h = sin(dlat / 2) ** 2
    h += cos(radians(a[0])) * cos(radians(b[0])) * sin(dlon / 2) ** 2
    return 2 * 6371 * asin(sqrt(h))


def position(lieu: dict) -> tuple[float, float]:
    """Coordonnées d'un lieu GeoNames."""
    return lieu["latitude"], lieu["longitude"]


def construire(communes: list[dict], lieux: list[dict]) -> pd.DataFrame:
    """Associe à chaque commune ISTAT le lieu GeoNames qui lui correspond."""
    par_identifiant = {lieu["geonameid"]: lieu for lieu in lieux}
    par_nom = defaultdict(list)
    for lieu in lieux:
        for nom in {
            normaliser_ville(n) for n in [lieu["name"], *lieu["alternatenames"]]
        }:
            par_nom[nom].append(lieu)

    # Le code de région GeoNames diffère de celui de l'ISTAT : on le déduit des
    # communes dont le nom ne désigne qu'un seul lieu.
    votes = defaultdict(Counter)
    for commune in communes:
        candidats = par_nom[normaliser_ville(commune["nome"])]
        if len(candidats) == 1:
            votes[commune["regione"]["nome"]][candidats[0]["admin1code"]] += 1
    codes = {region: vote.most_common(1)[0][0] for region, vote in votes.items()}

    choix = {}
    surs = defaultdict(list)
    for commune in communes:
        nom = normaliser_ville(commune["nome"])
        candidats = [
            lieu
            for lieu in par_nom[nom]
            if lieu["admin1code"] == codes[commune["regione"]["nome"]]
        ]
        # Un nom principal identique prime sur un nom secondaire.
        principaux = [c for c in candidats if normaliser_ville(c["name"]) == nom]
        manuel = CHOIX_MANUELS.get((commune["nome"], commune["sigla"]))
        choix[commune["codice"]] = (
            [par_identifiant[manuel]] if manuel else principaux or candidats
        )
        if len(candidats) == 1:
            surs[commune["sigla"]].append(position(candidats[0]))
    centres = {
        sigle: (median(p[0] for p in points), median(p[1] for p in points))
        for sigle, points in surs.items()
    }

    lignes = []
    for commune in communes:
        centre = centres[commune["sigla"]]
        # Entre homonymes d'une même région, le plus proche de la province gagne.
        points = sorted(
            (position(c) for c in choix[commune["codice"]]),
            key=lambda point: distance_km(point, centre),
        )
        valable = points and distance_km(points[0], centre) <= ECART_MAXIMAL_KM
        latitude, longitude = points[0] if valable else (None, None)
        lignes.append(
            {
                "ville": commune["nome"],
                "province": commune["sigla"],
                "region": commune["regione"]["nome"].split("/")[0],
                "latitude": latitude,
                "longitude": longitude,
            }
        )
    return pd.DataFrame(lignes).sort_values(["ville", "province"])


if __name__ == "__main__":
    communes = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    lieux = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    table = construire(
        communes, [lieu for lieu in lieux.values() if lieu["countrycode"] == "IT"]
    )
    table.to_csv(FICHIER_VILLES, index=False, float_format="%.4f", lineterminator="\n")
    print(len(table), "communes,", table["latitude"].isna().sum(), "sans coordonnées")
