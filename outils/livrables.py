from outils.contrats import ConfigurationLivrable, ResultatSQL, TypeLivrable


def generer_livrable(
    type_livrable: TypeLivrable,
    donnees: ResultatSQL,
    configuration: ConfigurationLivrable,
) -> ConfigurationLivrable:
    """Valide les axes, les filtres et les titres du livrable."""
    titre = configuration["titre"].strip()
    if not titre:
        raise ValueError("Le livrable doit avoir un titre.")

    filtres = list(dict.fromkeys(configuration["filtres"]))
    graphiques = configuration["graphiques"]
    cartes_kpi = configuration.get("cartes_kpi", [])
    if type_livrable == "graphique" and not (graphiques or cartes_kpi):
        raise ValueError("Définissez au moins un graphique ou une carte KPI.")
    if type_livrable in ("tableau", "export_csv") and (graphiques or cartes_kpi):
        raise ValueError("Un tableau ou un CSV seul utilise des listes de visuels vides.")

    colonnes = set(filtres) | {carte["colonne"] for carte in cartes_kpi}
    for graphique in graphiques:
        colonnes.update((graphique["x"], graphique["y"]))
        if "serie" in graphique:
            if graphique["type"] == "carte_geographique":
                raise ValueError("La carte géographique attend une seule valeur par région, sans série.")
            colonnes.add(graphique["serie"])
    absentes = sorted(colonnes.difference(donnees["colonnes"]))
    if absentes:
        raise ValueError(f"Colonnes absentes du résultat SQL : {', '.join(absentes)}.")

    return {"titre": titre, "filtres": filtres, "graphiques": graphiques, "cartes_kpi": cartes_kpi}
