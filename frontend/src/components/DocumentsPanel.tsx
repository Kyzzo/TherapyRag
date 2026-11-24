// Lists uploaded documents with their processing status, and lets the therapist upload new ones.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { getDocuments, openDocument, uploadDocument } from "../api";

const STATUS_COLORS: Record<string, string> = {
  pending: "bg-slate-200",
  processing: "bg-yellow-200",
  processed: "bg-green-200",
  failed: "bg-red-200",
};

export default function DocumentsPanel({ patientId }: { patientId: number }) {
  const queryClient = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [documentType, setDocumentType] = useState("session_transcript");
  const [recordDate, setRecordDate] = useState(""); // when the record was written; empty = today

  const documents = useQuery({
    queryKey: ["documents", patientId],
    queryFn: () => getDocuments(patientId),
    // While anything is still processing, re-check every 3 seconds.
    refetchInterval: (query) =>
      query.state.data?.some((d) => d.processing_status === "pending" || d.processing_status === "processing") ? 3000 : false,
  });

  const upload = useMutation({
    mutationFn: () => uploadDocument(patientId, file!, documentType, recordDate || undefined),
    onSuccess: () => {
      setFile(null);
      setRecordDate("");
      queryClient.invalidateQueries({ queryKey: ["documents", patientId] }); // refresh the list
      queryClient.invalidateQueries({ queryKey: ["sessions", patientId] }); // a transcript adds a session
    },
  });

  return (
    <section className="rounded-lg bg-white p-4 shadow">
      <h2 className="mb-2 font-semibold">Documents</h2>

      <ul className="mb-4 space-y-1 text-sm">
        {documents.data?.map((doc) => (
          <li key={doc.document_id} className="flex items-center justify-between">
            <span>
              <button className="text-blue-600 hover:underline" onClick={() => openDocument(doc.document_id)}>
                {doc.file_name}
              </button>
              {doc.document_date && <span className="ml-2 text-xs text-slate-500">{doc.document_date}</span>}
            </span>
            <span className={`rounded px-2 text-xs ${STATUS_COLORS[doc.processing_status] ?? ""}`}>{doc.processing_status}</span>
          </li>
        ))}
      </ul>
      {documents.data?.some((doc) => doc.processing_status === "failed") && (
        <p className="-mt-2 mb-4 text-xs text-slate-600">
          A file usually fails because it has no readable text, e.g. a scanned PDF (a photo of a page). Scanned files
          aren&apos;t supported: upload the original Word or text file, or a PDF you can select text in.
        </p>
      )}

      <div className="flex flex-wrap items-center gap-2 text-sm">
        <input type="file" accept=".pdf,.docx,.txt" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        <select className="rounded border p-1" value={documentType} onChange={(e) => setDocumentType(e.target.value)}>
          <option value="session_transcript">Session transcript</option>
          <option value="diagnosis_record">Diagnosis record</option>
          <option value="clinical_note">Clinical note</option>
        </select>
        <label className="flex items-center gap-1 text-slate-600">
          Record date
          <input
            type="date"
            className="rounded border p-1"
            value={recordDate}
            max={new Date().toISOString().slice(0, 10)}
            onChange={(e) => setRecordDate(e.target.value)}
          />
        </label>
        <button
          className="rounded bg-blue-600 px-3 py-1 text-white disabled:opacity-50"
          disabled={!file || upload.isPending}
          onClick={() => upload.mutate()}
        >
          {upload.isPending ? "Uploading…" : "Upload"}
        </button>
      </div>
      {upload.error && <p className="mt-2 text-sm text-red-600">{upload.error.message}</p>}
    </section>
  );
}
