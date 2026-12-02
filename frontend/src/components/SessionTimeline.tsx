// Sessions, newest first: add one by hand, edit the therapist's own summary, and make / view AI summaries.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import {
  addSession,
  generateSessionSummary,
  getSessions,
  getSessionSummaries,
  SESSION_TYPES,
  updateSession,
  type Overview,
  type SessionInput,
  type TherapySession,
} from "../api";
import SummaryView from "./SummaryView";

const today = () => new Date().toISOString().slice(0, 10);

export default function SessionTimeline({ patientId, canEdit }: { patientId: number; canEdit: boolean }) {
  const sessions = useQuery({ queryKey: ["sessions", patientId], queryFn: () => getSessions(patientId) });
  const summaries = useQuery({ queryKey: ["session-summaries", patientId], queryFn: () => getSessionSummaries(patientId) });
  const summaryBySession = new Map(summaries.data?.map((s) => [s.session_id, s.summary]));
  const [adding, setAdding] = useState(false);

  return (
    <section className="rounded-lg bg-white p-4 shadow">
      <div className="mb-2 flex items-center justify-between">
        <h2 className="font-semibold">Session Timeline</h2>
        {canEdit && !adding && (
          <button className="text-sm text-blue-600 hover:underline" onClick={() => setAdding(true)}>
            + Add session
          </button>
        )}
      </div>
      <p className="mb-2 text-xs text-slate-500">Uploading a session transcript also adds its session here.</p>
      {adding && (
        <SessionForm
          patientId={patientId}
          initial={{ session_date: today(), session_type: "individual", summary: null }}
          onDone={() => setAdding(false)}
        />
      )}
      {sessions.error && <p className="text-sm text-red-600">{sessions.error.message}</p>}
      {sessions.data?.length === 0 && !adding && <p className="text-sm text-slate-500">No sessions yet.</p>}
      <ol className="space-y-3 border-l-2 border-blue-200 pl-4">
        {sessions.data?.map((session) => (
          <SessionItem
            key={session.session_id}
            patientId={patientId}
            session={session}
            canEdit={canEdit}
            summary={summaryBySession.get(session.session_id)}
          />
        ))}
      </ol>
    </section>
  );
}

function SessionItem(props: { patientId: number; session: TherapySession; canEdit: boolean; summary?: Overview }) {
  const { patientId, session, canEdit, summary } = props;
  const [editing, setEditing] = useState(false);

  if (editing) {
    return (
      <li>
        <SessionForm
          patientId={patientId}
          sessionId={session.session_id}
          initial={{ session_date: session.session_date, session_type: session.session_type, summary: session.summary }}
          onDone={() => setEditing(false)}
        />
      </li>
    );
  }
  return (
    <li className="text-sm">
      <p className="font-medium">
        {session.session_date}
        {canEdit && (
          <button className="ml-2 text-xs font-normal text-blue-600 hover:underline" onClick={() => setEditing(true)}>
            Edit
          </button>
        )}
      </p>
      <p className="text-slate-500">{session.session_type}</p>
      {session.summary && <p className="mt-1 whitespace-pre-wrap text-slate-700">{session.summary}</p>}
      <SessionAiSummary patientId={patientId} sessionId={session.session_id} summary={summary} />
    </li>
  );
}

function SessionForm(props: { patientId: number; sessionId?: number; initial: SessionInput; onDone: () => void }) {
  const queryClient = useQueryClient();
  const [form, setForm] = useState(props.initial);
  const save = useMutation({
    mutationFn: (input: SessionInput) =>
      props.sessionId === undefined ? addSession(props.patientId, input) : updateSession(props.patientId, props.sessionId, input),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["sessions", props.patientId] });
      props.onDone();
    },
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    save.mutate({ ...form, summary: form.summary?.trim() || null });
  };
  return (
    <form onSubmit={submit} className="mb-3 space-y-2 rounded bg-slate-50 p-3 text-sm">
      <div className="flex flex-wrap gap-2">
        <input type="date" aria-label="Session date" required className="rounded border p-1.5" max={today()} value={form.session_date} onChange={(e) => setForm({ ...form, session_date: e.target.value })} />
        <select aria-label="Session type" className="rounded border p-1.5" value={form.session_type} onChange={(e) => setForm({ ...form, session_type: e.target.value })}>
          {SESSION_TYPES.map((type) => (
            <option key={type} value={type}>
              {type}
            </option>
          ))}
        </select>
      </div>
      <textarea
        className="w-full rounded border p-2"
        rows={3}
        maxLength={5000}
        placeholder="Your own summary of the session (optional). Shared with the care team; not sent to the AI."
        value={form.summary ?? ""}
        onChange={(e) => setForm({ ...form, summary: e.target.value })}
      />
      <div className="flex gap-2">
        <button className="rounded bg-blue-600 px-3 py-1 text-white disabled:opacity-50" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save"}
        </button>
        <button type="button" className="px-2 text-slate-600" onClick={props.onDone}>
          Cancel
        </button>
      </div>
      {save.error && <p className="text-red-600">{save.error.message}</p>}
    </form>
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
          <summary className="cursor-pointer text-xs font-semibold text-amber-800">
            AI summary{summary.stale && <span className="ml-2 font-normal text-red-700">(records changed since: regenerate)</span>}
          </summary>
          <SummaryView summary={summary} compact />
        </details>
      )}
      <button className="mt-1 text-xs text-blue-600 hover:underline disabled:opacity-50" disabled={generate.isPending} onClick={() => generate.mutate()}>
        {generate.isPending ? "Summarizing…" : summary ? "Regenerate AI summary" : "Summarize with AI"}
      </button>
      {generate.error && <p className="text-xs text-red-600">{generate.error.message}</p>}
    </div>
  );
}
