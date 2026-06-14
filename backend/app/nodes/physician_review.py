"""
physician_review.py – Physician Review node (Human-in-the-Loop).
This node raises an interrupt so the graph pauses and waits for the
treating physician to provide their assessment before the report is generated.
"""
import logging
from langchain_core.messages import AIMessage
from langgraph.types import interrupt

from app.state import MedicalState

logger = logging.getLogger(__name__)


def physician_review_node(state: MedicalState) -> MedicalState:
    """
    Human-in-the-Loop node.

    When first reached, this node calls `interrupt()` which pauses the graph
    and returns control to the caller (API layer). The FastAPI endpoint stores
    the thread and waits for the physician to POST their review via
    POST /consultation/resume.

    On resume, LangGraph re-enters this node with the updated state containing
    `physician_treatment` and `physician_notes`, so we simply pass through.
    """
    physician_treatment = state.get("physician_treatment", "")

    if not physician_treatment:
        # ── First time here: pause and wait for physician input ────────────
        logger.info("PhysicianReview → interrupting for human review")

        diagnostic_summary = state.get("diagnostic_summary", "")
        interim_care = state.get("interim_care", "")

        # interrupt() raises an internal LangGraph signal that suspends
        # the graph execution and surfaces the payload to the caller.
        physician_input = interrupt({
            "message": "En attente de la revue du médecin traitant.",
            "diagnostic_summary": diagnostic_summary,
            "interim_care": interim_care,
            "instructions": (
                "Veuillez examiner la synthèse clinique préliminaire et "
                "renseigner votre traitement / conduite à tenir."
            ),
        })

        # After resume, physician_input contains the physician's data
        return {
            **state,
            "physician_treatment": physician_input.get("physician_treatment", ""),
            "physician_notes": physician_input.get("physician_notes", ""),
            "consultation_status": "reporting",
            "messages": [
                AIMessage(
                    content=(
                        f"**Revue du médecin traitant :**\n\n"
                        f"Traitement / conduite à tenir : {physician_input.get('physician_treatment', '')}\n\n"
                        f"Notes : {physician_input.get('physician_notes', '')}"
                    ),
                    name="physician_review",
                )
            ],
        }

    # ── Already has physician data (resumed state) ──────────────────────────
    logger.info("PhysicianReview → physician data present, passing through")
    return {
        **state,
        "consultation_status": "reporting",
    }
