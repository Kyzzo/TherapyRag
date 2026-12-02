// Lists uploaded documents with their processing status; upload, retry a failed one, or delete one.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { deleteDocument, getDocuments, openDocument, reprocessDocument, uploadDocument, type DocumentInfo } from "../api";

const STATUS_COLORS: Record<string, string> = {
  pending: "bg-slate-200",
  processing: "bg-yellow-200",
  processed: "bg-green-200",
  failed: "bg-red-200",
};

export default function DocumentsPanel({ patientId, canEdit }: { patientId: number; canEdit: boolean }) {
  const queryClient = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [fileInputKey, setFileInputKey] = useState(0); // changing it clears the file picker
  const [documentType, setDocumentType] = useState("session_transcript");
  const [recordDate, setRecordDate] = useState(""); // when the record was written; empty = today

  const documents = useQuery({
    queryKey: ["documents", patientId],
    queryFn: () => getDocuments(patientId),
    // While anything is still processing, re-check every 3 seconds.
    refetchInterval: (query) =>
      query.state.data?.some((d) => d.processing_status === "pending" || d.processing_status === "processing") ? 3000 : false,
  });

  // Records changed: the lists, the timeline, and whether saved summaries are out of date all depend on them.
  const refreshAll = () =>
    ["documents", "sessions", "overview", "session-summaries"].forEach((key) =>
      queryClient.invalidateQueries({ queryKey: [key, patientId] }),
    );

  const upload = useMutation({
    mutationFn: () => uploadDocument(patientId, file!, documentType, recordDate || undefined),
    onSuccess: () => {
      setFile(null);
      setFileInputKey((k) => k + 1);
      setRecordDate("");
      refreshAll();
    },
  });
  const retry = useMutation({ mutationFn: reprocessDocument, onSuccess: refreshAll });
  const remove = useMutation({ mutationFn: deleteDocument, onSuccess: refreshAll });

  function confirmDelete(doc: DocumentInfo) {
    const sessionNote = doc.document_type === "session_transcript" ? " If it's the only record of its session, the session is removed too." : "";
    if (window.confirm(`Delete "${doc.file_name}"? It will no longer be used in answers or summaries.${sessionNote}`)) {
      remove.mutate(doc.document_id);
    }
  }

  return (
    <section className="rounded-lg bg-white p-4 shadow">
      <h2 className="mb-2 font-semibold">Documents</h2>

      {documents.data?.length === 0 && <p className="mb-3 text-sm text-slate-500">No documents yet.</p>}
      <ul className="mb-4 space-y-1 text-sm">
        {documents.data?.map((doc) => (
          <li key={doc.document_id} className="flex items-center justify-between gap-2">
            <span className="min-w-0 truncate">
              <button className="text-blue-600 hover:underline" onClick={() => openDocument(doc.document_id)}>
                {doc.file_name}
              </button>
              {doc.document_date && <span className="ml-2 text-xs text-slate-500">{doc.document_date}</span>}
            </span>
            <span className="flex shrink-0 items-center gap-2 text-xs">
              <span className={`rounded px-2 ${STATUS_COLORS[doc.processing_status] ?? ""}`}>{doc.processing_status}</span>
              {canEdit && doc.processing_status === "failed" && (
                <button className="text-blue-600 hover:underline disabled:opacity-50" disabled={retry.isPending} onClick={() => retry.mutate(doc.document_id)}>
                  Retry
                </button>
              )}
              {canEdit && (
                <button className="text-red-600 hover:underline disabled:opacity-50" disabled={remove.isPending} onClick={() => confirmDelete(doc)}>
                  Delete
                </button>
              )}
            </span>
          </li>
        ))}
      </ul>
      {documents.data?.some((doc) => doc.processing_status === "failed") && (
        <p className="-mt-2 mb-4 text-xs text-slate-600">
          A file usually fails because it has no readable text, e.g. a scanned PDF (a photo of a page). Scanned files
          aren&apos;t supported: upload the original Word or text file, or a PDF you can select text in.
        </p>
      )}
      {(retry.error || remove.error) && <p className="mb-3 text-sm text-red-600">{(retry.error ?? remove.error)?.message}</p>}

      {canEdit && (
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <input key={fileInputKey} type="file" accept=".pdf,.docx,.txt" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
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
      )}
      {upload.error && <p className="mt-2 text-sm text-red-600">{upload.error.message}</p>}
    </section>
  );
}
