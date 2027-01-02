# Feuille de route

Une étape par jour. Chaque étape est testée avant de passer à la suivante.

| Jour | Étape | Exigences | État |
| --- | --- | --- | --- |
| Lun. 28/12 | Socle du projet, fenêtre à trois onglets | E1 | Fait |
| Lun. 28/12 | Lecture des CSV, indicateurs par année, première liste | base, E6 (début) | Fait |
| Mar. 29/12 | Table locale ville / coordonnées / région, contrôle des doublons | E2, E7 (préparation) | Fait |
| Mer. 30/12 | Indicateurs dérivés et filtres, sans interface | E7, E12, E13, E14 | Fait |
| Jeu. 31/12 | Onglet Entreprises : liste triable, filtres, graphiques | E6, E7, E8 | Fait, sauf le score |
| Ven. 01/01 | Onglet Carte : bulles, curseur d'année, recherche, classement | E2, E3, E4, E5 | Fait, sauf score et SHAP |
| Sam. 02/01 | Onglet Modèle : régression logistique, XGBoost, courbes, saisie | E9, E10 | Fait |
| Dim. 03/01 | Score dans la liste et la carte, explications SHAP | E2, E4, E6, E8, E11 | À faire |
| Lun. 04/01 | Exports, documentation, vérification de E1 à E15 | E15 | À faire |

## Choix techniques

- **NiceGUI** plutôt que PySide : la carte et les graphiques interactifs s'affichent
  directement, et l'export en page HTML (E15) en découle.
- **Calculs séparés de l'interface** : les données, filtres et modèles sont des
  fonctions testables sans ouvrir la fenêtre.
- **Données hors du dépôt** : le dépôt est public, les CSV DeepTree restent dans
  `data/`, ignoré par Git. Les tests utilisent des entreprises fictives.

## Règles de lecture des données

- Séparateur et encodage détectés pour chaque fichier. Les pourcentages sont stockés
  en fractions (`9,10%` devient `0.091`).
- Une entreprise est une cible si la base le déclare ou si une année d'opération est
  renseignée, comme dans le modèle d'origine.
- Une entreprise est identifiée par son numéro de TVA, ou par son nom normalisé si le
  numéro manque. Doublons : `Newdata` corrige les autres fichiers, puis une ligne
  « cible » l'emporte. Les lignes sans nom sont ignorées.
- Dix noms désignent chacun deux sociétés différentes, dans deux villes différentes.
  Elles sont séparées depuis le 29/12. Pour sept de ces noms, les deux sociétés sont
  déclarées cibles la même année : le statut a sans doute été reporté d'après le nom.
  Les deux restent cibles dans les modèles : c'est une limite des résultats.
- Certains fichiers ont perdu le symbole « ∆ » (`(?WC)`) : il est rétabli à la lecture.

## Indicateurs et filtres

- Les indicateurs affichés viennent de la dernière année où le chiffre d'affaires est
  connu. La croissance compare avec l'année juste précédente.
- La marge d'EBITDA est celle de la base, rapportée aux produits d'exploitation.
- La dette nette sur EBITDA est vide si l'EBITDA est négatif ou nul.
- Tranches de taille : seuils de chiffre d'affaires de la définition européenne des PME
  (2, 10 et 50 M€).
- Le filtre par année porte sur l'année de l'opération. Une valeur inconnue est écartée
  dès qu'un critère porte sur sa colonne.
- Les bornes sur le score (E12) fonctionneront dès que la colonne du score existera.

## Onglet Entreprises

- Le score est affiché « n.c. » et son filtre est désactivé tant qu'aucun modèle ne l'a
  calculé ; l'histogramme des scores reste vide jusque-là.
- Nuage croissance / marge : axes bornés à -100…200 % et -50…100 %, avec le nombre de
  points hors cadre. Les points sont colorés par statut de cible en attendant le score.
- Courbe des médianes : le nombre d'entreprises change d'une année à l'autre (peu en
  2025), il est indiqué dans l'infobulle.

## Onglet Carte

- Le fond de carte est un contour local (`aerospace_ma/italie.json`), tiré de Natural
  Earth (domaine public) via le paquet npm `world-atlas` (licence ISC), reconstruit avec
  `outils/construire_contour.py`. Aucun service externe n'est appelé.
- Les entreprises d'une même ville sont réparties en spirale autour de son centre :
  leur position exacte dans la ville n'a pas de signification.
- La taille des bulles suit le chiffre d'affaires sur une échelle logarithmique.
- La base ne contient pas le montant des opérations : le classement (E5) utilise le
  chiffre d'affaires de l'entreprise rachetée.
- Les filtres sont communs à la carte et à la liste.

## Table des villes

- `aerospace_ma/villes.csv` couvre toutes les communes italiennes : aucun service
  externe n'est appelé et aucune donnée DeepTree n'y figure.
- Communes, provinces et régions : ISTAT, licence CC BY 3.0 IT, via
  [comuni-json](https://github.com/matteocontrini/comuni-json) (découpage de 2020).
- Coordonnées : [GeoNames](https://www.geonames.org), licence CC BY 4.0, via le package
  `geonamescache`. Elles sont arrondies à quatre décimales.
- La table se reconstruit avec `outils/construire_villes.py`. Il reste 264 petites
  communes sans coordonnées, dont aucune n'apparaît dans la base.
- Une commune issue d'une fusion est placée sur sa localité principale.

## Modèles

- Régression logistique et XGBoost avec les réglages du code de stage.
- Une ligne par entreprise, donc aucune n'est à la fois en apprentissage et en test.
  Découpage stratifié : 64 % apprentissage, 16 % validation (seuil, arrêt de XGBoost),
  20 % test. Médiane et échelle sont apprises sur l'apprentissage seul.
- Variables : les postes comptables de la dernière année de 2021 à 2024, strictement
  avant l'année de référence. C'est l'année de l'opération pour une cible, une année
  tirée avec la même répartition pour les autres. Les cibles d'avant 2022 sont écartées.
- **Fuite écartée.** Dans les fichiers, ce qui est rempli ou vide dépendait du statut :
  colonnes « ∆ » mal encodées, ratios propres à certains fichiers, années anciennes
  surtout pour les cibles. Un modèle ne voyant que « rempli ou vide » atteignait environ
  0,9 d'aire ROC avec la préparation du stage, contre 0,5 avec celle-ci.
- Sur les données réelles (1540 entreprises, 166 cibles, médiane de 10 découpages) :

  | Modèle | Aire ROC | Aire précision-rappel |
  | --- | --- | --- |
  | Régression logistique | 0,62 | 0,19 |
  | XGBoost | 0,74 | 0,24 |

  Le hasard donne 0,5 et 0,11. Le signal existe mais reste faible.
- Les poids de classes gonflent les probabilités ; elles sont corrigées
  (`corriger_probabilite`).
- Piste : passer les montants en logarithme avant la régression logistique.
