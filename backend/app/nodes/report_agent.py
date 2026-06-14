"""
report_agent.py – Report Agent node (optimized for speed).
Reduced prompt + tokens for faster generation.
"""
import logging
import os
from datetime import datetime
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.state import MedicalState

logger = logging.getLogger(__name__)

DISCLAIMER = (
    "\n\n---\n\n"
    "> ⚕️ **AVERTISSEMENT** : Rapport généré par un système d'orientation clinique préliminaire "
    "à des fins **académiques** (Pr. Mohamed YOUSSFI). **Ce système ne remplace pas une "
    "consultation médicale.** Aucun diagnostic définitif. Consultez un professionnel de santé."
)


def _get_llm():
    return ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0.1,
        max_tokens=800,          # reduced from 2500 → much faster
        timeout=40,
        max_retries=1,
        api_key=os.getenv("OPENAI_API_KEY"),
    )


def report_agent_node(state: MedicalState) -> MedicalState:
    logger.info("ReportAgent → generating final report (optimized)")

    patient_name     = state.get("patient_name", "Patient")
    patient_age      = state.get("patient_age", "N/A")
    initial_case     = state.get("patient_initial_case", "")
    diagnostic_summary = state.get("diagnostic_summary", "")
    interim_care     = state.get("interim_care", "")
    physician_treatment = state.get("physician_treatment", "")
    physician_notes  = state.get("physician_notes", "")
    patient_answers  = state.get("patient_answers", [])
    thread_id        = state.get("thread_id", "N/A")
    now              = datetime.now().strftime("%d/%m/%Y %H:%M")

    # Compact Q&A
    qa_text = "\n".join(
        f"Q{i+1}: {qa['answer'][:120]}" for i, qa in enumerate(patient_answers)
    )

    prompt = (
        f"Génère un rapport médical préliminaire structuré en Markdown.\n\n"
        f"Patient: {patient_name}, {patient_age} ans | Ref: {thread_id[:8].upper()} | Date: {now}\n"
        f"Cas: {initial_case[:250]}\n"
        f"Réponses: {qa_text}\n"
        f"Synthèse: {diagnostic_summary[:400]}\n"
        f"Recommandation: {interim_care[:200]}\n"
        f"Traitement médecin: {physician_treatment}\n"
        f"Notes: {physician_notes}\n\n"
        "Structure: # Rapport | ## Patient | ## Motif | ## Synthèse | "
        "## Recommandations | ## Traitement médecin | ## Conclusion\n"
        "Sois concis. Mentionne que c'est préliminaire."
    )

    llm = _get_llm()
    try:
        response = llm.invoke([
            SystemMessage(content="Tu génères des rapports d'orientation clinique préliminaire concis en Markdown."),
            HumanMessage(content=prompt),
        ])
        final_report = response.content + DISCLAIMER
    except Exception as e:
        logger.error(f"LLM error in report: {e}")
        final_report = _fallback_report(state, now) + DISCLAIMER

    return {
        **state,
        "final_report": final_report,
        "consultation_status": "completed",
        "messages": [AIMessage(content=final_report, name="report_agent")],
    }


def _fallback_report(state: dict, now: str) -> str:
    """Instant fallback if LLM times out."""
    answers = state.get("patient_answers", [])
    qa = "\n".join(f"- Q{i+1}: {a['answer']}" for i, a in enumerate(answers))
    return (
        f"# Rapport d'Orientation Clinique Préliminaire\n\n"
        f"## Patient\n**{state.get('patient_name')}** — {state.get('patient_age')} ans — {now}\n\n"
        f"## Motif\n{state.get('patient_initial_case', '')}\n\n"
        f"## Anamnèse\n{qa}\n\n"
        f"## Synthèse clinique\n{state.get('diagnostic_summary', '')}\n\n"
        f"## Recommandations intermédiaires\n{state.get('interim_care', '')}\n\n"
        f"## Traitement — Médecin traitant\n{state.get('physician_treatment', '')}\n\n"
        f"**Notes :** {state.get('physician_notes', '')}\n\n"
        f"## Conclusion\nConsultation complétée. Rapport généré automatiquement."
    )
