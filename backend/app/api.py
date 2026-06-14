"""
api.py – FastAPI application exposing the LangGraph medical workflow.
"""
import uuid
import logging
from typing import Optional
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage

from app.graph import compiled_graph
from app.tools.patient_tools import CLINICAL_QUESTIONS

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ── App ────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Système d'Orientation Clinique Préliminaire",
    description=(
        "API multi-agents LangGraph pour l'orientation clinique préliminaire. "
        "Projet académique — Pr. Mohamed YOUSSFI. "
        "Ce système ne remplace pas une consultation médicale."
    ),
    version="1.0.0",
    contact={"name": "Projet académique LangGraph"},
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Pydantic Schemas ───────────────────────────────────────────────────────

class StartSessionRequest(BaseModel):
    patient_name: str = Field(..., description="Nom complet du patient", example="Marie Dupont")
    patient_age: Optional[int] = Field(None, description="Âge du patient en années", example=42)

class StartSessionResponse(BaseModel):
    thread_id: str
    message: str

class StartConsultationRequest(BaseModel):
    thread_id: str = Field(..., description="Thread ID obtenu via /sessions/start")
    patient_initial_case: str = Field(..., description="Description initiale des symptômes", example="Toux sèche depuis 3 jours, fièvre légère à 38°C")
    patient_name: str = Field(..., example="Marie Dupont")
    patient_age: Optional[int] = Field(None, example=42)

class ConsultationResponse(BaseModel):
    thread_id: str
    status: str
    message: Optional[str] = None
    question: Optional[str] = None
    question_number: Optional[int] = None
    total_questions: int = 5
    diagnostic_summary: Optional[str] = None
    interim_care: Optional[str] = None
    awaiting_physician: bool = False
    final_report: Optional[str] = None

class ResumeRequest(BaseModel):
    thread_id: str
    patient_answer: Optional[str] = Field(None, example="Oui, toux sèche persistante depuis 3 jours")
    physician_treatment: Optional[str] = Field(None, example="Paracétamol 1g × 3/j, repos, hydratation")
    physician_notes: Optional[str] = Field(None, example="Surveillance température. Consulter si > 39°C.")
    resume_type: str = Field(..., description="'patient_answer' ou 'physician_review'")

class PhysicianReviewRequest(BaseModel):
    thread_id: str
    physician_treatment: str = Field(..., example="Paracétamol 1g × 3/j pendant 5 jours, repos")
    physician_notes: Optional[str] = Field("", example="Réévaluation dans 48h si pas d'amélioration")

class HealthResponse(BaseModel):
    status: str
    service: str
    version: str

# ── Helpers ────────────────────────────────────────────────────────────────

def _get_state(thread_id: str) -> dict:
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = compiled_graph.get_state(config)
    return snapshot.values if snapshot else {}


def _build_response(thread_id: str, state: dict) -> ConsultationResponse:
    status = state.get("consultation_status", "started")
    question_count = state.get("question_count", 0)
    messages = state.get("messages", [])
    last_message = messages[-1].content if messages else None

    resp = ConsultationResponse(
        thread_id=thread_id,
        status=status,
        message=last_message,
        diagnostic_summary=state.get("diagnostic_summary"),
        interim_care=state.get("interim_care"),
        awaiting_physician=(status == "awaiting_physician"),
        final_report=state.get("final_report"),
    )

    if status == "diagnosing" and question_count < 5:
        resp.question = CLINICAL_QUESTIONS[question_count]
        resp.question_number = question_count + 1

    return resp

# ── Endpoints ──────────────────────────────────────────────────────────────

@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check():
    """Vérifie l'état du service."""
    return HealthResponse(status="ok", service="Orientation Clinique Préliminaire", version="1.0.0")


@app.post("/sessions/start", response_model=StartSessionResponse, tags=["Session"])
async def start_session(request: StartSessionRequest):
    """
    Crée un nouveau thread de consultation et retourne un thread_id unique.
    Ce thread_id est requis pour tous les appels suivants.
    """
    thread_id = str(uuid.uuid4())
    return StartSessionResponse(
        thread_id=thread_id,
        message=f"Session créée pour {request.patient_name}. Utilisez thread_id={thread_id} pour démarrer la consultation.",
    )


@app.post("/consultation/start", response_model=ConsultationResponse, tags=["Consultation"])
async def start_consultation(request: StartConsultationRequest):
    """
    Démarre le workflow de consultation.
    Initialise l'état du graphe et retourne la première question au patient.
    """
    config = {"configurable": {"thread_id": request.thread_id}}

    initial_state = {
        "patient_name": request.patient_name,
        "patient_age": request.patient_age,
        "patient_initial_case": request.patient_initial_case,
        "patient_answers": [],
        "question_count": 0,
        "consultation_status": "started",
        "thread_id": request.thread_id,
        "messages": [
            HumanMessage(content=request.patient_initial_case, name="patient")
        ],
    }

    try:
        result = compiled_graph.invoke(initial_state, config=config)
        return _build_response(request.thread_id, result)
    except Exception as e:
        logger.exception("Error starting consultation")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/consultation/resume", response_model=ConsultationResponse, tags=["Consultation"])
