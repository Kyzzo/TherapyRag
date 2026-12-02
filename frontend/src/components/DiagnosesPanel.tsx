// Diagnoses on record: list, add, edit (e.g. mark resolved), and delete entries added by mistake.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import {
  addDiagnosis,
  deleteDiagnosis,
  DIAGNOSIS_STATUSES,
  getDiagnoses,
  updateDiagnosis,
  type Diagnosis,
  type DiagnosisInput,
} from "../api";

const EMPTY: DiagnosisInput = { diagnosis_code: "", diagnosis_name: "", diagnosis_date: null, status: "active" };

export default function DiagnosesPanel({ patientId, canEdit }: { patientId: number; canEdit: boolean }) {
  const queryClient = useQueryClient();
  const diagnoses = useQuery({ queryKey: ["diagnoses", patientId], queryFn: () => getDiagnoses(patientId) });
  // null = no form open; { id: null } = adding; { id: n } = editing diagnosis n
  const [editing, setEditing] = useState<{ id: number | null; form: DiagnosisInput } | null>(null);

  const refresh = () => queryClient.invalidateQueries({ queryKey: ["diagnoses", patientId] });
  const save = useMutation({
    mutationFn: ({ id, form }: { id: number | null; form: DiagnosisInput }) =>
      id === null ? addDiagnosis(patientId, form) : updateDiagnosis(patientId, id, form),
    onSuccess: () => {
      setEditing(null);
      refresh();
    },
  });
  const remove = useMutation({ mutationFn: (id: number) => deleteDiagnosis(patientId, id), onSuccess: refresh });

  const startEdit = (d: Diagnosis) =>
    setEditing({
      id: d.diagnosis_id,
      form: { diagnosis_code: d.diagnosis_code, diagnosis_name: d.diagnosis_name, diagnosis_date: d.diagnosis_date, status: d.status },
    });

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-lg font-semibold">Diagnoses</h2>
        {canEdit && !editing && (
          <button className="text-sm text-blue-600 hover:underline" onClick={() => setEditing({ id: null, form: EMPTY })}>
            + Add diagnosis
          </button>
        )}
      </div>

      {editing && (
        <DiagnosisForm
          initial={editing.form}
          pending={save.isPending}
          error={save.error?.message}
          onCancel={() => setEditing(null)}
          onSave={(form) => save.mutate({ id: editing.id, form })}
        />
      )}

      {diagnoses.error && <p className="text-sm text-red-600">{diagnoses.error.message}</p>}
      {diagnoses.data?.length === 0 && !editing && <p className="text-sm text-slate-500">No diagnoses on record yet.</p>}

      <ul className="divide-y divide-slate-100 text-sm">
        {diagnoses.data?.map((d) => (
          <li key={d.diagnosis_id} className="flex flex-wrap items-baseline gap-x-2 py-2">
            <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs text-slate-700">{d.diagnosis_code}</span>
            <span className={`font-medium ${d.status !== "active" ? "text-slate-500 line-through decoration-slate-300" : ""}`}>
              {d.diagnosis_name}
            </span>
            <span className="text-slate-500">
              ({d.diagnosis_date ?? "date unknown"}, {d.status.replace("_", " ")})
            </span>
            {canEdit && (
              <span className="ml-auto flex gap-3 text-xs">
                <button className="text-blue-600" onClick={() => startEdit(d)}>
                  Edit
                </button>
                <button
                  className="text-red-600 disabled:opacity-50"
                  disabled={remove.isPending}
                  onClick={() => window.confirm(`Delete ${d.diagnosis_code}? (To keep the history, edit it and mark it resolved instead.)`) && remove.mutate(d.diagnosis_id)}
                >
                  Delete
                </button>
              </span>
            )}
          </li>
        ))}
      </ul>
      {remove.error && <p className="text-sm text-red-600">{remove.error.message}</p>}
    </section>
  );
}

function DiagnosisForm(props: {
  initial: DiagnosisInput;
  pending: boolean;
  error?: string;
  onSave: (form: DiagnosisInput) => void;
  onCancel: () => void;
}) {
  const [form, setForm] = useState(props.initial);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    props.onSave({ ...form, diagnosis_date: form.diagnosis_date || null });
  };
  const field = "rounded border p-1.5 text-sm";
  return (
    <form onSubmit={submit} className="mb-3 flex flex-wrap items-end gap-2 rounded bg-slate-50 p-3">
      <input className={`${field} w-24`} placeholder="Code (F41.1)" required maxLength={20} value={form.diagnosis_code} onChange={(e) => setForm({ ...form, diagnosis_code: e.target.value })} />
      <input className={`${field} min-w-48 flex-1`} placeholder="Name" required maxLength={200} value={form.diagnosis_name} onChange={(e) => setForm({ ...form, diagnosis_name: e.target.value })} />
      <input type="date" aria-label="Diagnosis date" className={field} max={new Date().toISOString().slice(0, 10)} value={form.diagnosis_date ?? ""} onChange={(e) => setForm({ ...form, diagnosis_date: e.target.value || null })} />
      <select aria-label="Status" className={field} value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
        {DIAGNOSIS_STATUSES.map((s) => (
          <option key={s} value={s}>
            {s.replace("_", " ")}
          </option>
        ))}
      </select>
      <button className="rounded bg-blue-600 px-3 py-1.5 text-sm text-white disabled:opacity-50" disabled={props.pending}>
        {props.pending ? "Saving…" : "Save"}
      </button>
      <button type="button" className="px-2 text-sm text-slate-600" onClick={props.onCancel}>
        Cancel
      </button>
      {props.error && <p className="w-full text-sm text-red-600">{props.error}</p>}
    </form>
  );
}
