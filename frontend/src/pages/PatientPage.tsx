// The patient profile: info on the left, AI chat on the right.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { getPatient, updatePatient, type Patient, type PatientInput } from "../api";
import AiOverview from "../components/AiOverview";
import CareTeamPanel from "../components/CareTeamPanel";
import ChatPanel from "../components/ChatPanel";
import DiagnosesPanel from "../components/DiagnosesPanel";
import DocumentsPanel from "../components/DocumentsPanel";
import NotesPanel from "../components/NotesPanel";
import SessionTimeline from "../components/SessionTimeline";

export default function PatientPage() {
  const patientId = Number(useParams().patientId);
  const patient = useQuery({ queryKey: ["patient", patientId], queryFn: () => getPatient(patientId) });

  if (patient.isLoading) return <p className="p-8 text-slate-500">Loading...</p>;
  if (patient.error || !patient.data) return <p className="p-8 text-red-600">{patient.error?.message}</p>;

  // Read-only access: can view, ask, and keep private notes, but not change the shared record.
  const canEdit = patient.data.access_level !== "read_only";

  return (
    <div className="mx-auto max-w-7xl p-8">
      <Link to="/" className="inline-block text-sm font-medium text-blue-600 transition hover:text-blue-700 hover:underline">
        &larr; All patients
      </Link>

      <PatientHeader patient={patient.data} canEdit={canEdit} />

      {/* key: switching to another patient starts every panel fresh (e.g. no chat carried over) */}
      <div key={patientId} className="grid gap-6 lg:grid-cols-2">
        {/* Left column: the record */}
        <div className="space-y-6">
          <AiOverview patientId={patientId} />
          <DiagnosesPanel patientId={patientId} canEdit={canEdit} />
          <SessionTimeline patientId={patientId} canEdit={canEdit} />
          <DocumentsPanel patientId={patientId} canEdit={canEdit} />
          <NotesPanel patientId={patientId} />
          <CareTeamPanel patientId={patientId} canEdit={canEdit} />
        </div>

        {/* Right column: ask the AI */}
        <div className="lg:sticky lg:top-6 lg:self-start">
          <ChatPanel patientId={patientId} />
        </div>
      </div>
    </div>
  );
}

function PatientHeader({ patient, canEdit }: { patient: Patient; canEdit: boolean }) {
  const queryClient = useQueryClient();
  const [form, setForm] = useState<PatientInput | null>(null); // null = not editing
  const save = useMutation({
    mutationFn: (input: PatientInput) => updatePatient(patient.patient_id, input),
    onSuccess: (updated) => {
      queryClient.setQueryData(["patient", patient.patient_id], { ...patient, ...updated });
      queryClient.invalidateQueries({ queryKey: ["patients"] });
      setForm(null);
    },
  });
  const active = patient.status.toLowerCase() === "active";

  if (form) {
    const submit = (event: FormEvent) => {
      event.preventDefault();
      save.mutate({ ...form, name: form.name.trim(), date_of_birth: form.date_of_birth || null });
    };
    return (
      <form onSubmit={submit} className="my-6 flex flex-wrap items-end gap-3 rounded-lg bg-white p-4 shadow">
        <label className="text-sm">
          <span className="mb-1 block text-xs font-semibold text-slate-600">Name</span>
          <input className="rounded border p-2" required maxLength={200} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </label>
        <label className="text-sm">
          <span className="mb-1 block text-xs font-semibold text-slate-600">Date of birth</span>
          <input
            type="date"
            className="rounded border p-2"
            max={new Date().toISOString().slice(0, 10)}
            value={form.date_of_birth ?? ""}
            onChange={(e) => setForm({ ...form, date_of_birth: e.target.value || null })}
          />
        </label>
        <label className="text-sm">
          <span className="mb-1 block text-xs font-semibold text-slate-600">Status</span>
          <select className="rounded border p-2" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value as PatientInput["status"] })}>
            <option value="active">active</option>
            <option value="inactive">inactive</option>
          </select>
        </label>
        <button className="rounded bg-blue-600 px-4 py-2 text-sm text-white disabled:opacity-50" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save"}
        </button>
        <button type="button" className="px-2 py-2 text-sm text-slate-600" onClick={() => setForm(null)}>
          Cancel
        </button>
        {save.error && <p className="w-full text-sm text-red-600">{save.error.message}</p>}
      </form>
    );
  }

  return (
    <header className="my-6">
      <h1 className="text-3xl font-bold text-slate-900">{patient.name}</h1>
      <div className="mt-2 flex items-center gap-3 text-sm text-slate-500">
        <span>Born {patient.date_of_birth ?? "unknown"}</span>
        <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${active ? "bg-green-100 text-green-700" : "bg-slate-200 text-slate-600"}`}>
          {patient.status.toLowerCase()}
        </span>
        {!canEdit && <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs">read-only access</span>}
        {canEdit && (
          <button
            className="text-blue-600 hover:underline"
            onClick={() =>
              setForm({
                name: patient.name,
                date_of_birth: patient.date_of_birth,
                status: active ? "active" : "inactive",
              })
            }
          >
            Edit
          </button>
        )}
      </div>
    </header>
  );
}
