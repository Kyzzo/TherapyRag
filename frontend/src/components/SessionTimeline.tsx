import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { generateSessionSummary, getSessions, getSessionSummaries, type Overview } from "../api";
import SourceList from "./SourceList";

export default function SessionTimeline({ patientId }: { patientId: number }) {
  const sessions = useQuery({ queryKey: ["sessions", patientId], queryFn: () => getSessions(patientId) });
  const summaries = useQuery({
    queryKey: ["session-summaries", patientId],
    queryFn: () => getSessionSummaries(patientId),
  });
  const summaryBySession = new Map(summaries.data?.map((s) => [s.session_id, s.summary]));

  return (
    <section className="rounded-lg bg-white p-4 shadow">
      <h2 className="mb-2 font-semibold">Session Timeline</h2>
      {sessions.data?.length === 0 && <p className="text-sm text-slate-500">No sessions yet.</p>}
      <ol className="space-y-3 border-l-2 border-blue-200 pl-4">
        {sessions.data?.map((session) => (
          <li key={session.session_id} className="text-sm">
            <p className="font-medium">{session.session_date}</p>
            <p className="text-slate-500">{session.session_type}{session.summary ? ` · ${session.summary}` : ""}</p>
            <SessionAiSummary
              patientId={patientId}
              sessionId={session.session_id}
              summary={summaryBySession.get(session.session_id)}
            />
          </li>
        ))}
      </ol>
    </section>
  );
}

// The saved AI summary of one session (collapsed by default), plus a button to make or remake it.
function SessionAiSummary({ patientId, sessionId, summary }: { patientId: number; sessionId: number; summary?: Overview }) {
  const queryClient = useQueryClient();
  const generate = useMutation({
    mutationFn: () => generateSessionSummary(patientId, sessionId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["session-summaries", patientId] }),
  });

  return (
    <div className="mt-1">
      {summary && (
        <details className="rounded border border-amber-200 bg-amber-50 p-2">
          <summary className="cursor-pointer text-xs font-semibold text-amber-800">AI summary</summary>
          <p className="mt-1 text-xs text-amber-800">⚠️ {summary.label}</p>
          <div className="mt-1 whitespace-pre-wrap text-xs">{summary.summary}</div>
          <SourceList sources={summary.sources} />
        </details>
      )}
      <button
        className="mt-1 text-xs text-blue-600 hover:underline disabled:opacity-50"
        disabled={generate.isPending}
        onClick={() => generate.mutate()}
      >
        {generate.isPending ? "Summarizing…" : summary ? "Regenerate AI summary" : "Summarize with AI"}
      </button>
      {generate.error && <p className="text-xs text-red-600">{generate.error.message}</p>}
    </div>
  );
}
