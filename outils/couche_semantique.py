from pathlib import Path

import yaml

DOSSIER_SEMANTIQUE = Path(__file__).resolve().parents[1] / "couche_semantique"


def lire_couche_semantique(sujet: str) -> dict:
    """Retourne le catalogue sémantique et le sujet à analyser."""
    contexte = {"sujet": sujet}
    for nom in ("schema", "indicateurs", "regles_analyse"):
        fichier = DOSSIER_SEMANTIQUE / f"{nom}.yaml"
        with fichier.open(encoding="utf-8") as source:
            try:
                document = yaml.safe_load(source)
            except yaml.YAMLError as erreur:
                raise ValueError(f"YAML invalide dans {fichier.name}.") from erreur
        if not isinstance(document, dict):
            raise ValueError(f"{fichier.name} doit contenir un dictionnaire YAML.")
        contexte[nom] = document

    return contexte
