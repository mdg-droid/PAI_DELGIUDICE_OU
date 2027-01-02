"""Construit ``aerospace_ma/italie.json``, le contour de l'Italie de la carte.

La source est le paquet npm ``world-atlas`` (licence ISC), qui reprend les frontières
de Natural Earth (domaine public) au 1:10 000 000.

Usage : ``npm pack world-atlas && tar xzf world-atlas-*.tgz`` puis
``uv run python outils/construire_contour.py package/countries-10m.json``.
"""

import json
import sys
from pathlib import Path

CIBLE = Path(__file__).parents[1] / "aerospace_ma" / "italie.json"
ITALIE = "380"
POINTS_MINIMUM = 8


def decoder_arcs(topologie: dict) -> list[list[list[float]]]:
    """Convertit les arcs TopoJSON (écarts entiers) en longitudes et latitudes."""
    (ex, ey), (tx, ty) = (
        topologie["transform"]["scale"],
        topologie["transform"]["translate"],
    )
    arcs = []
    for arc in topologie["arcs"]:
        x = y = 0
        points = []
        for dx, dy in arc:
            x, y = x + dx, y + dy
            points.append([round(x * ex + tx, 3), round(y * ey + ty, 3)])
        arcs.append(points)
    return arcs


def assembler(anneau: list[int], arcs: list[list[list[float]]]) -> list[list[float]]:
    """Met bout à bout les arcs d'un anneau ; un indice négatif inverse l'arc."""
    points: list[list[float]] = []
    for indice in anneau:
        arc = arcs[indice] if indice >= 0 else arcs[~indice][::-1]
        points.extend(arc if not points else arc[1:])
    return points


def main(source: Path) -> None:
    """Écrit les anneaux extérieurs de l'Italie, sans les îlots minuscules."""
    topologie = json.loads(source.read_text(encoding="utf-8"))
    arcs = decoder_arcs(topologie)
    geometries = topologie["objects"]["countries"]["geometries"]
    (italie,) = [g for g in geometries if g.get("id") == ITALIE]
    anneaux = [assembler(polygone[0], arcs) for polygone in italie["arcs"]]
    anneaux = [a for a in anneaux if len(a) >= POINTS_MINIMUM]
    CIBLE.write_text(json.dumps(anneaux, separators=(",", ":")), encoding="utf-8")
    print(f"{len(anneaux)} anneaux, {sum(map(len, anneaux))} points")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
