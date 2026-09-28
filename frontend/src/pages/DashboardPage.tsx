import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { getPatients, logout } from "../api";

export default function DashboardPage() {
  const navigate = useNavigate();
  // useQuery fetches the data and gives us loading / error states for free.
  const patients = useQuery({ queryKey: ["patients"], queryFn: getPatients });

  return (
    <div className="mx-auto max-w-4xl p-8">
      <header className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-bold">My Patients</h1>
        <button className="text-sm text-slate-500 hover:underline" onClick={() => { logout(); navigate("/login"); }}>
          Log out
        </button>
      </header>

      {/* TODO (Frontend, Week 2): add a search box to filter patients by name */}

      {patients.isLoading && <p>Loading…</p>}
      {patients.error && <p className="text-red-600">{patients.error.message}</p>}
      {patients.data?.length === 0 && <p>No patients assigned to you yet.</p>}

      <ul className="grid gap-3 sm:grid-cols-2">
        {patients.data?.map((patient) => (
          <li key={patient.patient_id}>
            <Link to={`/patients/${patient.patient_id}`} className="block rounded-lg bg-white p-4 shadow hover:shadow-md">
              <p className="font-semibold">{patient.name}</p>
              <p className="text-sm text-slate-500">Status: {patient.status}</p>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
