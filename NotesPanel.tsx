// Therapist-private notes. Other therapists never see these.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { addNote, getNotes } from "../api";
import NoteActions from "./NoteActions";

export default function NotesPanel({ patientId }: { patientId: number }) {
  const queryClient = useQueryClient();
  const [text, setText] = useState("");
  const notes = useQuery({ queryKey: ["notes", patientId], queryFn: () => getNotes(patientId) });

  const save = useMutation({
    mutationFn: () => addNote(patientId, text),
    onSuccess: () => {
      setText("");
      queryClient.invalidateQueries({ queryKey: ["notes", patientId] });
    },
  });

  return (
    <section className="rounded-lg bg-white p-4 shadow">
      <h2 className="mb-2 font-semibold">My Private Notes</h2>
      <textarea
        className="w-full rounded border p-2 text-sm"
        rows={2}
        placeholder="Only you can see these notes"
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      <button
        className="mt-1 rounded bg-slate-700 px-3 py-1 text-sm text-white disabled:opacity-50"
        disabled={!text.trim() || save.isPending}
        onClick={() => save.mutate()}
      >
        Save note
      </button>
      <ul className="mt-3 space-y-2 text-sm">
        {notes.data?.map((note) => (
          <li key={note.note_id} className="rounded bg-slate-50 p-2">
            <p className="whitespace-pre-wrap">{note.note_text}</p>
            <p className="text-xs text-slate-400">{new Date(note.created_at).toLocaleString()}</p>
            <NoteActions note={note} patientId={patientId} />
          </li>
        ))}
      </ul>
    </section>
  );
}
