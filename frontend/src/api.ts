// EVERY call to the backend lives in this file.
// The types below must match backend/app/schemas.py. If one changes, change the other!

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

// ---------- Types (the shape of data from the backend) ----------

export type Patient = {
  patient_id: number;
  name: string;
  date_of_birth: string | null;
  status: string;
};
export type CreatePatientInput = {
  name: string;
  date_of_birth: string | null;
  status: string;
};

export type TherapySession = {
  session_id: number;
  session_date: string;
  session_type: string;
  summary: string | null;
};
export type Diagnosis = {
  diagnosis_id: number;
  diagnosis_code: string;
  diagnosis_name: string;
  diagnosis_date: string | null;
  status: string;
};
export type DocumentInfo = {
  document_id: number;
  document_type: string;
  file_name: string;
  processing_status: string;
  created_at: string; // when it was uploaded
  document_date: string | null; // when the record was written
  session_id: number | null;
};
// One therapist's assignment to a patient; ended_at null = still assigned.
export type CareTeamEntry = { name: string; assigned_at: string; ended_at: string | null };
export type Source = {
  number: number;
  document_id: number;
  session_id: number | null;
  file_name: string;
  date: string;
  relevance_score: number;
  preview: string;
};

export type Conversation = {
  conversation_id: number;
  title: string;
  updated_at: string;
};

export type Message = {
  message_id: number;
  sender_type: "therapist" | "ai";
  message_text: string;
  created_at: string;
  sources: Source[]; // AI answers: the sources their [n] citations point to
};

export type AnswerStatus =
  | "answered"
  | "partial"
  | "insufficient_evidence"
  | "out_of_scope";
// One citation: the source number ([1], [2]...) and the exact words it was taken from (checked by the backend).
export type Evidence = { source: number; quote: string };
export type Claim = { text: string; sources: number[]; evidence: Evidence[] };
export type ChatResponse = {
  conversation_id: number;
  status: AnswerStatus;
  answer: string; // ready-to-show text with [n] citations
  claims: Claim[];
  missing_info: string | null;
  suggested_followups: string[];
  sources: Source[];
  prompt_version: string | null;
};
// One section of an overview or session summary. Empty claims = no evidence in the records.
export type SummarySection = { key: string; title: string; claims: Claim[] };
// Used for both the patient overview and a single session's summary.
export type Overview = {
  summary: string; // plain-text version of all sections
  label: string;
  sections: SummarySection[];
  sources: Source[];
  generated_at: string | null;
  prompt_version: string | null;
  model: string | null;
};
export type SessionSummary = { session_id: number; summary: Overview };
export type Note = {
  note_id: number;
  note_text: string;
  created_at: string;
  updated_at: string;
};

// ---------- Admin (only admins can call these; see backend/app/routers/admin.py) ----------
export type Me = { therapist_id: number; name: string; email: string; role: "therapist" | "admin" };
export type Invitation = {
  invitation_id: number;
  email: string;
  role: string;
  created_at: string;
  accepted_at: string | null;
  revoked_at: string | null;
};
export type TherapistAdmin = { therapist_id: number; name: string; email: string; role: string; signed_in: boolean };
// "litellm" = any LiteLLM model name (gpt-4o, anthropic/claude-sonnet-4-5, ...); "openai" is the older name for it
export type AIProvider = "litellm" | "openai_compatible" | "openai";
export type AISettings = {
  source: "saved" | "env"; // "env" = nothing saved yet, these are the .env defaults
  provider: AIProvider;
  base_url: string | null;
  answer_model: string;
  summary_model: string;
  judge_model: string;
  judge_live: boolean;
  api_key_hint: string | null; // e.g. "…abcd" or "from .env"; the key itself is never sent to the browser
  updated_at: string | null;
};
export type AISettingsInput = {
  provider: AIProvider;
  base_url: string | null;
  answer_model: string;
  summary_model: string;
  judge_model: string | null;
  api_key: string | null; // empty = keep the saved key
  clear_api_key: boolean;
  judge_live: boolean;
};
export type AITestResult = { ok: boolean; model: string; message: string };

// ---------- Sign-in token (from Clerk) ----------
// Clerk gives a fresh, short-lived token for each request. App.tsx sets this once someone is signed in.

let getToken: () => Promise<string | null> = async () => null;
export const setTokenGetter = (getter: () => Promise<string | null>) =>
  (getToken = getter);

// ---------- Helper used by every request ----------

async function request(
  path: string,
  options: RequestInit = {}
): Promise<Response> {
  const headers = new Headers(options.headers);
  const token = await getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(API_URL + path, { ...options, headers });

  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail ?? `Request failed (${response.status})`);
  }
  return response;
}

const getJson = async <T>(path: string): Promise<T> =>
  (await request(path)).json();

