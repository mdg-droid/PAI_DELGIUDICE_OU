# M&A dans l'aérospatial italien

Projet PAI 2026-2027 de Mohan DEL GIUDICE et Yangxufeng OU.

Logiciel pour explorer environ 1800 entreprises italiennes de l'aérospatial et de la
défense, et estimer leur probabilité d'être rachetées ou fusionnées, sans écrire de
code. L'avancement est suivi dans [la feuille de route](docs/feuille_de_route.md).

## Lancer l'application

```bash
uv run aerospace-ma
```

En développement, dans le navigateur et avec rechargement automatique :

```bash
uv run python aerospace_ma/main.py
```

## Données

Les CSV DeepTree se placent dans le dossier `data/`. Ils ne sont pas publiés.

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