async def resume_consultation(request: ResumeRequest):
    """
    Reprend la consultation après une réponse du patient ou une revue du médecin.
    - resume_type='patient_answer' : envoie la réponse du patient à la question courante
    - resume_type='physician_review' : soumet l'évaluation du médecin traitant
    """
    config = {"configurable": {"thread_id": request.thread_id}}
    current_state = _get_state(request.thread_id)

    if not current_state:
        raise HTTPException(status_code=404, detail=f"Thread '{request.thread_id}' introuvable. Démarrez d'abord avec /consultation/start.")

    if request.resume_type == "patient_answer":
        if not request.patient_answer:
            raise HTTPException(status_code=400, detail="Le champ 'patient_answer' est requis pour resume_type='patient_answer'.")

        question_count = current_state.get("question_count", 0)
        patient_answers = list(current_state.get("patient_answers", []))
        question_text = CLINICAL_QUESTIONS[question_count] if question_count < 5 else ""

        patient_answers.append({
            "question": question_text,
            "answer": request.patient_answer,
        })

        compiled_graph.update_state(config, {
            "question_count": question_count + 1,
            "patient_answers": patient_answers,
            "messages": [HumanMessage(content=request.patient_answer, name="patient")],
        }, as_node="diagnostic_agent")

    elif request.resume_type == "physician_review":
        if not request.physician_treatment:
            raise HTTPException(status_code=400, detail="Le champ 'physician_treatment' est requis pour resume_type='physician_review'.")

        compiled_graph.update_state(config, {
            "physician_treatment": request.physician_treatment,
            "physician_notes": request.physician_notes or "",
        }, as_node="physician_review")
    else:
        raise HTTPException(status_code=400, detail="resume_type doit être 'patient_answer' ou 'physician_review'.")

    try:
        result = compiled_graph.invoke(None, config=config)
        return _build_response(request.thread_id, result)
    except Exception as e:
        logger.exception("Error resuming consultation")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/consultation/{thread_id}/physician-review", response_model=ConsultationResponse, tags=["Consultation"])
async def submit_physician_review(thread_id: str, request: PhysicianReviewRequest):
    """
    Raccourci pour soumettre la revue du médecin traitant (Human-in-the-Loop).
    Équivalent à POST /consultation/resume avec resume_type='physician_review'.
    """
    return await resume_consultation(ResumeRequest(
        thread_id=thread_id,
        physician_treatment=request.physician_treatment,
        physician_notes=request.physician_notes,
        resume_type="physician_review",
    ))


@app.get("/consultation/{thread_id}", response_model=ConsultationResponse, tags=["Consultation"])
async def get_consultation(thread_id: str):
    """Retourne l'état courant d'une consultation en cours."""
    state = _get_state(thread_id)
    if not state:
        raise HTTPException(status_code=404, detail=f"Consultation '{thread_id}' introuvable.")
    return _build_response(thread_id, state)


@app.get("/consultation/{thread_id}/report", tags=["Consultation"])
async def get_report(thread_id: str):
    """
    Retourne le rapport final d'une consultation complétée (format JSON).
    Utilisez /consultation/{thread_id}/report/pdf pour le format PDF.
    """
    state = _get_state(thread_id)
    if not state:
        raise HTTPException(status_code=404, detail=f"Consultation '{thread_id}' introuvable.")

    final_report = state.get("final_report")
    if not final_report:
        raise HTTPException(status_code=400, detail="Rapport non encore disponible. La consultation est peut-être encore en cours.")

    return {
        "thread_id": thread_id,
        "patient_name": state.get("patient_name"),
        "patient_age": state.get("patient_age"),
        "consultation_status": state.get("consultation_status"),
        "diagnostic_summary": state.get("diagnostic_summary"),
        "interim_care": state.get("interim_care"),
        "physician_treatment": state.get("physician_treatment"),
        "physician_notes": state.get("physician_notes"),
        "final_report": final_report,
    }


@app.get("/consultation/{thread_id}/report/pdf", tags=["Consultation"], response_class=Response)
async def get_report_pdf(thread_id: str):
    """
    [BONUS] Télécharge le rapport final au format PDF.
    """
    state = _get_state(thread_id)
    if not state:
        raise HTTPException(status_code=404, detail=f"Consultation '{thread_id}' introuvable.")
    if not state.get("final_report"):
        raise HTTPException(status_code=400, detail="Rapport non encore disponible.")

    try:
        from app.pdf_export import generate_pdf
        pdf_bytes = generate_pdf(state)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="rapport_{thread_id[:8]}.pdf"'},
        )
    except ImportError:
        raise HTTPException(status_code=501, detail="Export PDF non disponible. Installez reportlab.")
    except Exception as e:
        logger.exception("PDF generation error")
        raise HTTPException(status_code=500, detail=f"Erreur génération PDF : {e}")
