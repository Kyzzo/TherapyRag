import { useQuery } from "@tanstack/react-query";
import { getSessions } from "../api";

export default function SessionTimeline({ patientId }: { patientId: number }) {
  const sessions = useQuery({ queryKey: ["sessions", patientId], queryFn: () => getSessions(patientId) });

  return (
    <section className="rounded-lg bg-white p-4 shadow">
      <h2 className="mb-2 font-semibold">Session Timeline</h2>
      {sessions.data?.length === 0 && <p className="text-sm text-slate-500">No sessions yet.</p>}
      <ol className="space-y-2 border-l-2 border-blue-200 pl-4">
        {sessions.data?.map((session) => (
          <li key={session.session_id} className="text-sm">
            <p className="font-medium">{session.session_date}</p>
            <p className="text-slate-500">{session.session_type}{session.summary ? ` · ${session.summary}` : ""}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}
