import math
import os
from contextlib import closing
from datetime import date, datetime, time
from decimal import Decimal
from time import sleep

from sqlglot import exp, parse
from sqlglot.errors import SqlglotError
from sqlglot.optimizer.scope import Scope, traverse_scope

from outils.couche_semantique import lire_couche_semantique
from outils.contrats import ResultatSQL, Valeur

LIMITE_LIGNES = 500


def valider_requete(requete: str, parametres: list[Valeur], tables: set[str]) -> None:
    """Vérifie une requête de lecture avant de la transmettre au pilote."""
    try:
        instructions = [
            instruction
            for instruction in parse(requete, read="tsql")
            if instruction is not None and not isinstance(instruction, exp.Semicolon)
        ]
        if len(instructions) != 1 or not isinstance(instructions[0], (exp.Select, exp.SetOperation)):
            raise ValueError("Fournissez une seule requête SELECT.")

        lecture = instructions[0]
        if lecture.find(
            exp.Into, exp.DML, exp.DDL, exp.Command, exp.NextValueFor, exp.Parameter,
            exp.SessionParameter, exp.WithTableHint, exp.QueryOption, exp.Lock, exp.Anonymous,
        ):
            raise ValueError("La requête contient une opération ou une fonction SQL non autorisée.")

        sources = set()
        tables_cte = set()
        for scope in traverse_scope(lecture):
            for relation, origine in scope.selected_sources.values():
                if isinstance(relation, exp.Table) and isinstance(origine, Scope):
                    tables_cte.add(id(relation))
                elif isinstance(origine, exp.Table):
                    sources.add(id(origine))

        if not sources:
            raise ValueError("La requête doit lire une table de la couche sémantique.")
        for table in lecture.find_all(exp.Table):
            if id(table) in tables_cte and isinstance(table.this, exp.Identifier):
                continue
            if id(table) not in sources or not all(isinstance(partie, exp.Identifier) for partie in table.parts):
                raise ValueError("La requête contient une source SQL non autorisée.")
            nom = ".".join(partie.name for partie in table.parts).lower()
            if nom not in tables:
                raise ValueError("Utilisez les noms complets des tables définies dans la couche sémantique.")

        marqueurs = list(lecture.find_all(exp.Placeholder))
        if len(marqueurs) != len(parametres) or any(marqueur.this for marqueur in marqueurs):
            raise ValueError("Fournissez une valeur pour chaque marqueur SQL ?.")
    except SqlglotError as erreur:
        raise ValueError("La requête T-SQL est invalide ou contient une syntaxe non prise en charge.") from erreur


def convertir_valeur(valeur) -> Valeur:
    if isinstance(valeur, Decimal):
        return format(valeur, "f")
    if isinstance(valeur, (date, datetime, time)):
        return valeur.isoformat()
    if isinstance(valeur, float) and not math.isfinite(valeur):
        raise ValueError("La requête a renvoyé un nombre non fini.")
    if valeur is None or isinstance(valeur, (str, int, float, bool)):
        return valeur
    raise ValueError("Un type SQL du résultat ne peut pas être transmis à l’agent.")


def lire_azure_sql(requete: str, parametres: list[Valeur]) -> ResultatSQL:
    """Exécute une seule requête de lecture et retourne jusqu’à 500 lignes."""
    from mssql_python import Error, connect

    schema = lire_couche_semantique("SQL")["schema"]
    valider_requete(requete, parametres, set(schema["tables"]))
    serveur = os.getenv("AZURE_SQL_SERVER", "").strip()
    base = os.getenv("AZURE_SQL_DATABASE", "").strip()
    if not serveur or not base:
        raise ValueError("Renseignez AZURE_SQL_SERVER et AZURE_SQL_DATABASE dans .env.")

    chaine = (
        f"Server={serveur},1433;Database={base};"
        "Authentication=ActiveDirectoryDefault;Encrypt=yes;TrustServerCertificate=no;"
    )
    for tentative in range(4):
        try:
            connexion = connect(chaine, autocommit=True, timeout=60)
            break
        except Error as erreur:
            if "40613" not in str(erreur) or tentative == 3:
                raise
            sleep(5 * (tentative + 1))

    with closing(connexion), closing(connexion.cursor()) as curseur:
        connexion.timeout = 30
        curseur.execute(requete, parametres)
        colonnes = [colonne[0] for colonne in curseur.description]
        if any(not colonne for colonne in colonnes) or len(set(colonnes)) != len(colonnes):
            raise ValueError("Donnez un alias unique à chaque colonne du résultat.")
        lignes = curseur.fetchmany(LIMITE_LIGNES + 1)
        return {
            "colonnes": colonnes,
            "lignes": [
                dict(zip(colonnes, map(convertir_valeur, ligne), strict=True))
                for ligne in lignes[:LIMITE_LIGNES]
            ],
            "tronque": len(lignes) > LIMITE_LIGNES,
        }
