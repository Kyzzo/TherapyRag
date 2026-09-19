import { useParams } from "react-router-dom";

// TODO (Frontend): profile header, session timeline, document list/viewer + upload,
// AI overview panel (draft/approve), and the "Ask about this patient" chat with citations.
export default function PatientProfile() {
  const { patientId } = useParams();
  return (
    <section>
      <h1>Patient {patientId}</h1>
      <h2>Overview</h2>
      <p>AI-generated overview (draft/approve) goes here.</p>
      <h2>Session timeline</h2>
      <h2>Documents</h2>
      <h2>Ask about this patient</h2>
      <p className="ai-note">AI-generated from records — verify against the cited source.</p>
    </section>
  );
}
