# M&A dans l'aérospatial italien

Projet PAI 2026-2027 de Mohan DEL GIUDICE et Yangxufeng OU.

Logiciel pour explorer environ 1800 entreprises italiennes de l'aérospatial et de la
défense, et estimer leur probabilité d'être rachetées ou fusionnées, sans écrire de
code. L'avancement est suivi dans [la feuille de route](docs/feuille_de_route.md).

## Lancer l'application

Sur macOS, XGBoost demande la bibliothèque OpenMP : `brew install libomp`.

```bash
uv run aerospace-ma
```

En développement, dans le navigateur et avec rechargement automatique :

```bash
uv run python aerospace_ma/main.py
```

## Données

Les CSV DeepTree se placent dans le dossier `data/`. Ils ne sont pas publiés.

La table des communes `aerospace_ma/villes.csv` vient de l'ISTAT (CC BY 3.0 IT) et de
[GeoNames](https://www.geonames.org) (CC BY 4.0).

## Développement

```bash
uv sync                                                  # installer
uv run coverage run -m pytest -v                         # tests
uvx pre-commit run -a                                    # format et lint
uvx pyright aerospace_ma --pythonpath .venv/bin/python   # types
cd docs && uv run make html                              # documentation
```

Projet créé avec
[supop-pai-cookiecutter-template](https://github.com/ClementPinard/supop-pai-cookiecuttter-template).
