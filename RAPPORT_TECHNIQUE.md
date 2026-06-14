# Rapport Technique — Système Multi-Agents d'Orientation Clinique Préliminaire

**Projet académique** · Pr. Mohamed YOUSSFI  
**Technologies** : LangGraph · LangChain · FastAPI · MCP · OpenAI GPT-4o-mini  
**Date de dépôt** : 20 juin 2025

---

## 1. Introduction et contexte

Ce projet implémente un système multi-agents basé sur **LangGraph** pour simuler un workflow
d'orientation clinique préliminaire. Il s'agit d'un exercice académique qui ne constitue
pas un dispositif médical et ne fournit aucun diagnostic définitif.

Le système couvre l'ensemble du workflow décrit dans le cahier des charges :
recueil d'informations patient → synthèse clinique préliminaire → validation humaine
(médecin traitant) → génération d'un rapport final structuré.

---

## 2. Architecture globale

```
┌─────────────────────────────────────────────────────────────────┐
│                    FRONTEND (index.html)                        │
│         4 écrans : Intake → Q/R → Médecin → Rapport            │
└───────────────────────────┬─────────────────────────────────────┘
                            │ HTTP REST
┌───────────────────────────▼─────────────────────────────────────┐
│                   FASTAPI BACKEND (:8000)                       │
│  POST /sessions/start   POST /consultation/start                │
│  POST /consultation/resume    GET /consultation/{id}            │
│  POST /consultation/{id}/physician-review                       │
│  GET /consultation/{id}/report[/pdf]                            │
└───────────────────────────┬─────────────────────────────────────┘
                            │ LangGraph invoke/update_state
┌───────────────────────────▼─────────────────────────────────────┐
│              LANGGRAPH WORKFLOW (MemorySaver)                   │
│                                                                 │
│  START → Supervisor → DiagnosticAgent ─────────────────┐       │
│               ▲              │ Tool: ask_patient (×5)   │       │
│               │              │ Tool: recommend_interim  │       │
│               │              ▼                          │       │
│               └──────── Supervisor → PhysicianReview ◄──┘      │
│                         (interrupt) │ Human-in-the-Loop         │
│                              │                                  │
│                              ▼                                  │
│               Supervisor → ReportAgent → Supervisor → END       │
└───────────────────────────┬─────────────────────────────────────┘
                            │ MCP SSE
┌───────────────────────────▼─────────────────────────────────────┐
│                  MCP SERVER (:8001)                             │
│  check_red_flags_mcp    get_triage_protocol                     │
│  save_consultation_summary    get_consultation_history          │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. Choix architecturaux

### 3.1 LangGraph et état partagé

**Choix** : `StateGraph` avec `MedicalState` (TypedDict, total=False).

L'état `MedicalState` est la source de vérité unique traversant tous les nœuds :
- `messages` : historique complet avec `add_messages` (accumulateur)
- `question_count` + `patient_answers` : progression du Q/A
- `diagnostic_summary` + `interim_care` : résultat du DiagnosticAgent
- `physician_treatment` + `physician_notes` : contribution du médecin
- `final_report` : rapport final généré par le ReportAgent
- `consultation_status` : machine à états du workflow

**Justification** : `total=False` permet à chaque nœud de ne retourner que les champs
qu'il modifie, sans avoir à propager l'état complet — plus clair et moins sujet aux erreurs.

### 3.2 Supervisor déterministe

**Choix** : Le Supervisor utilise une logique de routage basée sur l'état, sans appel LLM.

```python
if final_report:          → "FINISH"
elif physician_treatment: → "report_agent"
elif diagnostic_summary and question_count >= 5: → "physician_review"
else:                     → "diagnostic_agent"
```

**Justification** : Le workflow est structuré et prévisible. Un LLM pour le routing
ajouterait de la latence et de l'indéterminisme sans valeur ajoutée. La logique
déterministe est plus robuste, testable, et plus facile à observer dans LangGraph Studio.

### 3.3 Human-in-the-Loop via interrupt()

**Choix** : `interrupt_before=["physician_review"]` à la compilation du graphe, et
`interrupt()` dans le nœud `physician_review`.

**Justification** : L'API `interrupt()` de LangGraph est le mécanisme officiel pour
suspendre l'exécution du graphe et attendre une entrée externe. Elle est préférable à
une solution custom car elle s'intègre nativement avec `MemorySaver`, LangGraph Studio,
et le mécanisme de reprise par `update_state` + `invoke(None, config)`.

### 3.4 MCP Server (FastMCP)

**Choix** : `FastMCP` avec transport SSE sur le port 8001.

4 outils exposés :
1. `check_red_flags_mcp` : détection de signaux d'alerte dans le texte patient
2. `get_triage_protocol` : protocoles cliniques par syndrome (respiratoire, digestif, neurologique)
3. `save_consultation_summary` : persistance JSON des consultations
4. `get_consultation_history` : récupération d'une consultation archivée

**Justification** : FastMCP est la bibliothèque de référence recommandée par Anthropic
pour créer des serveurs MCP en Python. Le transport SSE est adapté pour une communication
locale entre le backend et le serveur MCP.

### 3.5 LLM : OpenAI GPT-4o-mini

**Choix** : `gpt-4o-mini` via `langchain-openai`.

Utilisé dans deux nœuds :
- `DiagnosticAgent` : génération de la synthèse clinique préliminaire (temp=0.2)
- `ReportAgent` : génération du rapport final structuré (temp=0.1)

**Justification** : GPT-4o-mini offre un excellent rapport qualité/coût pour des tâches
de structuration et de synthèse médicale textuelle. La température basse (0.1-0.2)
garantit des sorties cohérentes et reproductibles.

### 3.6 FastAPI

**Choix** : API REST avec 7 endpoints, schemas Pydantic v2, CORS ouvert.

- Pydantic v2 pour la validation et la documentation automatique (Swagger UI)
- Gestion des erreurs HTTP explicite (404, 400, 500, 501)
- Endpoint bonus `/report/pdf` pour l'export PDF via ReportLab

### 3.7 Frontend autonome

**Choix** : `index.html` pur HTML5/CSS3/JS vanilla, sans bundler ni dépendances.

**Justification** : Un frontend autonome est plus facile à déployer (ouverture directe
dans le navigateur), ne nécessite pas Node.js, et évite les problèmes de compatibilité.
Il implémente les 4 écrans requis avec une interface professionnelle et responsive.

---

## 4. Workflow détaillé

### 4.1 Phase 1 — Intake patient (Écran 1)

L'utilisateur saisit : nom, âge, description initiale du cas.
Le frontend appelle `POST /sessions/start` puis `POST /consultation/start`.
Le graphe démarre : START → Supervisor → DiagnosticAgent.

### 4.2 Phase 2 — Questions/Réponses (Écran 2)

Le DiagnosticAgent retourne la question 1 via le tool `ask_patient`.
Le frontend affiche la question et attend la réponse.
Chaque réponse est envoyée via `POST /consultation/resume` (resume_type='patient_answer').
Le cycle se répète 5 fois. La progression est visible dans la barre de progression.

À la 5ème réponse : le DiagnosticAgent invoque le tool `recommend_interim_care`
qui analyse la synthèse et génère la recommandation intermédiaire (avec détection de red flags).

### 4.3 Phase 3 — Revue médecin (Écran 3)

Le graphe atteint `PhysicianReview` qui appelle `interrupt()`.
Le graphe se suspend. Le frontend affiche la synthèse clinique et le formulaire médecin.
Le médecin saisit son traitement/conduite à tenir.
`POST /consultation/{id}/physician-review` reprend le graphe avec `update_state`.

### 4.4 Phase 4 — Rapport final (Écran 4)

Le ReportAgent génère le rapport Markdown complet avec disclaimer obligatoire.
Le frontend l'affiche avec rendu Markdown. Export PDF disponible.

---

## 5. État partagé — MedicalState

```python
class MedicalState(TypedDict, total=False):
    messages: Annotated[list, add_messages]   # historique complet
    next: Literal["diagnostic_agent", "physician_review", "report_agent", "FINISH"]
    patient_name: str
    patient_age: Optional[int]
    patient_initial_case: str
    question_count: int                        # 0-5
    patient_answers: list[dict]               # [{"question": ..., "answer": ...}]
    diagnostic_summary: str                    # synthèse clinique préliminaire
    interim_care: str                          # recommandation intermédiaire
    physician_treatment: str                   # traitement du médecin
    physician_notes: str
    final_report: str                          # rapport Markdown final
    thread_id: str
    consultation_status: Literal[...]
