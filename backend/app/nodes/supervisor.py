"""
supervisor.py – Supervisor node.
Orchestrates the workflow by deciding which agent runs next.
"""
import logging
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.state import MedicalState

logger = logging.getLogger(__name__)

SUPERVISOR_SYSTEM_PROMPT = """Tu es le Superviseur d'un système multi-agents d'orientation clinique préliminaire.
Ton rôle est d'orchestrer le workflow médical en décidant quelle étape vient ensuite.

Règles de routage :
- Si la consultation vient de démarrer et qu'il n'y a pas encore de résumé diagnostique → "diagnostic_agent"
- Si le diagnostic_agent a terminé ses 5 questions ET produit une synthèse clinique → "physician_review"
- Si la revue du médecin est complète (physician_treatment renseigné) → "report_agent"
- Si le rapport final est généré → "FINISH"

IMPORTANT : Ce système ne produit qu'une orientation clinique préliminaire.
Il ne remplace pas une consultation médicale réelle.

Réponds UNIQUEMENT avec l'une de ces valeurs exactes : diagnostic_agent, physician_review, report_agent, FINISH
"""


def supervisor_node(state: MedicalState) -> MedicalState:
    """
    Determines the next agent to run based on the current workflow state.
    """
    question_count = state.get("question_count", 0)
    diagnostic_summary = state.get("diagnostic_summary", "")
    physician_treatment = state.get("physician_treatment", "")
    final_report = state.get("final_report", "")

    # Deterministic routing logic (no LLM call needed for supervisor)
    if final_report:
        next_step = "FINISH"
    elif physician_treatment:
        next_step = "report_agent"
    elif diagnostic_summary and question_count >= 5:
        next_step = "physician_review"
    else:
        next_step = "diagnostic_agent"

    logger.info(f"Supervisor → routing to: {next_step}")

    return {
        **state,
        "next": next_step,
    }
