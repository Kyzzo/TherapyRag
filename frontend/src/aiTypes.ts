// Extra detail the backend returns for AI answers and summaries.
// Must match backend/app/schemas.py: ChatOut, ClaimOut, OverviewOut, SectionOut.
//
// Kept out of api.ts on purpose: main reformatted api.ts (and moved sign-in to Clerk), so editing it
// here would conflict. After this branch is merged into main, fold these into api.ts and add:
//   export const generateSessionSummary = (patientId: number, sessionId: number) =>
//     postJson<SectionedOverview>(`/patients/${patientId}/sessions/${sessionId}/summary`, {});

import type { ChatResponse, Overview } from "./api";

export type AnswerStatus = "answered" | "partial" | "insufficient_evidence" | "out_of_scope";

// One statement + the source numbers that back it (matching Source.number, i.e. [1], [2] in the text).
export type Claim = { text: string; sources: number[] };

// What POST /patients/{id}/chat actually returns. Use with askQuestion: `(await askQuestion(...)) as DetailedChatResponse`.
export type DetailedChatResponse = ChatResponse & {
  status: AnswerStatus;
  claims: Claim[];
  missing_info: string | null;
  suggested_followups: string[];
};

// One section of an overview or session summary. An empty claims list = no evidence in the records.
export type SummarySection = { key: string; title: string; claims: Claim[] };

// What POST /patients/{id}/overview and POST /patients/{id}/sessions/{sessionId}/summary return.
export type SectionedOverview = Overview & { sections: SummarySection[] };