// Like getJson, but "not found" (404) gives null instead of an error. For things that may not exist yet.
const getJsonOrNull = async <T>(path: string): Promise<T | null> => {
  const token = await getToken();
  const response = await fetch(API_URL + path, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (response.status === 404) return null;
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail ?? `Request failed (${response.status})`);
  }
  return response.json();
};

const postJson = async <T>(path: string, data: unknown): Promise<T> =>
  (
    await request(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    })
  ).json();

const sendJson = async <T>(method: "PUT" | "DELETE", path: string, data?: unknown): Promise<T> =>
  (
    await request(path, {
      method,
      headers: data === undefined ? undefined : { "Content-Type": "application/json" },
      body: data === undefined ? undefined : JSON.stringify(data),
    })
  ).json();

// ---------- Endpoints ----------

export const getPatients = () => getJson<Patient[]>("/patients");
export const getPatient = (id: number) => getJson<Patient>(`/patients/${id}`);

export const createPatient = (patient: CreatePatientInput) =>
  postJson<Patient>("/patients", patient);

export const getCurrentTherapist = () => getJson<{ role: string }>("/auth/me");

export async function deletePatient(patientId: number): Promise<void> {
  await request(`/patients/${patientId}`, { method: "DELETE" });
}

export const getSessions = (id: number) =>
  getJson<TherapySession[]>(`/patients/${id}/sessions`);
export const getDiagnoses = (id: number) =>
  getJson<Diagnosis[]>(`/patients/${id}/diagnoses`);
export const getDocuments = (id: number) =>
  getJson<DocumentInfo[]>(`/patients/${id}/documents`);
export const getNotes = (id: number) =>
  getJson<Note[]>(`/patients/${id}/notes`);

export const addNote = (id: number, noteText: string) =>
  postJson<Note>(`/patients/${id}/notes`, { note_text: noteText });

export const askQuestion = (
  id: number,
  question: string,
  conversationId: number | null
) =>
  postJson<ChatResponse>(`/patients/${id}/chat`, {
    question,
    conversation_id: conversationId,
  });

// get the patient's saved conversation list
export const getConversations = (patientId: number) =>
  getJson<Conversation[]>(`/patients/${patientId}/conversations`);

// get messages from selected conversation
export const getConversationMessages = (conversationId: number) =>
  getJson<Message[]>(`/conversations/${conversationId}/messages`);

// POST makes a NEW overview/summary (an AI call); GET returns the last saved one (404 if there isn't one).
export const generateOverview = (id: number) =>
  postJson<Overview>(`/patients/${id}/overview`, {});
export const getSavedOverview = (id: number) =>
  getJsonOrNull<Overview>(`/patients/${id}/overview`);

export const generateSessionSummary = (patientId: number, sessionId: number) =>
  postJson<Overview>(
    `/patients/${patientId}/sessions/${sessionId}/summary`,
    {}
  );
export const getSessionSummaries = (patientId: number) =>
  getJson<SessionSummary[]>(`/patients/${patientId}/session-summaries`);

export async function uploadDocument(
  id: number,
  file: File,
  documentType: string,
  documentDate?: string // YYYY-MM-DD: when the record was written (a transcript also becomes a session on this date)
) {
  const form = new FormData();
  form.append("file", file);
  form.append("document_type", documentType);
  if (documentDate) form.append("document_date", documentDate);
  return (
    await request(`/patients/${id}/documents`, { method: "POST", body: form })
  ).json();
}

export async function openDocument(documentId: number) {
  // We can't use a plain link because the request needs the sign-in token.
  const blob = await (await request(`/documents/${documentId}/file`)).blob();
  window.open(URL.createObjectURL(blob), "_blank");
}

// ---------- Who am I + admin ----------
export const getMe = () => getJson<Me>("/auth/me");

export const getInvitations = () => getJson<Invitation[]>("/admin/invitations");
export const createInvitation = (email: string, role: string) =>
  postJson<Invitation>("/admin/invitations", { email, role });
export const revokeInvitation = (id: number) => sendJson<Invitation>("DELETE", `/admin/invitations/${id}`);
export const getAdminTherapists = () => getJson<TherapistAdmin[]>("/admin/therapists");

export const getAISettings = () => getJson<AISettings>("/admin/ai-settings");
export const saveAISettings = (settings: AISettingsInput) => sendJson<AISettings>("PUT", "/admin/ai-settings", settings);
export const testAISettings = (settings: AISettingsInput) => postJson<AITestResult>("/admin/ai-settings/test", settings);

// ---------- Care team, transfers, note editing ----------
export const getCareTeam = (id: number) => getJson<CareTeamEntry[]>(`/patients/${id}/care-team`);
export const transferPatient = (id: number, email: string) =>
  postJson<{ ok: boolean }>(`/patients/${id}/transfer`, { email });
export const updateNote = (noteId: number, noteText: string) =>
  sendJson<Note>("PUT", `/notes/${noteId}`, { note_text: noteText });
export const deleteNote = async (noteId: number) => {
  await request(`/notes/${noteId}`, { method: "DELETE" }); // 204: no body to read
};
