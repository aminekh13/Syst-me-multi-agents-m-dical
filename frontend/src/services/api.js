// src/services/api.js
import axios from "axios";

const BASE_URL = process.env.REACT_APP_API_URL || "http://localhost:8000";

const api = axios.create({
  baseURL: BASE_URL,
  headers: { "Content-Type": "application/json" },
});

export const startSession = (patientName, patientAge) =>
  api.post("/sessions/start", { patient_name: patientName, patient_age: patientAge });

export const startConsultation = (threadId, patientName, patientAge, initialCase) =>
  api.post("/consultation/start", {
    thread_id: threadId,
    patient_name: patientName,
    patient_age: patientAge,
    patient_initial_case: initialCase,
  });

export const resumeWithAnswer = (threadId, answer) =>
  api.post("/consultation/resume", {
    thread_id: threadId,
    patient_answer: answer,
    resume_type: "patient_answer",
  });

export const submitPhysicianReview = (threadId, treatment, notes) =>
  api.post(`/consultation/${threadId}/physician-review`, {
    thread_id: threadId,
    physician_treatment: treatment,
    physician_notes: notes,
  });

export const getConsultation = (threadId) =>
  api.get(`/consultation/${threadId}`);

export const getReport = (threadId) =>
  api.get(`/consultation/${threadId}/report`);
