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
  const patient = useQuery({
    queryKey: ["patient", patientId],
    queryFn: () => getPatient(patientId),
  });
  const diagnoses = useQuery({
    queryKey: ["diagnoses", patientId],
    queryFn: () => getDiagnoses(patientId),
  });

  if (patient.isLoading)
    return <p className="p-8 text-slate-500">Loading...</p>;
  if (patient.error)
    return <p className="p-8 text-red-600">{patient.error.message}</p>;

  return (
    <div className="mx-auto max-w-7xl p-8">
      <Link
        to="/"
        className="inline-block text-sm font-medium text-blue-600 transition hover:text-blue-700 hover:underline"
      >
        &larr; All patients
      </Link>

      <header className="my-6">
        <h1 className="text-3xl font-bold text-slate-900">
          {patient.data?.name}
        </h1>
        <div className="mt-2 flex items-center gap-3 text-sm text-slate-500">
          <span>Born {patient.data?.date_of_birth ?? "unknown"}</span>
          <span
            className={`rounded-full px-2 py-0.5 text-xs font-medium ${
              patient.data?.status.toLowerCase() === "active"
                ? "bg-green-100 text-green-700"
                : "bg-slate-200 text-slate-600"
            }`}
          >
            {patient.data?.status}
          </span>
        </div>
      </header>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Left column: the record */}
        <div className="space-y-6">
          <AiOverview patientId={patientId} />

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 text-lg font-semibold">Diagnoses</h2>

            {diagnoses.data?.length === 0 && (
              <p className="text-sm text-slate-500">
                No diagnoses on record yet.
              </p>
            )}

            <ul className="divide-y divide-slate-100 text-sm">
              {diagnoses.data?.map((d) => (
                <li
                  key={d.diagnosis_id}
                  className="flex flex-wrap items-baseline gap-x-2 py-2"
                >
                  <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs text-slate-700">
                    {d.diagnosis_code}
                  </span>
                  <span className="font-medium">{d.diagnosis_name}</span>
                  <span className="text-slate-500">
                    ({d.diagnosis_date}, {d.status})
                  </span>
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
        <div className="lg:sticky lg:top-6 lg:self-start">
          <ChatPanel patientId={patientId} />
        </div>
      </div>
    </div>
  );
}
