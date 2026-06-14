"""
server.py – MCP Server exposing medical tools.
Run with: python server.py
"""
import json
import logging
import os
from pathlib import Path
from mcp.server.fastmcp import FastMCP

logger = logging.getLogger(__name__)

mcp = FastMCP("medical_mcp")

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)

RED_FLAGS = [
    "douleur thoracique", "essoufflement sévère", "perte de connaissance",
    "paralysie", "confusion", "convulsion", "hémorragie", "détresse respiratoire",
]

TRIAGE_PROTOCOLS = {
    "respiratory": {
        "name": "Syndrome respiratoire",
        "questions": [
            "Avez-vous de la toux ? Si oui, est-elle sèche ou productive ?",
            "Avez-vous des difficultés à respirer ou une sensation d'oppression ?",
            "Avez-vous de la fièvre ? Si oui, quelle est votre température ?",
            "Avez-vous été en contact avec des personnes malades récemment ?",
            "Prenez-vous des médicaments pour des maladies respiratoires ?",
        ],
    },
    "digestive": {
        "name": "Syndrome digestif",
        "questions": [
            "Avez-vous des nausées, vomissements ou diarrhées ?",
            "Avez-vous des douleurs abdominales ? Si oui, où exactement ?",
            "Avez-vous mangé quelque chose d'inhabituel récemment ?",
            "Avez-vous de la fièvre associée aux symptômes digestifs ?",
            "Ces symptômes ont-ils déjà été vécus auparavant ?",
        ],
    },
    "neurological": {
        "name": "Syndrome neurologique",
        "questions": [
            "Avez-vous des maux de tête, vertiges ou troubles de l'équilibre ?",
            "Avez-vous des troubles de la vision ou de la parole ?",
            "Avez-vous eu des épisodes de perte de connaissance ou de convulsions ?",
            "Prenez-vous des anticoagulants ou avez-vous des antécédents d'AVC ?",
            "Ces symptômes sont-ils apparus soudainement ou progressivement ?",
        ],
    },
}


@mcp.tool()
def check_red_flags_mcp(patient_text: str) -> dict:
    """
    Scans patient-reported text for medical red flags requiring urgent attention.
    Returns a structured risk assessment.
    """
    text_lower = patient_text.lower()
    detected = [flag for flag in RED_FLAGS if flag in text_lower]
    is_urgent = len(detected) > 0
    return {
        "is_urgent": is_urgent,
        "detected_flags": detected,
        "risk_level": "ÉLEVÉ" if is_urgent else "FAIBLE",
        "recommendation": (
            "Consultation médicale urgente recommandée (15 / 112)."
            if is_urgent
            else "Surveillance et consultation dans les 24-48h si aggravation."
        ),
    }


@mcp.tool()
def get_triage_protocol(syndrome_type: str) -> dict:
    """
    Returns a structured triage protocol for a given syndrome type.
    syndrome_type: 'respiratory', 'digestive', or 'neurological'.
    """
    protocol = TRIAGE_PROTOCOLS.get(syndrome_type.lower())
    if not protocol:
        return {
            "error": f"Type '{syndrome_type}' inconnu.",
            "available_types": list(TRIAGE_PROTOCOLS.keys()),
        }
    return protocol


@mcp.tool()
def save_consultation_summary(thread_id: str, summary: dict) -> dict:
    """Persists a consultation summary to the local data store."""
    file_path = DATA_DIR / f"consultation_{thread_id}.json"
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        return {"status": "saved", "path": str(file_path)}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@mcp.tool()
def get_consultation_history(thread_id: str) -> dict:
    """Retrieves a previously saved consultation summary."""
    file_path = DATA_DIR / f"consultation_{thread_id}.json"
    if not file_path.exists():
        return {"error": f"Aucune consultation trouvée pour thread_id: {thread_id}"}
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        return {"error": str(e)}


if __name__ == "__main__":
    import uvicorn

    # FastMCP.run() ne supporte pas host/port selon les versions.
    # On récupère l'app ASGI et on la sert via uvicorn directement.
    port = int(os.environ.get("MCP_PORT", 8001))

    # Essayer les différentes APIs selon la version de fastmcp installée
    asgi_app = None
    for method in ("sse_app", "get_asgi_app", "http_app", "asgi_app"):
        fn = getattr(mcp, method, None)
        if callable(fn):
            asgi_app = fn()
            break

    if asgi_app is not None:
        uvicorn.run(asgi_app, host="0.0.0.0", port=port)
    else:
        # Dernier recours : mcp.run() sans host/port (utilise les vars d'env)
        os.environ.setdefault("HOST", "0.0.0.0")
        os.environ.setdefault("PORT", str(port))
        mcp.run(transport="sse")
