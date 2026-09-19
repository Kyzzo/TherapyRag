import { Link, Navigate, Route, Routes } from "react-router-dom";

import Login from "./pages/Login";
import PatientProfile from "./pages/PatientProfile";
import Patients from "./pages/Patients";
import PortalHome from "./pages/PortalHome";

// Routes mirror the two interfaces in DESIGN.md: therapist (/patients/...) and patient (/portal).
// TODO (Frontend): auth context + route guards by role once /auth/me exists.
export default function App() {
  return (
    <>
      <header className="topbar">
        <Link to="/patients">TherapyRag</Link>
        <span className="banner">Prototype — synthetic data only</span>
      </header>
      <main>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/patients" element={<Patients />} />
          <Route path="/patients/:patientId" element={<PatientProfile />} />
          <Route path="/portal" element={<PortalHome />} />
          <Route path="*" element={<Navigate to="/patients" replace />} />
        </Routes>
      </main>
    </>
  );
}
