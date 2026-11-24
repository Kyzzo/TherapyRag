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

export default function App() {
  return (
    <Routes>
      <Route path="/sign-in/*" element={<SignInPage />} />
      <Route path="/sign-up/*" element={<SignUpPage />} />
      <Route path="/" element={<RequireSignIn><DashboardPage /></RequireSignIn>} />
      <Route path="/admin" element={<RequireSignIn><AdminPage /></RequireSignIn>} />
      <Route path="/patients/:patientId" element={<RequireSignIn><PatientPage /></RequireSignIn>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
