# InsightFlow AI

Mini-agent d’analyse de données avec Microsoft Foundry, Azure SQL et Streamlit.
L’application utilise l’agent Foundry `InsightFlow-AI` dans le projet
`mcpproject1`. L’agent choisit les outils à appeler et interprète leurs
résultats. L’application Python exécute les outils et affiche les livrables.

## Structure du projet

```text

InsightFlow-AI/
├── agent/
│   ├── foundry.py            # Connexion à l’agent et boucle d’appel
│   └── publier.py            # Publication des outils sur l’agent existant
├── couche_semantique/
│   ├── schema.yaml           # Tables, colonnes, clés et relations Azure SQL
│   ├── indicateurs.yaml      # Formules et définitions métier
│   └── regles_analyse.yaml   # Dimensions et règles de jointure ou de période
├── outils/
│   ├── couche_semantique.py  # Lecture du schéma et des règles métier
│   ├── azure_sql.py          # Requêtes paramétrées en lecture seule
│   ├── livrables.py          # Validation des axes, filtres et graphiques
│   └── contrats.py           # Structures de données communes
├── frontend/
│   ├── app.py                # Conversation Streamlit
│   ├── tableau_de_bord.py    # Filtres, cartes KPI, graphiques et CSV
│   └── carte_geographique.py # Carte des régions françaises
├── .env (gitignore)
└── requirements.txt

```

## Fonctions métier

1. `outils/couche_semantique.py` lit les trois fichiers de
   `couche_semantique/` à chaque appel. La fonction renvoie le sujet,
   le schéma, les indicateurs et les règles d’analyse sous forme de
   dictionnaire. L’agent utilise le sujet pour sélectionner les éléments
   pertinents du catalogue.
2. `outils/azure_sql.py` valide un SELECT T-SQL sur les tables du catalogue
   et lie les paramètres avec le pilote Microsoft. Il renvoie jusqu’à 500
   lignes et indique si le résultat est partiel. Les résultats sont transmis
   au projet Foundry pour l’analyse. Configurez l’identité Entra avec les
   droits de lecture nécessaires dans la base.
3. `outils/livrables.py` valide la configuration d’un tableau de bord, d’un
   graphique, d’un tableau ou d’un export CSV. Les cartes KPI se recalculent
   avec les filtres. Les cartes géographiques utilisent un nom ou un code INSEE
   et une valeur par région. Les décimaux SQL sont conservés en texte dans les
   tableaux et les CSV pour préserver leur précision, puis convertis en
   nombres pour le tracé.

## Lancer le mini-agent

Depuis la racine du projet, avec Python 3.12.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
test -f .env || cp .env.example .env
```

Renseignez dans `.env` l’URL de votre projet Foundry et le nom de votre
agent, puis le nom d’hôte du serveur SQL et celui de la base Azure SQL.
Si vous avez déjà ouvert une session Azure CLI avec un `AZURE_CONFIG_DIR`
dédié, utilisez le même Terminal. Pour ouvrir une nouvelle session, lancez
`az login`. Sur un Mac avec Homebrew, le pilote SQL utilise OpenSSL 3.
Installez-le avec `brew install openssl@3` s’il manque.

```sh
export DYLD_LIBRARY_PATH="$(brew --prefix openssl@3)/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"
.venv/bin/python -m streamlit run frontend/app.py
```

Exemple de question à essayer dans Streamlit.

> Compare le montant des commandes enregistrées par région et explique
> les deux principaux écarts.

Si un tableau de bord aide à lire les résultats, l’agent le propose après
avoir répondu. Répondez « Oui » pour le générer. Une demande explicite de
tableau de bord déclenche directement sa création.
Le tableau de bord s’ouvre dans une vue de rapport avec les filtres, les
indicateurs et les graphiques sur la même page. Le bouton « Retour au chat »
ramène à la conversation, où vous pouvez rouvrir le rapport.

Pour essayer les deux cartes, demandez un tableau de bord du montant des
commandes par région avec une carte géographique, une carte KPI du total
et un filtre région. Le fond local est issu des [Contours administratifs
2026 de data.gouv.fr](https://www.data.gouv.fr/datasets/contours-administratifs)
et distribué sous [licence ODbL](https://opendatacommons.org/licenses/odbl/1-0/).

La définition du chiffre d’affaires et les statuts à retenir restent des
choix métier à renseigner dans `couche_semantique/indicateurs.yaml`.

## Mettre à jour les outils dans Foundry

Après une modification des signatures d’outils ou des instructions dans
`agent/publier.py`, lancez `.venv/bin/python -m agent.publier` pour créer une
version de l’agent en conservant sa configuration Copilot et son modèle.
Une modification des YAML est chargée lors du prochain appel à la couche
sémantique. `.venv/bin/python -m agent.foundry` envoie un message de contrôle.

[Documentation Microsoft sur l’appel de fonctions](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/function-calling)
