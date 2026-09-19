// Thin API client. The backend's OpenAPI spec (/openapi.json) is the contract; once it stabilizes,
// replace these hand-written types with generated ones.

export interface ApiErrorBody {
  error?: { code: string; message: string };
  detail?: string;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api/v1${path}`, {
    credentials: "include",
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const body = (await res.json()) as ApiErrorBody;
      msg = body.error?.message ?? body.detail ?? msg;
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, msg);
  }
  return (await res.json()) as T;
}

// --- Contract types (mirror DESIGN.md sections 6 and 9.2) ---

export type AnswerStatus = "answered" | "partial" | "insufficient_evidence";

export interface Citation {
  tag: string;
  chunk_id: string;
  document_id: string;
  title: string;
  session_date: string | null;
  page_number: number | null;
  quote_snippet: string;
}

export interface AnswerResponse {
  status: AnswerStatus;
  answer: string;
  claims: { text: string; sources: string[] }[];
  missing_info: string | null;
  suggested_followups: string[];
  citations: Citation[];
}

export interface PatientSummary {
  id: string;
  first_name: string;
  last_name: string;
  date_of_birth: string;
  status: "active" | "discharged";
}
