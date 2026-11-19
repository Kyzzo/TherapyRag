import { useState } from "react";
import { UserButton } from "@clerk/react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { getPatients, createPatient, getMe } from "../api";
import type { SyntheticEvent } from "react";

export default function DashboardPage() {
  // useQuery fetches the data and gives us loading / error states for free.
  const queryClient = useQueryClient();
  const patients = useQuery({ queryKey: ["patients"], queryFn: getPatients });
  const me = useQuery({ queryKey: ["me"], queryFn: getMe }); // to show the Admin link to admins

  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [dateOfBirth, setDateOfBirth] = useState("");
  const [status, setStatus] = useState("Active");
  const [formError, setFormError] = useState("");

  const createMutation = useMutation({
    mutationFn: createPatient,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["patients"] });
      setName("");
      setDateOfBirth("");
      setStatus("Active");
      setFormError("");
      setShowForm(false);
    },
    onError: (error) => {
      setFormError(error.message || "Could not add patient.");
    },
  });

  function handleSubmit(event: React.SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");

    if (!name.trim()) {
      setFormError("Please enter the patient's name");
      return;
    }

    createMutation.mutate({
      name: name.trim(),
      date_of_birth: dateOfBirth,
      status,
    });
  }

  const inputClass =
    "w-full rounded-lg border border-slate-300 p-2 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200";

  return (
    <div className="mx-auto max-w-4xl p-8">
      <header className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">My Patients</h1>
          <p className="text-sm text-slate-500">
            Select a patient to view their records
          </p>
        </div>

        {/* add patient form */}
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
          {me.data?.role === "admin" && (
            <Link to="/admin" className="text-sm font-medium text-blue-600 hover:underline">
              Admin
            </Link>
          )}
          <UserButton /> {/* Clerk's account menu: profile + sign out */}
        </div>
      </header>

      {showForm && (
        <form
          onSubmit={handleSubmit}
          className="mb-6 space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
        >
          <h2 className="text-lg font-semibold">Add a Patient</h2>

          <div>
            <label
              htmlFor="patient-name"
              className="mb-1 block text-sm font-medium"
            >
              Patient name
            </label>

            <input
              id="patient-name"
              type="text"
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="Enter patient name"
              required
              className={inputClass}
            />
          </div>

          <div>
            <label
              htmlFor="patient-dob"
              className="mb-1 block text-sm font-medium"
            >
              Date of Birth
            </label>

            <input
              id="patient-dob"
              type="date"
              value={dateOfBirth}
              onChange={(event) => setDateOfBirth(event.target.value)}
              className={inputClass}
            />
          </div>

          <div>
            <label
              htmlFor="patient-status"
              className="mb-1 block text-sm font-medium"
            >
              Status
            </label>

            <select
              id="patient-status"
              value={status}
              onChange={(event) => setStatus(event.target.value)}
              className={inputClass}
            >
              <option value="Active">Active</option>
              <option value="Inactive">Inactive</option>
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

      {/* TODO (Frontend, Week 2): add a search box to filter patients by name */}

      {patients.isLoading && <p className="text-slate-500">Loading...</p>}
      {patients.error && (
        <p className="text-red-600">{patients.error.message}</p>
      )}
      
      {patients.data?.length === 0 && (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
          <p className="font-medium text-slate-700">No patients yet</p>
          <p className="mt-1 text-sm text-slate-500">
            Click "+ Add Patient" to add your first one.
          </p>
        </div>
      )}
      
      <ul className="grid gap-3 sm:grid-cols-2">
        {patients.data?.map((patient) => (
          <li key={patient.patient_id}>
            <Link
              to={`/patients/${patient.patient_id}`}
              className="block rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-blue-300 hover:shadow-md"
            >
              <p className="font-semibold">{patient.name}</p>

              <span
                className={`mt-1 inline-block rounded-full px-2 py-0.5 text-xs font-medium ${
                  patient.status === "Active"
                    ? "bg-green-100 text-green-700"
                    : "bg-slate-200 text-slate-600"
                }`}
              >
                {patient.status}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
