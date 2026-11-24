// Decides which page to show based on the URL.
import { useAuth } from "@clerk/react";
import type { ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { setTokenGetter } from "./api";
import AdminPage from "./pages/AdminPage";
import DashboardPage from "./pages/DashboardPage";
import PatientPage from "./pages/PatientPage";
import SignInPage from "./pages/SignInPage";
import SignUpPage from "./pages/SignUpPage";

// Sends people to /sign-in if they aren't signed in.
function RequireSignIn({ children }: { children: ReactNode }) {
  const { isLoaded, isSignedIn, getToken } = useAuth();
  if (!isLoaded) return <p className="p-8">Loading…</p>;
  if (!isSignedIn) return <Navigate to="/sign-in" replace />;
  setTokenGetter(getToken); // api.ts sends this token with every request
  return children;
}

// Shown on every page: this is a class project, not a medical records system.
function DemoNotice() {
  return (
    <div role="note" className="bg-amber-100 px-4 py-1 text-center text-xs text-amber-900">
      Demo with fictional records only. Not for real patient data: record text is sent to an outside AI
      provider, and the system is not HIPAA compliant.
    </div>
  );
}

export default function App() {
  return (
    <>
    <DemoNotice />
    <Routes>
      <Route path="/sign-in/*" element={<SignInPage />} />
      <Route path="/sign-up/*" element={<SignUpPage />} />
      <Route path="/" element={<RequireSignIn><DashboardPage /></RequireSignIn>} />
      <Route path="/admin" element={<RequireSignIn><AdminPage /></RequireSignIn>} />
      <Route path="/patients/:patientId" element={<RequireSignIn><PatientPage /></RequireSignIn>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
    </>
  );
}
