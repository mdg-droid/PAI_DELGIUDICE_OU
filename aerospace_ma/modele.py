"""Modèles de prédiction d'un rachat : variables, entraînement et évaluation (E9, E10).

Les deux algorithmes et leurs réglages viennent du code de stage. La préparation des
données est différente, car le modèle pouvait y deviner la réponse autrement que par les
comptes (fuite d'information) :

* les comptes utilisés sont toujours **antérieurs** à l'année de l'opération ;
* les cibles et les autres entreprises sont observées sur la même fenêtre
  (:data:`ANNEES_COMPTES`), avec une année de référence tirée au sort pour les
  non-cibles, suivant la même répartition que les années d'opération ;
* seuls les postes comptables de :data:`POSTES` sont utilisés, sur une seule année : ni
  ratios propres à certains fichiers, ni longueur d'historique.
"""

from dataclasses import dataclass
from typing import cast

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_recall_curve,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from aerospace_ma.donnees import Donnees

MODELES = ("Régression logistique", "XGBoost")

ANNEES_COMPTES = (2021, 2024)
"""Première et dernière année des comptes utilisés : les seules que tous les fichiers
couvrent."""

GRAINE = 42
GRAINES = tuple(range(42, 52))
"""Découpages répétés, comme dans le code de stage."""

MINIMUM_PAR_CLASSE = 10

POSTES = tuple(
    """REVENUES|EBITDA|EBITDA MARGIN|NET PROFIT|NFP|NFP / EBITDA|ROIC|ROE|Revenues
Other Revenues|Operating Revenues (Turnover)|COGS|Gross Profit|Operating Expenses
Services|Personnel Expenses|Use of third-party assets|Other Operating Expenses
Provisions|Depreciation and Amortisation|EBIT|Financial Income|Financial Expenses
Net Financial Income (Expenses)|Other Financial Gains (Expenses)|EBT|Taxes|Net Income
Intangible Fixed Assets|Tangible Fixed Assets|Financial Fixed Assets
Total Fixed Assets|Inventory|Receivables|Payables|Working Capital
Other Operating Assets|Other Operating Liabilities
Other Operating Assets (liabilities)|Other Financial Assets (liabilities)|Uses|Debt
(Cash)|Net Financial Position|Equity|Sources|(∆WC)|(Taxes)|(∆ Other Operating Assets)
Operating Cash Flow|(CAPEX)|(∆ Financial Fixed Assets)|(∆ Intangible Fixed Assets)
Investing Cash Flow|∆ Debt|(∆ Other Financial Assets)|Financial profit (expenses)
∆ Equity|Financing Cash Flow|Net Cash Flow""".replace("\n", "|").split("|")
)
"""Postes comptables donnés aux modèles, sous leur nom dans la base."""

POSTES_EN_POURCENT = ("EBITDA MARGIN", "ROIC", "ROE")


def dates_reference(entreprises: pd.DataFrame, graine: int = GRAINE) -> pd.Series:
    """Donne l'année avant laquelle les comptes de chaque entreprise sont connus.

    Pour une cible, c'est l'année de l'opération. Pour les autres, une année est tirée
    parmi celles des cibles. Les cibles sans comptes antérieurs possibles (opération
    avant 2022 ou sans année) sont écartées.

    Args:
        entreprises: colonnes ``cible`` et ``annee_operation``, indexées par ``id``.
        graine: graine du tirage.

    Returns:
        Les années, indexées par ``id``.
    """
    annees = entreprises["annee_operation"].astype("float64")
    utilisables = entreprises["cible"] & (annees > ANNEES_COMPTES[0])
    cibles = annees[utilisables]
    autres = entreprises.index[~entreprises["cible"]]
    if cibles.empty:
        return cibles
    tirage = np.random.default_rng(graine).choice(cibles.to_numpy(), len(autres))
    return pd.concat([cibles, pd.Series(tirage, index=autres)]).sort_index()


