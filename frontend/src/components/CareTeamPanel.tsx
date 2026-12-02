// Current and previous therapists, and handing the patient to another therapist.
// Transfer asks for a second click instead of a browser pop-up (from PR #24).
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { getCareTeam, transferPatient } from "../api";

export default function CareTeamPanel({ patientId, canEdit }: { patientId: number; canEdit: boolean }) {
  const team = useQuery({ queryKey: ["care-team", patientId], queryFn: () => getCareTeam(patientId) });
  const [email, setEmail] = useState("");
  const [confirming, setConfirming] = useState(false);
  const day = (iso: string) => new Date(iso).toLocaleDateString();

  const transfer = useMutation({
    mutationFn: (to: string) => transferPatient(patientId, to),
    onSuccess: () => {
      window.location.href = "/"; // we no longer have access to this page
    },
    onError: () => setConfirming(false),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!email.trim()) return;
    if (!confirming) return setConfirming(true);
    transfer.mutate(email.trim());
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
      {canEdit && (
        <form onSubmit={submit} className="mt-3 flex gap-2 text-sm">
          <input
            className="flex-1 rounded border p-1"
            type="email"
            placeholder="Transfer to (therapist email)"
            value={email}
            onChange={(e) => {
              setEmail(e.target.value);
              setConfirming(false);
              transfer.reset();
            }}
          />
          <button className="rounded bg-slate-700 px-3 py-1 text-white disabled:opacity-50" disabled={!email.trim() || transfer.isPending}>
            {transfer.isPending ? "Transferring…" : confirming ? "Confirm transfer" : "Transfer patient"}
          </button>
        </form>
      )}
      {confirming && (
        <p className="mt-1 text-xs text-amber-700">
          You will lose access to this patient, including your private notes and saved chats for them. Click again to confirm.
        </p>
      )}
      {canEdit && !confirming && (
        <p className="mt-1 text-xs text-slate-500">To share a patient without giving up access, ask a practice admin.</p>
      )}
      {transfer.error && <p className="mt-1 text-xs text-red-600">{transfer.error.message}</p>}
    </section>
  );
}
