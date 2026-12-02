import { useState, type FormEvent } from "react";
import { UserButton } from "@clerk/react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { createPatient, deletePatient, getMe, getPatients, type PatientInput } from "../api";

const inputClass =
  "w-full rounded-lg border border-slate-300 p-2 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200";

export default function DashboardPage() {
  // useQuery fetches the data and gives us loading / error states for free.
  const queryClient = useQueryClient();
  const patients = useQuery({ queryKey: ["patients"], queryFn: getPatients });
  const me = useQuery({ queryKey: ["me"], queryFn: getMe });
  const isAdmin = me.data?.role === "admin";

  const [search, setSearch] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [dateOfBirth, setDateOfBirth] = useState("");
  const [status, setStatus] = useState<PatientInput["status"]>("active");
  const [formError, setFormError] = useState("");

  const createMutation = useMutation({
    mutationFn: createPatient,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["patients"] });
      setName("");
      setDateOfBirth("");
      setStatus("active");
      setFormError("");
      setShowForm(false);
    },
    onError: (error) => setFormError(error.message || "Could not add patient."),
  });

  const deleteMutation = useMutation({
    mutationFn: deletePatient,
    onSuccess: async () => {
      // discard cached profile and chat data from previously visited pages
      queryClient.removeQueries({ type: "inactive" });
      await queryClient.invalidateQueries({ queryKey: ["patients"] });
    },
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");
    if (!name.trim()) {
      setFormError("Please enter the patient's name");
      return;
    }
    // An empty date field means "unknown": send null, not "" (the API rejects "")
    createMutation.mutate({ name: name.trim(), date_of_birth: dateOfBirth || null, status });
  }

  const query = search.trim().toLowerCase();
  const shown = patients.data?.filter((patient) => patient.name.toLowerCase().includes(query)) ?? [];

  return (
    <div className="mx-auto max-w-4xl p-8">
      <header className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">My Patients</h1>
          <p className="text-sm text-slate-500">Select a patient to view their records</p>
        </div>

        <div className="flex items-center gap-4">
          <button
            type="button"
            onClick={() => {
              setShowForm(!showForm);
              setFormError("");
            }}
            className="rounded-lg bg-blue-600 px-4 py-2 font-medium text-white shadow-sm transition hover:bg-blue-700"
          >
            {showForm ? "Cancel" : "+ Add Patient"}
          </button>
          {isAdmin && (
            <Link to="/admin" className="text-sm font-medium text-blue-600 hover:underline">
              Admin
            </Link>
          )}
          <UserButton /> {/* Clerk's account menu: profile + sign out */}
        </div>
      </header>

      {showForm && (
        <form onSubmit={handleSubmit} className="mb-6 space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold">Add a Patient</h2>

          <div>
            <label htmlFor="patient-name" className="mb-1 block text-sm font-medium">
              Patient name
            </label>
            <input
              id="patient-name"
              type="text"
              value={name}
              maxLength={200}
              onChange={(event) => setName(event.target.value)}
              placeholder="Enter patient name"
              required
              className={inputClass}
            />
          </div>

          <div>
            <label htmlFor="patient-dob" className="mb-1 block text-sm font-medium">
              Date of birth <span className="font-normal text-slate-500">(optional, but needed to catch duplicates)</span>
            </label>
            <input
              id="patient-dob"
              type="date"
              value={dateOfBirth}
              max={new Date().toISOString().slice(0, 10)}
              onChange={(event) => setDateOfBirth(event.target.value)}
              className={inputClass}
            />
          </div>

          <div>
            <label htmlFor="patient-status" className="mb-1 block text-sm font-medium">
              Status
            </label>
            <select
              id="patient-status"
              value={status}
              onChange={(event) => setStatus(event.target.value as PatientInput["status"])}
              className={inputClass}
            >
              <option value="active">active</option>
              <option value="inactive">inactive</option>
            </select>
          </div>

          {formError && (
            <p role="alert" className="text-sm text-red-600">
              {formError}
            </p>
          )}

          <button
            type="submit"
            disabled={createMutation.isPending}
            className="rounded-lg bg-blue-600 px-4 py-2 font-medium text-white shadow-sm transition hover:bg-blue-700 disabled:opacity-50"
          >
            {createMutation.isPending ? "Saving..." : "Save Patient"}
          </button>
        </form>
      )}

      {(patients.data?.length ?? 0) > 0 && (
        <input
          type="search"
          aria-label="Search patients by name"
          placeholder="Search patients by name…"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          className={`${inputClass} mb-4`}
        />
      )}

      {patients.isLoading && <p className="text-slate-500">Loading...</p>}
      {patients.error && <p className="text-red-600">{patients.error.message}</p>}

      {patients.data?.length === 0 && (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
          <p className="font-medium text-slate-700">No patients yet</p>
          <p className="mt-1 text-sm text-slate-500">Click "+ Add Patient" to add your first one.</p>
        </div>
      )}
      {query && patients.data && patients.data.length > 0 && shown.length === 0 && (
        <p className="text-sm text-slate-500">No patients match "{search}".</p>
      )}

      {deleteMutation.error && (
        <p role="alert" className="mb-3 text-sm text-red-600">
          Could not finish deleting patient {deleteMutation.variables}. {deleteMutation.error.message}
        </p>
      )}

      <ul className="grid gap-3 sm:grid-cols-2">
        {shown.map((patient) => (
          <li key={patient.patient_id} className="rounded-xl border border-slate-200 bg-white shadow-sm">
            <Link to={`/patients/${patient.patient_id}`} className="block rounded-xl px-4 py-3 hover:bg-slate-50">
              <p className="font-semibold">{patient.name}</p>
              <span
                className={`mt-1 inline-block rounded-full px-2 py-0.5 text-xs font-medium ${
                  patient.status.toLowerCase() === "active" ? "bg-green-100 text-green-700" : "bg-slate-200 text-slate-600"
                }`}
              >
                {patient.status.toLowerCase()}
              </span>
            </Link>

            {isAdmin && (
              <button
                type="button"
                className="block w-full rounded-b-xl border-t border-slate-100 px-4 py-2 text-left text-sm font-medium text-red-700 hover:bg-red-50 disabled:opacity-50"
                disabled={deleteMutation.isPending}
                onClick={() => {
                  const confirmed = window.confirm(
                    `Permanently delete ${patient.name} (ID ${patient.patient_id})?\n\n` +
                      "This deletes their records, uploaded documents, notes, and saved chats for every therapist. This cannot be undone.",
                  );
                  if (confirmed) deleteMutation.mutate(patient.patient_id);
                }}
              >
                {deleteMutation.isPending && deleteMutation.variables === patient.patient_id ? "Deleting..." : "Delete patient"}
              </button>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
