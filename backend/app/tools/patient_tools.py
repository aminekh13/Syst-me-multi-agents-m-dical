"""
patient_tools.py – LangChain tools for patient interaction.
These tools are used by the DiagnosticAgent node.
"""
from langchain_core.tools import tool


CLINICAL_QUESTIONS = [
    "Quels sont vos symptômes principaux et depuis combien de temps les ressentez-vous ?",
    "Avez-vous de la fièvre, des frissons ou des sueurs nocturnes ?",
    "Avez-vous des antécédents médicaux importants ou prenez-vous des médicaments actuellement ?",
    "Avez-vous récemment voyagé, été en contact avec des personnes malades, ou subi un stress inhabituel ?",
    "Ces symptômes affectent-ils votre capacité à effectuer vos activités quotidiennes ?",
]


@tool
def ask_patient(question_index: int) -> str:
    """
    Returns the clinical question corresponding to the given index (0-4).
    This tool is used by the DiagnosticAgent to sequentially collect
    patient information via 5 structured questions.

    Args:
        question_index: Integer from 0 to 4 indicating which question to retrieve.

    Returns:
        The clinical question string.
    """
    if question_index < 0 or question_index >= len(CLINICAL_QUESTIONS):
        return "Index de question invalide. Veuillez utiliser un index entre 0 et 4."
    return CLINICAL_QUESTIONS[question_index]


@tool
def get_all_questions() -> list[str]:
    """
    Returns all 5 clinical questions as a list.
    Useful for batch retrieval or display purposes.
    """
    return CLINICAL_QUESTIONS