def variables(indicateurs: pd.DataFrame, reference: pd.Series) -> pd.DataFrame:
    """Construit les variables : les comptes de la dernière année connue.

    Args:
        indicateurs: tableau ``indicateurs`` de :class:`~aerospace_ma.donnees.Donnees`.
        reference: résultat de :func:`dates_reference`.

    Returns:
        Une ligne par entreprise ayant des comptes dans la fenêtre et avant son année
        de référence, une colonne par poste de :data:`POSTES`.
    """
    debut, fin = ANNEES_COMPTES
    limite = indicateurs["id"].map(reference)
    retenus = indicateurs[
        indicateurs["indicateur"].isin(POSTES)
        & indicateurs["annee"].between(debut, fin)
        & (indicateurs["annee"] < limite)
    ]
    # Une seule année par entreprise : la plus récente.
    derniere = retenus.groupby("id")["annee"].transform("max")
    tableau = retenus[retenus["annee"] == derniere].pivot_table(
        index="id", columns="indicateur", values="valeur", aggfunc="first"
    )
    return tableau.reindex(columns=list(POSTES)).astype("float64")


def preparer(donnees: Donnees) -> tuple[pd.DataFrame, pd.Series]:
    """Prépare les variables et la cible de l'entraînement.

    Args:
        donnees: base chargée.

    Returns:
        Les variables et la cible (1 : rachetée), une ligne par entreprise.
    """
    x = variables(donnees.indicateurs, dates_reference(donnees.entreprises))
    y = donnees.entreprises.loc[x.index, "cible"].astype(int)
    return x, y


def corriger_probabilite(brute: np.ndarray, poids: float) -> np.ndarray:
    """Annule l'effet de la pondération des classes sur les probabilités.

    Les deux modèles donnent ``poids`` fois plus d'importance aux cibles, rares, pendant
    l'entraînement ; leurs probabilités sont donc trop hautes.

    Args:
        brute: probabilités sorties du modèle.
        poids: nombre de non-cibles par cible à l'entraînement.

    Examples:
        >>> corriger_probabilite(np.array([0.5]), 9.0).round(2).tolist()
        [0.1]

    Returns:
        Les probabilités ramenées à la proportion réelle de cibles.
    """
    return brute / (brute + (1 - brute) * poids)


def meilleur_seuil(y: pd.Series, probabilites: np.ndarray) -> float:
    """Choisit le seuil de décision qui maximise le score F1.

    Args:
        y: vraies classes.
        probabilites: probabilités prédites.

    Returns:
        Le seuil à partir duquel une entreprise est prédite comme cible.
    """
    precision, rappel, seuils = precision_recall_curve(y, probabilites)
    somme = precision[:-1] + rappel[:-1]
    f1 = np.divide(
        2 * precision[:-1] * rappel[:-1],
        somme,
        out=np.zeros_like(somme),
        where=somme > 0,
    )
    return float(seuils[int(np.argmax(f1))])


@dataclass
class Modele:
    """Modèle entraîné, avec ses résultats sur les données de test."""

    nom: str
    estimateur: Pipeline | XGBClassifier
    poids: float
    seuil: float
    matrice: np.ndarray
    """Matrice de confusion : lignes = réalité, colonnes = prédiction."""
    roc: tuple[np.ndarray, np.ndarray]
    """Taux de faux positifs et de vrais positifs."""
    precision_rappel: tuple[np.ndarray, np.ndarray]
    """Rappel et précision."""
    mesures: dict[str, float]
    effectifs: dict[str, tuple[int, int]]
    """Par sous-ensemble, le nombre d'entreprises et le nombre de cibles."""

    def probabilite(self, x: pd.DataFrame) -> np.ndarray:
        """Probabilité de rachat de chaque ligne.

        Args:
            x: tableau avec les colonnes :data:`POSTES`.

        Returns:
            Des probabilités entre 0 et 1.
        """
        brute = np.asarray(self.estimateur.predict_proba(x))[:, 1]
        return corriger_probabilite(brute, self.poids)


