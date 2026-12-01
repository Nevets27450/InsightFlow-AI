"""Connexion à l’agent Foundry et traitement de ses appels d’outils."""

import json
import logging
import os

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from outils import azure_sql, couche_semantique, livrables as outil_livrables
from outils.contrats import ConfigurationLivrable, ResultatSQL, TypeLivrable, Valeur

logger = logging.getLogger(__name__)


class ArgumentsOutil(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Sujet(ArgumentsOutil):
    sujet: str = Field(description="Question analytique ou domaine métier à documenter.")


class Requete(ArgumentsOutil):
    requete: str = Field(description="Une requête SELECT T-SQL avec des tables qualifiées dbo et des alias de sortie uniques.")
    parametres: list[Valeur] = Field(
        description="Valeurs des paramètres SQL dans l'ordre des marqueurs. Liste vide si aucun."
    )


class DemandeLivrable(ArgumentsOutil):
    type_livrable: TypeLivrable
    resultat_id: str = Field(description="Référence retournée par lire_azure_sql.")
    configuration: ConfigurationLivrable


OUTILS = {
    "lire_couche_semantique": Sujet,
    "lire_azure_sql": Requete,
    "generer_livrable": DemandeLivrable,
}


def configuration_foundry() -> tuple[str, str]:
    endpoint = os.getenv("FOUNDRY_PROJECT_ENDPOINT", "").strip()
    if not endpoint:
        raise ValueError("Renseignez FOUNDRY_PROJECT_ENDPOINT dans .env.")
    nom = os.getenv("FOUNDRY_AGENT_NAME", "").strip()
    if not nom:
        raise ValueError("Renseignez FOUNDRY_AGENT_NAME dans .env.")
    return endpoint, nom


class Conversation:
    def __init__(self):
        self.identifiant: str | None = None
        self.resultats: dict[str, ResultatSQL] = {}

    def executer_outil(self, appel, livrables: list[dict]) -> dict:
        modele = OUTILS.get(appel.name)
        if modele is None:
            return {"erreur": "Outil inconnu."}

        try:
            arguments = modele.model_validate_json(appel.arguments)
            if isinstance(arguments, Sujet):
                return couche_semantique.lire_couche_semantique(arguments.sujet)
            if isinstance(arguments, Requete):
                resultat = TypeAdapter(ResultatSQL).validate_python(
                    azure_sql.lire_azure_sql(arguments.requete, arguments.parametres),
                    strict=True,
                )
                for ligne in resultat["lignes"]:
                    if ligne.keys() != set(resultat["colonnes"]):
                        raise ValueError("Les lignes SQL doivent correspondre aux colonnes.")
                resultat_id = f"sql-{len(self.resultats) + 1}"
                sortie = {"resultat_id": resultat_id, **resultat}
                json.dumps(sortie, allow_nan=False)
                self.resultats[resultat_id] = resultat
                return sortie

            resultat = self.resultats.get(arguments.resultat_id)
            if resultat is None:
                return {"erreur": "Référence SQL inconnue. Obtenez un résultat via lire_azure_sql."}
            configuration = TypeAdapter(ConfigurationLivrable).validate_python(
                outil_livrables.generer_livrable(
                    arguments.type_livrable, resultat, arguments.configuration
                ),
                strict=True,
            )
            livrables.append({
                "type": arguments.type_livrable,
                "donnees": resultat,
                "configuration": configuration,
            })
            return {"livrable_cree": True, "titre": configuration["titre"]}
        except ValidationError:
            return {"erreur": f"Les arguments ou le résultat de {appel.name} sont invalides."}
        except ValueError as erreur:
            return {"erreur": str(erreur)}
        except Exception as erreur:
            logger.error("Échec de %s (%s)", appel.name, type(erreur).__name__)
            return {"erreur": f"L'exécution de {appel.name} a échoué."}

    def traiter(self, client, question: str) -> tuple[str, list[dict]]:
        if self.identifiant is None:
            self.identifiant = client.conversations.create().id

        livrables = []
        entree = [{"role": "user", "content": question}]
        for _ in range(8):
            reponse = client.responses.create(input=entree, conversation=self.identifiant)
            appels = [item for item in reponse.output if item.type == "function_call"]
            if not appels:
                return (
                    reponse.output_text or "L’agent n’a fourni aucune réponse textuelle.",
                    livrables,
                )

            entree = []
            for appel in appels:
                resultat = self.executer_outil(appel, livrables)
                try:
                    sortie = json.dumps(resultat, ensure_ascii=False, allow_nan=False)
                except (TypeError, ValueError):
                    sortie = json.dumps({"erreur": "Le résultat de l'outil doit être compatible JSON."})
                entree.append({
                    "type": "function_call_output",
                    "call_id": appel.call_id,
                    "output": sortie,
                })

        # Termine les appels en attente afin de garder la conversation réutilisable.
        client.responses.create(input=entree, tool_choice="none", conversation=self.identifiant)
        return "La limite d’appels a été atteinte pour cette demande.", livrables

    def repondre(self, question: str) -> tuple[str, list[dict]]:
        from azure.ai.projects import AIProjectClient
        from azure.identity import DefaultAzureCredential

        endpoint, nom = configuration_foundry()
        with DefaultAzureCredential() as identite, AIProjectClient(
            endpoint=endpoint, credential=identite, allow_preview=True
        ) as projet, projet.get_openai_client(agent_name=nom) as client:
            return self.traiter(client, question)


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    texte, _ = Conversation().repondre("Bonjour InsightFlow AI. Présentez-vous en une phrase.")
    print(texte)
