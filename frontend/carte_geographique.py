import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import altair as alt
import streamlit as st

CONTOURS = Path(__file__).with_name("donnees") / "regions-france-2026.geojson"
SOURCE = "https://www.data.gouv.fr/datasets/contours-administratifs"
OUTRE_MER = {"01", "02", "03", "04", "06"}
ABREVIATIONS = {"idf": "11", "cvl": "24", "aura": "84", "paca": "93", "reunion": "04"}


def normaliser_region(nom: str) -> str:
    decomposable = unicodedata.normalize("NFKD", nom.casefold())
    sans_accents = "".join(lettre for lettre in decomposable if not unicodedata.combining(lettre))
    return re.sub(r"[^a-z0-9]+", "", sans_accents)


@lru_cache(maxsize=1)
def lire_contours() -> tuple[dict, dict]:
    with CONTOURS.open(encoding="utf-8") as fichier:
        regions = {
            region["properties"]["code"]: region
            for region in json.load(fichier)["features"]
            if len(region["properties"]["code"]) == 2
        }
    codes = {
        normaliser_region(region["properties"]["nom"]): code
        for code, region in regions.items()
    }
    codes.update(ABREVIATIONS)
    codes.update({code: code for code in regions})
    return regions, codes


def afficher_carte_geographique(points, region: str, mesure: str, *, hauteur: int = 440) -> None:
    regions, codes = lire_contours()
    valeurs = {}
    inconnues = set()
    for nom, valeur in points[[region, mesure]].itertuples(index=False, name=None):
        code = codes.get(normaliser_region(str(nom)))
        if code is None:
            inconnues.add(str(nom))
            continue
        if code in valeurs:
            st.info("La carte attend une seule valeur par région. Regroupez les résultats par région ou appliquez un filtre.")
            return
        valeurs[code] = float(valeur)

    if inconnues:
        st.caption("Régions sans correspondance cartographique : " + ", ".join(sorted(inconnues)))
    if not valeurs:
        st.info("Aucune région française reconnue dans cette sélection.")
        return

    domaine = [min(valeurs.values()), max(valeurs.values())]

    def carte(codes_affiches, hauteur):
        contours = [
            {
                **regions[code],
                "properties": {**regions[code]["properties"], "mesure": valeurs.get(code)},
            }
            for code in codes_affiches
        ]
        base = alt.Chart(alt.Data(values=contours))
        fond = base.mark_geoshape(fill="#d6dce2", stroke="white", strokeWidth=0.8)
        regions_mesurees = (
            base.transform_filter("isValid(datum.properties.mesure)")
            .mark_geoshape(stroke="white", strokeWidth=0.8)
            .encode(
                color=alt.Color(
                    "properties.mesure:Q", title=mesure,
                    scale=alt.Scale(domain=domaine, scheme="tealblues"),
                ),
                tooltip=[
                    alt.Tooltip("properties.nom:N", title="Région"),
                    alt.Tooltip("properties.mesure:Q", title=mesure, format=",.2f"),
                ],
            )
        )
        return (fond + regions_mesurees).project(type="mercator").properties(height=hauteur)

    if valeurs.keys() - OUTRE_MER:
        st.altair_chart(carte(sorted(regions.keys() - OUTRE_MER), hauteur), width="stretch")

    territoires = sorted(valeurs.keys() & OUTRE_MER)
    for debut in range(0, len(territoires), 3):
        groupe = territoires[debut:debut + 3]
        for colonne, code in zip(st.columns(len(groupe)), groupe, strict=True):
            with colonne:
                nom = regions[code]["properties"]["nom"]
                st.altair_chart(carte([code], 180).properties(title=nom), width="stretch")

    st.caption(f"[Contours administratifs 2026 – data.gouv.fr]({SOURCE}) · Licence ODbL")
