"""
care_tools.py – LangChain tools for interim care recommendations.
"""
from langchain_core.tools import tool


RED_FLAG_KEYWORDS = [
    "douleur thoracique", "chest pain", "essoufflement sévère", "perte de connaissance",
    "paralysie", "confusion", "sang", "hémorragie", "convulsion", "détresse",
    "difficultés respiratoires", "douleur intense",
]


@tool
def recommend_interim_care(diagnostic_summary: str) -> str:
    """
    Generates a prudent, general interim care recommendation based on a
    preliminary clinical synthesis. This recommendation is intermediate and
    does not replace a physician's opinion.

    Args:
        diagnostic_summary: The preliminary clinical synthesis text produced
                            by the DiagnosticAgent.

    Returns:
        A structured interim care recommendation string in French.
    """
    summary_lower = diagnostic_summary.lower()
    has_red_flags = any(flag in summary_lower for flag in RED_FLAG_KEYWORDS)

    if has_red_flags:
        return (
            "⚠️ RECOMMANDATION INTERMÉDIAIRE (URGENCE POSSIBLE) :\n"
            "• Consulter immédiatement un médecin ou appeler le 15 (SAMU) / 112 (urgences).\n"
            "• Ne pas rester seul(e) et surveiller l'évolution des symptômes.\n"
            "• En cas d'aggravation rapide, se rendre aux urgences sans délai.\n"
            "• Éviter tout effort physique supplémentaire.\n\n"
            "⚠️ Ce système ne remplace pas une consultation médicale. "
            "Les recommandations ci-dessus sont préliminaires et indicatives uniquement."
        )
    else:
        return (
            "📋 RECOMMANDATION INTERMÉDIAIRE :\n"
            "• Repos suffisant (7-8 heures de sommeil, activité réduite).\n"
            "• Hydratation adéquate (1,5 à 2 litres d'eau par jour).\n"
            "• Surveillance de l'évolution des symptômes pendant 24-48 heures.\n"
            "• Consulter rapidement un médecin en cas d'aggravation, de fièvre élevée (>39°C) "
            "ou d'apparition de nouveaux symptômes.\n"
            "• Éviter l'automédication sans avis médical.\n\n"
            "ℹ️ Ce système ne remplace pas une consultation médicale. "
            "Les recommandations ci-dessus sont préliminaires et indicatives uniquement."
        )


@tool
def check_red_flags(symptoms_text: str) -> dict:
    """
    Scans patient-reported symptoms for potential red flags that warrant
    urgent medical attention.

    Args:
        symptoms_text: Combined text of patient answers and symptoms.

    Returns:
        A dict with 'has_red_flags' (bool) and 'detected_flags' (list of strings).
    """
    text_lower = symptoms_text.lower()
    detected = [flag for flag in RED_FLAG_KEYWORDS if flag in text_lower]
    return {
        "has_red_flags": len(detected) > 0,
        "detected_flags": detected,
    }
