"""
MedicalState - Shared state for the multi-agent medical workflow graph.
"""
from typing import Annotated, Optional
from typing_extensions import TypedDict, Literal
from langgraph.graph.message import add_messages


class MedicalState(TypedDict, total=False):
    """
    Shared state traversing all graph nodes.
    Each field is optional so nodes only write what they produce.
    """
    # Full conversation history (patient + system messages)
    messages: Annotated[list, add_messages]

    # Supervisor routing decision
    next: Literal[
        "diagnostic_agent",
        "physician_review",
        "report_agent",
        "FINISH",
    ]

    # Patient intake
    patient_initial_case: str          # Free-text from screen 1
    patient_name: str
    patient_age: Optional[int]

    # Diagnostic agent
    question_count: int                # 0-5, tracks how many questions asked
    patient_answers: list[dict]        # [{"question": "...", "answer": "..."}]
    diagnostic_summary: str            # Preliminary clinical synthesis

    # Interim care recommendation
    interim_care: str                  # e.g. "repos, hydratation, surveillance"

    # Physician review (Human-in-the-Loop)
    physician_notes: str               # Physician freehand notes
    physician_treatment: str           # Treatment / conduct to adopt

    # Final report
    final_report: str                  # Markdown-formatted final report

    # Metadata
    thread_id: str
    consultation_status: Literal[
        "started",
        "diagnosing",
        "awaiting_physician",
        "reporting",
        "completed",
    ]
