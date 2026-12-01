from decimal import Decimal, InvalidOperation
from statistics import mean

import pandas as pd
import streamlit as st

from frontend.carte_geographique import afficher_carte_geographique

AGREGATIONS_KPI = {"somme": sum, "moyenne": mean, "minimum": min, "maximum": max}


def afficher_cartes_kpi(cartes, donnees) -> None:
    for debut in range(0, len(cartes), 4):
        groupe = cartes[debut:debut + 4]
        for colonne, carte in zip(st.columns(len(groupe)), groupe, strict=True):
            valeurs = []
            for valeur in donnees[carte["colonne"]].dropna():
                try:
                    nombre = Decimal(str(valeur))
                except InvalidOperation:
                    continue
                if nombre.is_finite():
                    valeurs.append(nombre)

            agregation = carte["agregation"]
            resultat = None
            aide = None
            if valeurs and agregation != "valeur_unique":
                resultat = AGREGATIONS_KPI[agregation](valeurs)
            elif len(valeurs) == 1:
                resultat = valeurs[0]
            elif len(valeurs) > 1:
                aide = "La carte attend une seule valeur pour cette sélection."

            libelle = "—"
            if resultat is not None:
                decimales = 0 if resultat == resultat.to_integral_value() else 2
                libelle = format(resultat, f",.{decimales}f").replace(",", "\u202f").replace(".", ",")
            colonne.metric(carte["titre"], libelle, help=aide, border=True)


def filtrer_donnees(donnees, filtres, cle: str, page_rapport: bool):
    memoire = st.session_state.setdefault(f"{cle}-selections", {}) if page_rapport else None
    selections = {}
    with st.container(border=page_rapport, key="filtres-rapport" if page_rapport else None):
        for debut in range(0, len(filtres), 3):
            groupe = filtres[debut:debut + 3]
            cellules = st.columns(len(groupe)) if page_rapport and len(groupe) > 1 else [st] * len(groupe)
            for indice, (cellule, colonne) in enumerate(zip(cellules, groupe, strict=True), start=debut):
                cle_widget = f"{cle}-filtre-{indice}"
                valeurs = donnees[colonne].drop_duplicates().dropna().tolist()
                if memoire is not None and cle_widget not in st.session_state:
                    st.session_state[cle_widget] = memoire.get(colonne, [])
                libelle = colonne.replace("_", " ").capitalize() if page_rapport else colonne
                if libelle == "Region":
                    libelle = "Région"
                selections[colonne] = cellule.multiselect(
                    libelle, options=valeurs, key=cle_widget,
                    placeholder="Toutes les valeurs",
                    width=360 if page_rapport and len(filtres) == 1 else "stretch",
                )
    if memoire is not None:
        memoire.update(selections)
    for colonne, selection in selections.items():
        if selection:
            donnees = donnees[donnees[colonne].isin(selection)]
    return donnees


def afficher_graphique(graphique: dict, donnees, *, page_rapport: bool = False) -> None:
    if page_rapport:
        st.subheader(graphique["titre"], anchor=False)
    else:
        st.markdown(graphique["titre"])
    x, y = graphique["x"], graphique["y"]
    couleurs = graphique.get("serie")
    mesures = pd.to_numeric(donnees[y], errors="coerce")
    points = donnees.assign(**{y: mesures}).dropna(subset=[x, y])
    if points.empty:
        st.info("Aucune valeur numérique à tracer pour cette sélection.")
        return

    hauteur = 275 if page_rapport else "content"
    if graphique["type"] == "ligne":
        st.line_chart(points, x=x, y=y, color=couleurs, height=hauteur)
    elif graphique["type"] == "carte_geographique":
        afficher_carte_geographique(points, x, y, hauteur=275 if page_rapport else 440)
    else:
        st.bar_chart(points, x=x, y=y, color=couleurs, height=hauteur)


def afficher_livrable(livrable: dict, cle: str, *, page_rapport: bool = False) -> None:
    configuration = livrable["configuration"]
    resultat = livrable["donnees"]
    type_livrable = livrable["type"]
    donnees = pd.DataFrame(resultat["lignes"], columns=resultat["colonnes"])

    if not page_rapport:
        st.subheader(configuration["titre"])
    if resultat["tronque"]:
        st.caption("Affichage basé sur un résultat SQL partiel.")
    if configuration["filtres"]:
        donnees = filtrer_donnees(donnees, configuration["filtres"], cle, page_rapport)

    if donnees.empty:
        st.info("Aucune ligne à afficher pour cette sélection.")
        return

    if type_livrable in {"graphique", "tableau_de_bord"}:
        afficher_cartes_kpi(configuration.get("cartes_kpi", []), donnees)
        graphiques = configuration["graphiques"]
        if page_rapport:
            for debut in range(0, len(graphiques), 2):
                groupe = graphiques[debut:debut + 2]
                cellules = st.columns(len(groupe)) if len(groupe) > 1 else [st]
                for cellule, graphique in zip(cellules, groupe, strict=True):
                    with cellule.container(border=True):
                        afficher_graphique(graphique, donnees, page_rapport=True)
        else:
            for graphique in graphiques:
                afficher_graphique(graphique, donnees)

    if page_rapport and (configuration["graphiques"] or configuration.get("cartes_kpi")):
        with st.expander("Données du rapport"):
            st.dataframe(donnees, hide_index=True)
    elif type_livrable in {"tableau", "tableau_de_bord"}:
        st.dataframe(donnees, hide_index=True)

    if type_livrable == "export_csv":
        st.download_button(
            "Télécharger le CSV",
            data=donnees.to_csv(index=False).encode("utf-8-sig"),
            file_name="analyse-insightflow.csv",
            mime="text/csv",
            key=f"{cle}-csv",
        )
