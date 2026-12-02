// EVERY call to the backend lives in this file.
// The types below must match backend/app/schemas.py. If one changes, change the other!

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

// ---------- Types (the shape of data from the backend) ----------

export type AccessLevel = "full" | "read_only";
export type Patient = {
  patient_id: number;
  name: string;
  date_of_birth: string | null;
  status: string;
  access_level?: AccessLevel | null; // only on the profile: the signed-in therapist's access
};
export type PatientInput = {
  name: string;
  date_of_birth: string | null;
  status: "active" | "inactive";
};

export type TherapySession = {
  session_id: number;
  session_date: string;
  session_type: string;
  summary: string | null; // the therapist's own summary
};
export type SessionInput = { session_date: string; session_type: string; summary: string | null };
export const SESSION_TYPES = ["individual", "couples", "family", "group", "intake", "phone"];

export type Diagnosis = {
  diagnosis_id: number;
  diagnosis_code: string;
  diagnosis_name: string;
  diagnosis_date: string | null;
  status: string;
};
export type DiagnosisInput = {
  diagnosis_code: string;
  diagnosis_name: string;
  diagnosis_date: string | null;
  status: string;
};
export const DIAGNOSIS_STATUSES = ["active", "resolved", "ruled_out"];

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
export type CareTeamEntry = { name: string; assigned_at: string; ended_at: string | null; access_level: AccessLevel };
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

export type AnswerStatus = "answered" | "partial" | "insufficient_evidence" | "out_of_scope";
// One citation: the source number ([1], [2]...) and the exact words it was taken from (checked by the backend).
export type Evidence = { source: number; quote: string };
export type Claim = { text: string; sources: number[]; evidence: Evidence[] };

export type Message = {
  message_id: number;
  sender_type: "therapist" | "ai";
  message_text: string;
  created_at: string;
  // AI answers only:
  sources: Source[];
  status: AnswerStatus | null;
  claims: Claim[];
  missing_info: string | null;
  suggested_followups: string[];
};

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
// Optional search window for a question. Empty = search all of the patient's records.
export type ChatFilters = { date_from?: string; date_to?: string; last_sessions?: number };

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
  stale: boolean; // records changed since it was generated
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
export type TherapistAdmin = {
  therapist_id: number;
  name: string;
  email: string;
  role: string;
  signed_in: boolean;
  active: boolean;
  patient_count: number;
};
export type AccessEntry = {
  access_id: number;
  therapist_id: number;
  name: string;
  email: string;
  access_level: AccessLevel;
  assigned_at: string;
  therapist_active: boolean;
};
export type AdminPatient = {
  patient_id: number;
  name: string;
  date_of_birth: string | null;
  status: string;
  care_team: AccessEntry[];
};
export type AuditEntry = {
  log_id: number;
  timestamp: string;
  action: string;
  therapist_id: number;
  therapist_name: string;
  patient_id: number | null;
  patient_name: string | null;
  ip_address: string | null;
};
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
export const setTokenGetter = (getter: () => Promise<string | null>) => (getToken = getter);

// ---------- Helper used by every request ----------

// FastAPI sends "detail" as a sentence for our own errors, but as a LIST of problems when the input
// is invalid (422), e.g. [{"loc": ["body", "date_of_birth"], "msg": "Input should be a valid date"}].
export function errorMessage(detail: unknown, status: number): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((problem) => {
        const field = Array.isArray(problem?.loc) ? String(problem.loc[problem.loc.length - 1]).replace(/_/g, " ") : "";
        const msg = String(problem?.msg ?? "is invalid").replace(/^Value error, /, "");
        return field && field !== "body" ? `${field}: ${msg}` : msg;
      })
      .join("; ");
  }
  if (status === 0) return "Can't reach the server. Check your connection and try again.";
  return `Request failed (${status})`;
}

// An error from the API, with its HTTP status (0 = the server couldn't be reached).
export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