def _separer(
    x: pd.DataFrame, y: pd.Series, graine: int
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """Met de côté 20 % des entreprises, avec la même proportion de cibles."""
    parts = train_test_split(x, y, test_size=0.2, stratify=y, random_state=graine)
    return cast("tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]", parts)


def entrainer(nom: str, x: pd.DataFrame, y: pd.Series, graine: int = GRAINE) -> Modele:
    """Entraîne un modèle et l'évalue sur des entreprises qu'il n'a jamais vues.

    Les entreprises sont réparties en trois groupes disjoints, avec la même proportion
    de cibles : apprentissage (64 %), validation (16 %, pour le seuil de décision et
    l'arrêt de XGBoost) et test (20 %, pour les résultats).

    Args:
        nom: un des :data:`MODELES`.
        x: variables, une ligne par entreprise.
        y: 1 pour les cibles, 0 sinon.
        graine: graine du découpage et du modèle.

    Raises:
        ValueError: si le nom est inconnu ou s'il y a trop peu d'exemples.

    Returns:
        Le modèle et ses résultats de test.
    """
    if nom not in MODELES:
        raise ValueError(f"Modèle inconnu : {nom}")
    if min(int(y.sum()), int((1 - y).sum())) < MINIMUM_PAR_CLASSE:
        raise ValueError("Pas assez d'entreprises pour entraîner un modèle.")
    x_reste, x_test, y_reste, y_test = _separer(x, y, graine)
    x_app, x_val, y_app, y_val = _separer(x_reste, y_reste, graine)
    poids = float((y_app == 0).sum() / (y_app == 1).sum())
    if nom == "XGBoost":
        estimateur = XGBClassifier(
            objective="binary:logistic",
            eval_metric="aucpr",
            n_estimators=500,
            learning_rate=0.03,
            max_depth=4,
            min_child_weight=3,
            subsample=0.8,
            colsample_bytree=0.8,
            scale_pos_weight=poids,
            early_stopping_rounds=30,
            random_state=graine,
        )
        estimateur.fit(x_app, y_app, eval_set=[(x_val, y_val)], verbose=False)
    else:
        # Médianes et échelle sont apprises sur le seul groupe d'apprentissage.
        estimateur = make_pipeline(
            SimpleImputer(
                strategy="median", add_indicator=True, keep_empty_features=True
            ),
            StandardScaler(),
            LogisticRegression(class_weight="balanced", max_iter=2000),
        )
        estimateur.fit(x_app, y_app)

    def probabilites(tableau: pd.DataFrame) -> np.ndarray:
        brute = np.asarray(estimateur.predict_proba(tableau))[:, 1]
        return corriger_probabilite(brute, poids)

    seuil = meilleur_seuil(y_val, probabilites(x_val))
    p_test = probabilites(x_test)
    matrice = confusion_matrix(y_test, p_test >= seuil, labels=[0, 1])
    faux, vrais = roc_curve(y_test, p_test)[:2]
    precision, rappel = precision_recall_curve(y_test, p_test)[:2]
    predites, trouvees = int(matrice[:, 1].sum()), int(matrice[1, 1])
    return Modele(
        nom=nom,
        estimateur=estimateur,
        poids=poids,
        seuil=seuil,
        matrice=matrice,
        roc=(faux, vrais),
        precision_rappel=(rappel, precision),
        mesures={
            "auc_roc": float(cast("float", roc_auc_score(y_test, p_test))),
            "auc_pr": float(average_precision_score(y_test, p_test)),
            "precision": trouvees / predites if predites else 0.0,
            "rappel": trouvees / int(matrice[1].sum()),
        },
        effectifs={
            groupe: (len(cible), int(cible.sum()))
            for groupe, cible in (
                ("apprentissage", y_app),
                ("validation", y_val),
                ("test", y_test),
            )
        },
    )


def stabilite(
    nom: str, x: pd.DataFrame, y: pd.Series, graines: tuple[int, ...] = GRAINES
) -> pd.DataFrame:
    """Répète l'évaluation sur plusieurs découpages.

    Avec peu de cibles, un seul découpage peut être chanceux ou malchanceux.

    Args:
        nom: un des :data:`MODELES`.
        x: variables.
        y: cible.
        graines: une graine par découpage.

    Returns:
        Les lignes ``médiane``, ``min`` et ``max`` de chaque mesure.
    """
    mesures = pd.DataFrame([entrainer(nom, x, y, g).mesures for g in graines])
    return pd.DataFrame(
        {"médiane": mesures.median(), "min": mesures.min(), "max": mesures.max()}
    ).T
