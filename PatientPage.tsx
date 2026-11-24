// The patient profile: info on the left, AI chat on the right.
import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { getDiagnoses, getPatient } from "../api";
import AiOverview from "../components/AiOverview";
import CareTeamPanel from "../components/CareTeamPanel";
import ChatPanel from "../components/ChatPanel";
import DocumentsPanel from "../components/DocumentsPanel";
import NotesPanel from "../components/NotesPanel";
import SessionTimeline from "../components/SessionTimeline";

export default function PatientPage() {
  const patientId = Number(useParams().patientId);
  const patient = useQuery({ queryKey: ["patient", patientId], queryFn: () => getPatient(patientId) });
  const diagnoses = useQuery({ queryKey: ["diagnoses", patientId], queryFn: () => getDiagnoses(patientId) });

  if (patient.isLoading) return <p className="p-8">Loading…</p>;
  if (patient.error) return <p className="p-8 text-red-600">{patient.error.message}</p>;

  return (
    <div className="mx-auto max-w-7xl p-6">
      <Link to="/" className="text-sm text-blue-600 hover:underline">← All patients</Link>

      <header className="my-4">
        <h1 className="text-2xl font-bold">{patient.data?.name}</h1>
        <p className="text-sm text-slate-500">
          Born {patient.data?.date_of_birth ?? "unknown"} · Status: {patient.data?.status}
        </p>
      </header>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Left column: the record */}
        <div className="space-y-6">
          <AiOverview patientId={patientId} />

          <section className="rounded-lg bg-white p-4 shadow">
            <h2 className="mb-2 font-semibold">Diagnoses</h2>
            {diagnoses.data?.length === 0 && <p className="text-sm text-slate-500">None on record.</p>}
            <ul className="text-sm">
              {diagnoses.data?.map((d) => (
                <li key={d.diagnosis_id}>
                  <span className="font-mono">{d.diagnosis_code}</span> {d.diagnosis_name} ({d.diagnosis_date}, {d.status})
                </li>
              ))}
            </ul>
          </section>

          <SessionTimeline patientId={patientId} />
          <DocumentsPanel patientId={patientId} />
          <NotesPanel patientId={patientId} />
          <CareTeamPanel patientId={patientId} />
        </div>

        {/* Right column: ask the AI */}
        <ChatPanel patientId={patientId} />
      </div>
    </div>
  );
}
