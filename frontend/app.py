import logging
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from agent.foundry import Conversation, configuration_foundry
from frontend.tableau_de_bord import afficher_livrable

logger = logging.getLogger(__name__)

NOM_AGENT = "InsightFlow AI"
LOGO = Path(__file__).resolve().parents[1] / "logo" / "InsightFlow AI transparent.png"
AVATAR_AGENT = LOGO if LOGO.is_file() else ":material/insights:"
STYLE_ACCUEIL = Path(__file__).with_name("accueil.css")
STYLE_RAPPORT = Path(__file__).with_name("rapport.css")

FOCUS_INITIAL = """
<script>
(() => {
  const activerChamp = () => {
    if (window.insightFlowFocusInitial) return true;
    const champ = document.querySelector('[data-testid="stChatInput"] textarea:not(:disabled)');
    if (!champ) return false;
    window.insightFlowFocusInitial = true;
    const actif = document.activeElement;
    if (!actif || actif === document.body || actif === document.documentElement) {
      champ.focus({preventScroll: true});
    }
    return true;
  };
  if (!activerChamp()) {
    const observation = new MutationObserver(() => {
      if (activerChamp()) observation.disconnect();
    });
    observation.observe(document.body, {
      childList: true, subtree: true, attributes: true, attributeFilter: ['disabled'],
    });
    window.setTimeout(() => observation.disconnect(), 5000);
  }
})();
</script>
"""

INDICATEUR_ATTENTE = """
<style>
  .insightflow-attente {
    display: inline-block;
    position: relative;
    width: 28px;
    height: 28px;
    vertical-align: middle;
    animation: insightflow-rotation 1.15s linear infinite;
  }
  .insightflow-attente span {
    position: absolute;
    top: 11px;
    left: 11px;
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: currentColor;
  }
  .insightflow-attente span:nth-child(1) { transform: translateY(-8px); }
  .insightflow-attente span:nth-child(2) { transform: rotate(120deg) translateY(-8px); opacity: .7; }
  .insightflow-attente span:nth-child(3) { transform: rotate(240deg) translateY(-8px); opacity: .45; }
  @keyframes insightflow-rotation { to { transform: rotate(360deg); } }
  @media (prefers-reduced-motion: reduce) {
    .insightflow-attente { animation: none; }
  }
</style>
<div class="insightflow-attente" role="status" aria-label="L’agent prépare sa réponse">
  <span aria-hidden="true"></span><span aria-hidden="true"></span><span aria-hidden="true"></span>
</div>
"""

st.set_page_config(page_title=NOM_AGENT, layout="wide")
st.html(STYLE_ACCUEIL)

load_dotenv()
try:
    configuration_foundry()
except ValueError as erreur:
    st.info(str(erreur))
    st.stop()

if "conversation" not in st.session_state:
    st.session_state.conversation = Conversation()
    st.session_state.messages = []


def afficher_contenu(message: dict, indice: int) -> None:
    st.markdown(message["texte"])
    for position, livrable in enumerate(message["livrables"]):
        cle = f"message-{indice}-livrable-{position}"
        if livrable["type"] == "tableau_de_bord":
            st.button(
                f"Ouvrir le tableau de bord · {livrable['configuration']['titre']}",
                icon=":material/dashboard:",
                key=f"ouvrir-{cle}",
                on_click=ouvrir_rapport,
                args=(indice, position),
            )
        else:
            afficher_livrable(livrable, cle)


def afficher_message(message: dict, indice: int) -> None:
    message_agent = message["role"] == "assistant"
    with st.chat_message(
        NOM_AGENT if message_agent else "user",
        avatar=AVATAR_AGENT if message_agent else None,
    ):
        nom = NOM_AGENT if message_agent else "Vous"
        st.markdown(f"**{nom}**")
        afficher_contenu(message, indice)


def afficher_entete(premier_ecran: bool) -> None:
    with st.container(key="accueil" if premier_ecran else "entete-agent"):
        if LOGO.is_file():
            st.image(LOGO, width=240 if premier_ecran else 120)
        else:
            st.title(NOM_AGENT, text_alignment="center")
        if premier_ecran:
            st.header("Bienvenue", anchor=False, text_alignment="center")
            st.markdown(
                "Que souhaitez-vous analyser aujourd’hui ?",
                text_alignment="center",
            )


def ouvrir_rapport(indice: int, position: int) -> None:
    st.session_state.rapport_actif = (indice, position)


def revenir_au_chat() -> None:
    st.session_state.pop("rapport_actif", None)


messages = st.session_state.messages
if (rapport_actif := st.session_state.get("rapport_actif")) is not None:
    indice, position = rapport_actif
    livrable = messages[indice]["livrables"][position]
    st.html(STYLE_RAPPORT)
    with st.container(key="rapport"):
        titre, retour = st.columns([5, 1], vertical_alignment="center")
        titre.title(livrable["configuration"]["titre"], anchor=False)
        retour.button("Retour au chat", icon=":material/arrow_back:", on_click=revenir_au_chat)
        afficher_livrable(
            livrable,
            f"message-{indice}-livrable-{position}",
            page_rapport=True,
        )
    st.stop()

question = st.chat_input("Posez une question sur vos données")
afficher_entete(not (messages or question))

for indice, message in enumerate(messages):
    afficher_message(message, indice)

# Le script est statique et s’exécute une seule fois par chargement du navigateur.
st.html(FOCUS_INITIAL, unsafe_allow_javascript=True)
if question:
    message = {"role": "user", "texte": question, "livrables": []}
    messages.append(message)
    afficher_message(message, len(messages) - 1)
    with st.chat_message(NOM_AGENT, avatar=AVATAR_AGENT):
        st.markdown(f"**{NOM_AGENT}**")
        attente = st.empty()
        attente.html(INDICATEUR_ATTENTE)
        try:
            texte, livrables = st.session_state.conversation.repondre(question)
        except Exception as erreur:
            logger.error("Échec de la requête Foundry (%s)", type(erreur).__name__)
            texte = (
                "La demande a échoué. Vérifiez votre connexion Azure et la configuration "
                "du projet Foundry. Si l’erreur persiste, actualisez la page."
            )
            livrables = []
        finally:
            attente.empty()
        message = {"role": "assistant", "texte": texte, "livrables": livrables}
        messages.append(message)
        for position, livrable in enumerate(livrables):
            if livrable["type"] == "tableau_de_bord":
                ouvrir_rapport(len(messages) - 1, position)
                st.rerun()
        afficher_contenu(message, len(messages) - 1)
