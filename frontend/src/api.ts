// EVERY call to the backend lives in this file.
// The types below must match backend/app/schemas.py. If one changes, change the other!

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const TOKEN_KEY = "therarag_token";

// ---------- Types (the shape of data from the backend) ----------

export type Patient = { patient_id: number; name: string; date_of_birth: string | null; status: string };
export type TherapySession = { session_id: number; session_date: string; session_type: string; summary: string | null };
export type Diagnosis = { diagnosis_id: number; diagnosis_code: string; diagnosis_name: string; diagnosis_date: string | null; status: string };
export type DocumentInfo = { document_id: number; document_type: string; file_name: string; processing_status: string; created_at: string };
export type Source = { number: number; document_id: number; session_id: number | null; file_name: string; date: string; relevance_score: number; preview: string };
export type ChatResponse = { conversation_id: number; answer: string; sources: Source[] };
export type Overview = { summary: string; label: string; sources: Source[] };
export type Note = { note_id: number; note_text: string; created_at: string; updated_at: string };

// ---------- Login token ----------
// TODO (QA, Week 6): localStorage is simple but readable by any script on the page.
// Consider switching to secure httpOnly cookies.

export const isLoggedIn = () => localStorage.getItem(TOKEN_KEY) !== null;
export const logout = () => localStorage.removeItem(TOKEN_KEY);

// ---------- Helper used by every request ----------

async function request(path: string, options: RequestInit = {}): Promise<Response> {
  const headers = new Headers(options.headers);
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(API_URL + path, { ...options, headers });

  if (response.status === 401 && path !== "/auth/login") {
    logout(); // token expired, so send them back to the login page
    window.location.href = "/login";
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail ?? `Request failed (${response.status})`);
  }
  return response;
}

const getJson = async <T>(path: string): Promise<T> => (await request(path)).json();

const postJson = async <T>(path: string, data: unknown): Promise<T> =>
  (await request(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) })).json();

// ---------- Endpoints ----------

export async function login(email: string, password: string) {
  // The backend expects a form (not JSON) for login, with the email in "username".
  const form = new URLSearchParams({ username: email, password });
  const response = await request("/auth/login", { method: "POST", body: form });
  const data = await response.json();
  localStorage.setItem(TOKEN_KEY, data.access_token);
}

export const getPatients = () => getJson<Patient[]>("/patients");
export const getPatient = (id: number) => getJson<Patient>(`/patients/${id}`);
export const getSessions = (id: number) => getJson<TherapySession[]>(`/patients/${id}/sessions`);
export const getDiagnoses = (id: number) => getJson<Diagnosis[]>(`/patients/${id}/diagnoses`);
export const getDocuments = (id: number) => getJson<DocumentInfo[]>(`/patients/${id}/documents`);
export const getNotes = (id: number) => getJson<Note[]>(`/patients/${id}/notes`);

export const addNote = (id: number, noteText: string) => postJson<Note>(`/patients/${id}/notes`, { note_text: noteText });

export const askQuestion = (id: number, question: string, conversationId: number | null) =>
  postJson<ChatResponse>(`/patients/${id}/chat`, { question, conversation_id: conversationId });

export const generateOverview = (id: number) => postJson<Overview>(`/patients/${id}/overview`, {});

export async function uploadDocument(id: number, file: File, documentType: string) {
  const form = new FormData();
  form.append("file", file);
  form.append("document_type", documentType);
  return (await request(`/patients/${id}/documents`, { method: "POST", body: form })).json();
}

export async function openDocument(documentId: number) {
  // We can't use a plain link because the request needs the login token.
  const blob = await (await request(`/documents/${documentId}/file`)).blob();
  window.open(URL.createObjectURL(blob), "_blank");
}