```

---

## 6. Tests dans LangGraph Studio

Pour visualiser le graphe :
```bash
cd backend
pip install langgraph-cli
langgraph dev
```

Le graphe `medical_workflow` est déclaré dans `langgraph.json`.
Transitions observables : START → supervisor → diagnostic_agent (×6) → supervisor →
physician_review [interrupt] → supervisor → report_agent → supervisor → END.

---

## 7. Jeux de tests

| Scénario | Cas initial | Résultat attendu |
|----------|-------------|-----------------|
| Cas 1 — Respiratoire | Toux sèche, fièvre 38°C | Repos, hydratation, surveillance |
| Cas 2 — Red flags | Douleur thoracique intense, essoufflement | Alerte urgence, 15/112 |
| Cas 3 — Bénin | Léger mal de gorge, pas de fièvre | Surveillance simple |

---

## 8. Livrables

| Livrable | Statut |
|----------|--------|
| Code source backend (LangGraph + FastAPI) | ✅ |
| MCP Server (4 outils) | ✅ |
| Frontend (4 écrans) | ✅ |
| README.md avec instructions | ✅ |
| Rapport technique (ce document) | ✅ |
| LangGraph Studio (langgraph.json) | ✅ |
| Docker / docker-compose | ✅ Bonus |
| Export PDF rapport | ✅ Bonus |
| Pydantic v2 schemas | ✅ Bonus |
| Détection red flags | ✅ Bonus |
| Persistance JSON (MCP) | ✅ Bonus |

---

## 9. Contraintes minimales — conformité

| Contrainte | Couverture |
|-----------|-----------|
| Utiliser LangGraph | ✅ StateGraph, MemorySaver, interrupt |
| Supervisor | ✅ Routage déterministe |
| ≥ 2 agents métiers | ✅ DiagnosticAgent + ReportAgent |
| Human-in-the-Loop | ✅ PhysicianReview avec interrupt() |
| Tool via MCP | ✅ 4 outils MCP + 2 outils LangChain locaux |
| API FastAPI | ✅ 7 endpoints documentés |
| Frontend | ✅ 4 écrans HTML5 |
| LangGraph Studio | ✅ langgraph.json configuré |

---

## 10. Avertissement éthique

> Ce système est un **exercice académique** développé dans le cadre du cours du
> Pr. Mohamed YOUSSFI. Il ne constitue pas un dispositif médical et ne fournit
> **aucun diagnostic définitif**. Les orientations produites sont préliminaires
> et indicatives. **Ce système ne remplace pas une consultation médicale.**
