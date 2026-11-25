import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { getCareTeam, transferPatient } from "../api";

export default function CareTeamPanel({ patientId }: { patientId: number }) {
  const team = useQuery({ queryKey: ["care-team", patientId], queryFn: () => getCareTeam(patientId) });
  const [email, setEmail] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState("");
  const day = (iso: string) => new Date(iso).toLocaleDateString();

  async function transfer() {
    if (!confirming) return setConfirming(true);
    try {
      await transferPatient(patientId, email.trim());
      window.location.href = "/";
    } catch (err) {
      setError((err as Error).message);
      setConfirming(false);
    }
  }

  return (
    <section className="rounded-lg bg-white p-4 shadow">
      <h2 className="mb-2 font-semibold">Care Team History</h2>
      <ul className="text-sm">
        {team.data?.map((t, i) => (
          <li key={i} className={t.ended_at ? "text-slate-500" : "font-medium"}>
            {t.name}: {day(t.assigned_at)} – {t.ended_at ? day(t.ended_at) : "now"}
          </li>
        ))}
      </ul>
      <div className="mt-3 flex gap-2 text-sm">
        <input
          className="flex-1 rounded border p-1"
          type="email"
          placeholder="Transfer to (therapist email)"
          value={email}
          onChange={(e) => { setEmail(e.target.value); setConfirming(false); setError(""); }}
        />
        <button className="rounded bg-slate-700 px-3 py-1 text-white disabled:opacity-50" disabled={!email.trim()} onClick={transfer}>
          {confirming ? "Confirm transfer" : "Transfer patient"}
        </button>
      </div>
      {confirming && <p className="mt-1 text-xs text-amber-700">You will lose access to this patient. Click again to confirm.</p>}
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
    </section>
  );
}
