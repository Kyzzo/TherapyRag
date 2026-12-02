// Current and previous therapists, and handing the patient to another therapist.
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { getCareTeam, transferPatient } from "../api";

export default function CareTeamPanel({ patientId, canEdit }: { patientId: number; canEdit: boolean }) {
  const team = useQuery({ queryKey: ["care-team", patientId], queryFn: () => getCareTeam(patientId) });
  const [email, setEmail] = useState<string | null>(null); // null = form closed
  const day = (iso: string) => new Date(iso).toLocaleDateString();

  const transfer = useMutation({
    mutationFn: (to: string) => transferPatient(patientId, to),
    onSuccess: () => {
      window.location.href = "/"; // we no longer have access to this page
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    const to = (email ?? "").trim();
    if (to && window.confirm(`Transfer this patient to ${to}? You will lose access, including to your private notes and saved chats for this patient.`)) {
      transfer.mutate(to);
    }
  }

  return (
    <section className="rounded-lg bg-white p-4 shadow">
      <h2 className="mb-2 font-semibold">Care Team History</h2>
      <ul className="text-sm">
        {team.data?.map((t, i) => (
          <li key={i} className={t.ended_at ? "text-slate-500" : "font-medium"}>
            {t.name}: {day(t.assigned_at)} – {t.ended_at ? day(t.ended_at) : "now"}
            {t.access_level === "read_only" && <span className="ml-1 text-xs font-normal text-slate-500">(read-only)</span>}
          </li>
        ))}
      </ul>
      {canEdit && email === null && (
        <button className="mt-3 rounded bg-slate-700 px-3 py-1 text-sm text-white" onClick={() => setEmail("")}>
          Transfer patient
        </button>
      )}
      {canEdit && email !== null && (
        <form onSubmit={submit} className="mt-3 flex flex-wrap gap-2 text-sm">
          <input
            type="email"
            required
            className="min-w-56 flex-1 rounded border p-1.5"
            placeholder="New therapist's email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <button className="rounded bg-slate-700 px-3 py-1 text-white disabled:opacity-50" disabled={transfer.isPending}>
            {transfer.isPending ? "Transferring…" : "Transfer"}
          </button>
          <button type="button" className="px-2 text-slate-600" onClick={() => setEmail(null)}>
            Cancel
          </button>
          <p className="w-full text-xs text-slate-500">To share a patient without giving up access, ask a practice admin.</p>
        </form>
      )}
      {transfer.error && <p className="mt-2 text-sm text-red-600">{transfer.error.message}</p>}
    </section>
  );
}
