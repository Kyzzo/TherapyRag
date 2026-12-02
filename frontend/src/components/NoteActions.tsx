// One private note: shows it, edits it in place (keeps line breaks), or deletes it.
// Delete asks for a second click instead of a browser pop-up (from PR #24).
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { deleteNote, updateNote, type Note } from "../api";

export default function NoteActions({ note, patientId }: { note: Note; patientId: number }) {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<string | null>(null); // null = not editing
  const [confirmDelete, setConfirmDelete] = useState(false);
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["notes", patientId] });

  const save = useMutation({
    mutationFn: (text: string) => updateNote(note.note_id, text),
    onSuccess: () => {
      setDraft(null);
      refresh();
    },
  });
  const remove = useMutation({ mutationFn: () => deleteNote(note.note_id), onSuccess: refresh });
  const error = save.error ?? remove.error;

  return (
    <>
      {draft === null ? (
        <p className="whitespace-pre-wrap">{note.note_text}</p>
      ) : (
        <textarea className="w-full rounded border p-2" rows={4} maxLength={5000} value={draft} onChange={(e) => setDraft(e.target.value)} autoFocus />
      )}
      <div className="mt-1 flex items-center gap-3 text-xs">
        {draft === null ? (
          <>
            <button className="text-blue-600" onClick={() => setDraft(note.note_text)}>
              Edit
            </button>
            <button
              className="text-red-600 disabled:opacity-50"
              disabled={remove.isPending}
              onClick={() => (confirmDelete ? remove.mutate() : setConfirmDelete(true))}
            >
              {confirmDelete ? "Click again to delete" : "Delete"}
            </button>
            {confirmDelete && (
              <button className="text-slate-500" onClick={() => setConfirmDelete(false)}>
                Keep
              </button>
            )}
          </>
        ) : (
          <>
            <button
              className="text-blue-600 disabled:opacity-50"
              disabled={!draft.trim() || draft === note.note_text || save.isPending}
              onClick={() => save.mutate(draft.trim())}
            >
              {save.isPending ? "Saving…" : "Save"}
            </button>
            <button className="text-slate-600" onClick={() => setDraft(null)}>
              Cancel
            </button>
          </>
        )}
        <span className="text-slate-400">
          {new Date(note.created_at).toLocaleString()}
          {note.updated_at !== note.created_at && " (edited)"}
        </span>
      </div>
      {error && <p className="text-xs text-red-600">{error.message}</p>}
    </>
  );
}
