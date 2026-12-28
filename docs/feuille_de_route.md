# Feuille de route

Une étape par jour. Chaque étape est testée avant de passer à la suivante.

| Jour | Étape | Exigences | État |
| --- | --- | --- | --- |
| Lun. 28/12 | Socle du projet, fenêtre à trois onglets | E1 | Fait |
| Lun. 28/12 | Lecture des CSV, indicateurs par année, première liste | base, E6 (début) | Fait |
| Mar. 29/12 | Table locale ville / coordonnées / région, contrôle des doublons | E2, E7 (préparation) | À faire |
| Mer. 30/12 | Indicateurs dérivés et filtres, sans interface | E7, E12, E13, E14 | À faire |
| Jeu. 31/12 | Onglet Entreprises : liste triable, filtres, graphiques | E6, E7, E8 | À faire |
| Ven. 01/01 | Onglet Carte : bulles, curseur d'année, recherche, classement | E2, E3, E4, E5 | À faire |
| Sam. 02/01 | Onglet Modèle : régression logistique, XGBoost, courbes, saisie | E9, E10 | À faire |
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
- Doublons réunis par nom normalisé : `Newdata` corrige les autres fichiers, puis une
  ligne « cible » l'emporte. Les lignes sans nom sont ignorées.
- À vérifier : 11 noms correspondent à plusieurs numéros de TVA et sont aujourd'hui
  réunis en une seule entreprise.