async function request(path: string, options: RequestInit = {}): Promise<Response> {
  const headers = new Headers(options.headers);
  const token = await getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  let response: Response;
  try {
    response = await fetch(API_URL + path, { ...options, headers });
  } catch {
    // Network failure, or a server error that came back without CORS headers (the browser hides it)
    throw new ApiError("Couldn't reach the server, or it hit an error. Try again in a moment.", 0);
  }

  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new ApiError(errorMessage(body.detail, response.status), response.status);
  }
  return response;
}

const getJson = async <T>(path: string): Promise<T> => (await request(path)).json();

// Like getJson, but "not found" (404) gives null instead of an error. For things that may not exist yet.
const getJsonOrNull = async <T>(path: string): Promise<T | null> => {
  try {
    return await getJson<T>(path);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
};

const sendJson = async <T>(method: "POST" | "PUT" | "DELETE", path: string, data?: unknown): Promise<T> => {
  const response = await request(path, {
    method,
    headers: data === undefined ? undefined : { "Content-Type": "application/json" },
    body: data === undefined ? undefined : JSON.stringify(data),
  });
  return response.status === 204 ? (undefined as T) : response.json();
};
const postJson = <T>(path: string, data: unknown) => sendJson<T>("POST", path, data);

// ---------- Patients ----------

export const getPatients = () => getJson<Patient[]>("/patients");
export const getPatient = (id: number) => getJson<Patient>(`/patients/${id}`);
export const createPatient = (patient: PatientInput) => postJson<Patient>("/patients", patient);
export const updatePatient = (id: number, patient: PatientInput) => sendJson<Patient>("PUT", `/patients/${id}`, patient);
export const deletePatient = (id: number) => sendJson<void>("DELETE", `/patients/${id}`);

export const getSessions = (id: number) => getJson<TherapySession[]>(`/patients/${id}/sessions`);
export const addSession = (id: number, session: SessionInput) => postJson<TherapySession>(`/patients/${id}/sessions`, session);
export const updateSession = (id: number, sessionId: number, session: SessionInput) =>
  sendJson<TherapySession>("PUT", `/patients/${id}/sessions/${sessionId}`, session);

export const getDiagnoses = (id: number) => getJson<Diagnosis[]>(`/patients/${id}/diagnoses`);
export const addDiagnosis = (id: number, diagnosis: DiagnosisInput) => postJson<Diagnosis>(`/patients/${id}/diagnoses`, diagnosis);
export const updateDiagnosis = (id: number, diagnosisId: number, diagnosis: DiagnosisInput) =>
  sendJson<Diagnosis>("PUT", `/patients/${id}/diagnoses/${diagnosisId}`, diagnosis);
export const deleteDiagnosis = (id: number, diagnosisId: number) =>
  sendJson<void>("DELETE", `/patients/${id}/diagnoses/${diagnosisId}`);

// ---------- Documents ----------

export const getDocuments = (id: number) => getJson<DocumentInfo[]>(`/patients/${id}/documents`);

export async function uploadDocument(
  id: number,
  file: File,
  documentType: string,
  documentDate?: string, // YYYY-MM-DD: when the record was written (a transcript also becomes a session on this date)
) {
  const form = new FormData();
  form.append("file", file);
  form.append("document_type", documentType);
  if (documentDate) form.append("document_date", documentDate);
  return (await request(`/patients/${id}/documents`, { method: "POST", body: form })).json();
}
export const deleteDocument = (documentId: number) => sendJson<void>("DELETE", `/documents/${documentId}`);
export const reprocessDocument = (documentId: number) => postJson<DocumentInfo>(`/documents/${documentId}/reprocess`, {});

export async function openDocument(documentId: number) {
  // We can't use a plain link because the request needs the sign-in token. The tab is opened FIRST, while the
  // click is still "fresh"; opening it after the download would be blocked as a popup (e.g. by Safari).
  const tab = window.open("", "_blank");
  try {
    const blob = await (await request(`/documents/${documentId}/file`)).blob();
    const url = URL.createObjectURL(blob);
    if (tab) tab.location.href = url;
    else window.location.href = url; // popups fully blocked: open in this tab instead
    setTimeout(() => URL.revokeObjectURL(url), 60_000); // free the memory once the tab has loaded it
  } catch (error) {
    tab?.close();
    window.alert(`Couldn't open the document. ${(error as Error).message}`);
  }
}

// ---------- Notes ----------

export const getNotes = (id: number) => getJson<Note[]>(`/patients/${id}/notes`);
export const addNote = (id: number, noteText: string) => postJson<Note>(`/patients/${id}/notes`, { note_text: noteText });
export const updateNote = (noteId: number, noteText: string) => sendJson<Note>("PUT", `/notes/${noteId}`, { note_text: noteText });
export const deleteNote = (noteId: number) => sendJson<void>("DELETE", `/notes/${noteId}`);

// ---------- AI ----------

export const askQuestion = (id: number, question: string, conversationId: number | null, filters: ChatFilters = {}) =>
  postJson<ChatResponse>(`/patients/${id}/chat`, { question, conversation_id: conversationId, ...filters });

// the patient's saved conversations, and the messages of one
export const getConversations = (patientId: number) => getJson<Conversation[]>(`/patients/${patientId}/conversations`);
export const getConversationMessages = (conversationId: number) => getJson<Message[]>(`/conversations/${conversationId}/messages`);

// POST makes a NEW overview/summary (an AI call); GET returns the last saved one (null if there isn't one).
export const generateOverview = (id: number) => postJson<Overview>(`/patients/${id}/overview`, {});
export const getSavedOverview = (id: number) => getJsonOrNull<Overview>(`/patients/${id}/overview`);
export const generateSessionSummary = (patientId: number, sessionId: number) =>
  postJson<Overview>(`/patients/${patientId}/sessions/${sessionId}/summary`, {});
export const getSessionSummaries = (patientId: number) => getJson<SessionSummary[]>(`/patients/${patientId}/session-summaries`);

// ---------- Care team, transfers ----------

export const getCareTeam = (id: number) => getJson<CareTeamEntry[]>(`/patients/${id}/care-team`);
export const transferPatient = (id: number, email: string) => postJson<{ ok: boolean }>(`/patients/${id}/transfer`, { email });

// ---------- Who am I + admin ----------

export const getMe = () => getJson<Me>("/auth/me");

export const getInvitations = () => getJson<Invitation[]>("/admin/invitations");
export const createInvitation = (email: string, role: string) => postJson<Invitation>("/admin/invitations", { email, role });
export const revokeInvitation = (id: number) => sendJson<Invitation>("DELETE", `/admin/invitations/${id}`);

export const getAdminTherapists = () => getJson<TherapistAdmin[]>("/admin/therapists");
export const updateTherapist = (id: number, changes: { role?: string; active?: boolean }) =>
  sendJson<TherapistAdmin>("PUT", `/admin/therapists/${id}`, changes);

export const getAdminPatients = () => getJson<AdminPatient[]>("/admin/patients");
export const grantAccess = (patientId: number, email: string, accessLevel: AccessLevel) =>
  postJson<AccessEntry>(`/admin/patients/${patientId}/access`, { email, access_level: accessLevel });
export const endAccess = (accessId: number) => sendJson<void>("DELETE", `/admin/access/${accessId}`);

export const getAuditLog = (filters: { patient_id?: number; therapist_id?: number; action?: string; offset?: number }) => {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => value !== undefined && value !== "" && params.set(key, String(value)));
  return getJson<AuditEntry[]>(`/admin/audit-log?${params}`);
};

export const getAISettings = () => getJson<AISettings>("/admin/ai-settings");
export const saveAISettings = (settings: AISettingsInput) => sendJson<AISettings>("PUT", "/admin/ai-settings", settings);
export const testAISettings = (settings: AISettingsInput) => postJson<AITestResult>("/admin/ai-settings/test", settings);
