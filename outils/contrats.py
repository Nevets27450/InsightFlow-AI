"""Formats de données partagés par les outils et l’interface."""

from typing import Literal

from typing_extensions import NotRequired, TypedDict

Valeur = str | int | float | bool | None
TypeLivrable = Literal["tableau_de_bord", "graphique", "tableau", "export_csv"]


class ResultatSQL(TypedDict):
    colonnes: list[str]
    lignes: list[dict[str, Valeur]]
    tronque: bool


class Graphique(TypedDict):
    titre: str
    type: Literal["ligne", "barres", "carte_geographique"]
    x: str
    y: str
    serie: NotRequired[str]


class CarteKPI(TypedDict):
    titre: str
    colonne: str
    agregation: Literal["valeur_unique", "somme", "moyenne", "minimum", "maximum"]


class ConfigurationLivrable(TypedDict):
    titre: str
    filtres: list[str]
    graphiques: list[Graphique]
    cartes_kpi: NotRequired[list[CarteKPI]]
