# Système Multi-Agents d'Orientation Clinique Préliminaire

> **Exercice académique** — Pr. Mohamed YOUSSFI · Ce système ne remplace pas une consultation médicale.

[![Python](https://img.shields.io/badge/Python-3.11+-blue)](https://python.org)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.2+-green)](https://langchain-ai.github.io/langgraph/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-orange)](https://fastapi.tiangolo.com)
[![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o--mini-purple)](https://openai.com)

---

## Démarrage rapide

### Option A — Lancement direct (recommandé pour les tests)

```bash
# 1. Cloner / dézipper le projet
cd medical_multiagent

# 2. Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# Le fichier .env est déjà configuré avec la clé OpenAI

# 3. MCP Server (Terminal séparé)
cd ../mcp_server
python server.py
# → écoute sur http://localhost:8001

# 4. API FastAPI (Terminal séparé)
cd ../backend
python main.py
# → écoute sur http://localhost:8000
# → Swagger UI : http://localhost:8000/docs

# 5. Frontend
# Ouvrir frontend/index.html dans Chrome/Firefox
```

### Option B — Docker Compose

```bash
cd medical_multiagent
docker-compose up --build
# → Backend sur :8000, MCP sur :8001
# Puis ouvrir frontend/index.html
```

### LangGraph Studio

```bash
cd backend
pip install langgraph-cli
langgraph dev
# → Ouvre le Studio dans le navigateur avec le graphe medical_workflow
```

---

## Structure du projet

```
medical_multiagent/
├── backend/
│   ├── app/
│   │   ├── graph.py              # Graphe LangGraph compilé
│   │   ├── state.py              # MedicalState TypedDict
│   │   ├── api.py                # 7 endpoints FastAPI
│   │   ├── pdf_export.py         # [Bonus] Export PDF ReportLab
│   │   ├── nodes/
│   │   │   ├── supervisor.py     # Routage déterministe
│   │   │   ├── diagnostic_agent.py  # 5 questions + synthèse LLM
│   │   │   ├── physician_review.py  # Human-in-the-Loop interrupt()
│   │   │   └── report_agent.py   # Rapport final LLM
│   │   └── tools/
│   │       ├── patient_tools.py  # ask_patient (5 questions)
│   │       ├── care_tools.py     # recommend_interim_care + red flags
│   │       └── mcp_client.py     # Adaptateur MCP → LangChain
│   ├── main.py
│   ├── langgraph.json            # Config LangGraph Studio
│   ├── requirements.txt
│   └── .env                      # Clé OpenAI configurée
├── mcp_server/
│   ├── server.py                 # 4 outils MCP via FastMCP/SSE
│   └── data/                     # Consultations persistées (JSON)
├── frontend/
│   └── index.html                # App complète, 4 écrans, 0 dépendance
├── Dockerfile.backend
├── Dockerfile.mcp
├── docker-compose.yml
├── RAPPORT_TECHNIQUE.md
└── README.md
```

---

## Endpoints API

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| GET  | `/health` | État du service |
| POST | `/sessions/start` | Créer un thread de consultation |
| POST | `/consultation/start` | Démarrer le workflow |
| POST | `/consultation/resume` | Envoyer réponse patient ou médecin |
| POST | `/consultation/{id}/physician-review` | Revue médecin (raccourci) |
| GET  | `/consultation/{id}` | État courant |
| GET  | `/consultation/{id}/report` | Rapport final (JSON) |
| GET  | `/consultation/{id}/report/pdf` | **[Bonus]** Rapport PDF |

📖 Documentation interactive : **http://localhost:8000/docs**

---

## Jeux de tests

### Cas 1 — Syndrome respiratoire simple
```
Cas initial : "Toux sèche depuis 3 jours, légère fièvre à 38°C, pas de difficultés respiratoires"
Q1 : Symptômes depuis 3 jours, toux sèche
Q2 : Fièvre à 38°C, pas de frissons
Q3 : Pas d'antécédents, pas de médicaments
Q4 : Pas de voyage récent, collègue enrhumé la semaine dernière
Q5 : Travail réduit, fatigue légère
→ Attendu : Recommandation repos + hydratation + surveillance
```

### Cas 2 — Red flags (urgence)
```
Cas initial : "Douleur thoracique intense depuis 1 heure, essoufflement sévère"
→ Attendu : Alerte ⚠️ consultation urgente 15/112
```

### Cas 3 — Cas bénin
```
Cas initial : "Léger mal de gorge depuis hier soir, pas de fièvre"
→ Attendu : Surveillance simple, pas de consultation urgente
```

---

## Avertissement éthique

> Ce système est un **exercice académique** développé dans le cadre du cours du Pr. Mohamed YOUSSFI.
> Il ne constitue pas un dispositif médical. Il ne fournit **aucun diagnostic définitif**.
> **Ce système ne remplace pas une consultation médicale.**
