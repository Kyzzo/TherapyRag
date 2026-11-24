import { useQuery } from "@tanstack/react-query";
import { getCareTeam, transferPatient } from "../api";

export default function CareTeamPanel({ patientId }: { patientId: number }) {
  const team = useQuery({ queryKey: ["care-team", patientId], queryFn: () => getCareTeam(patientId) });
  const day = (iso: string) => new Date(iso).toLocaleDateString();

  async function transfer() {
    const email = window.prompt("Transfer to which therapist? (their email)");
    if (!email || !window.confirm(`Transfer to ${email}? You will lose access to this patient.`)) return;
    try {
      await transferPatient(patientId, email);
      window.location.href = "/";
    } catch (error) {
      window.alert((error as Error).message);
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
      <button className="mt-3 rounded bg-slate-700 px-3 py-1 text-sm text-white" onClick={transfer}>
        Transfer patient
      </button>
    </section>
  );
}