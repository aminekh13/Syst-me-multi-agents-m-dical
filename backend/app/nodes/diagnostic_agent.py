"""
diagnostic_agent.py – Diagnostic Agent node (optimized for speed).
- Questions 1-5: NO LLM call, instant response
- After Q5: single LLM call with reduced tokens + timeout
"""
import logging
import os
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langchain_openai import ChatOpenAI

from app.state import MedicalState
from app.tools.patient_tools import CLINICAL_QUESTIONS
from app.tools.care_tools import recommend_interim_care

logger = logging.getLogger(__name__)

DIAGNOSTIC_SYSTEM_PROMPT = """Tu es un agent de synthèse clinique préliminaire (exercice académique).
Produis une synthèse CONCISE et structurée. Sois bref et factuel.
Ne pose PAS de diagnostic. Ce système ne remplace pas une consultation médicale."""


def _get_llm():
    """Fast LLM — low tokens, low temperature, with timeout."""
    return ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0.1,
        max_tokens=600,          # reduced from 1500 → much faster
        timeout=30,              # 30s hard timeout
        max_retries=1,
        api_key=os.getenv("OPENAI_API_KEY"),
    )


def diagnostic_agent_node(state: MedicalState) -> MedicalState:
    question_count = state.get("question_count", 0)
    patient_answers = state.get("patient_answers", [])
    initial_case = state.get("patient_initial_case", "")

    # ── Phase 1: Questions 1-5 — NO LLM, instant ──────────────────────────
    if question_count < 5:
        current_question = CLINICAL_QUESTIONS[question_count]
        logger.info(f"DiagnosticAgent → Q{question_count + 1}/5 (no LLM)")
        return {
            **state,
            "question_count": question_count,
            "consultation_status": "diagnosing",
            "messages": [AIMessage(content=current_question, name="diagnostic_agent")],
        }

    # ── Phase 2: All 5 answers → ONE fast LLM call ────────────────────────
    logger.info("DiagnosticAgent → synthesis (1 LLM call)")

    # Compact Q&A to reduce token count
    qa_text = "\n".join(
        f"Q{i+1}: {qa['question'][:60]}...\nR{i+1}: {qa['answer']}"
        for i, qa in enumerate(patient_answers)
    )

    # Tighter, shorter prompt → fewer tokens → faster response
    prompt = (
        f"Cas: {initial_case[:300]}\n\n"
        f"Q/R:\n{qa_text}\n\n"
        "Synthèse clinique préliminaire (5 points max, 3 phrases chacun):\n"
        "1. Symptômes principaux\n"
        "2. Durée/évolution\n"
        "3. Facteurs identifiés\n"
        "4. Signaux d'alerte (ou: aucun)\n"
        "5. Conclusion prudente\n\n"
        "IMPORTANT: Synthèse préliminaire uniquement, pas de diagnostic."
    )

    llm = _get_llm()
    try:
        response = llm.invoke([
            SystemMessage(content=DIAGNOSTIC_SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ])
        diagnostic_summary = response.content
    except Exception as e:
        logger.error(f"LLM error: {e}")
        # Fallback: build summary from answers without LLM
        diagnostic_summary = _fallback_summary(initial_case, patient_answers)

    # Interim care — no LLM, pure logic
    care_result = recommend_interim_care.invoke({"diagnostic_summary": diagnostic_summary})
    interim_care = care_result if isinstance(care_result, str) else str(care_result)

    return {
        **state,
        "diagnostic_summary": diagnostic_summary,
        "interim_care": interim_care,
        "consultation_status": "awaiting_physician",
        "messages": [AIMessage(
            content=f"**Synthèse clinique préliminaire :**\n\n{diagnostic_summary}\n\n---\n\n{interim_care}",
            name="diagnostic_agent",
        )],
    }


def _fallback_summary(initial_case: str, answers: list) -> str:
    """Instant fallback summary if LLM times out."""
    ans_text = "\n".join(f"- {a['answer']}" for a in answers)
    return (
        f"**1. Symptômes principaux**\n{initial_case[:200]}\n\n"
        f"**2. Informations recueillies**\n{ans_text}\n\n"
        "**3. Conclusion préliminaire**\nSynthèse générée sans LLM (timeout). "
        "Le médecin doit examiner les réponses directement.\n\n"
        "_Ce système ne remplace pas une consultation médicale._"
    )
