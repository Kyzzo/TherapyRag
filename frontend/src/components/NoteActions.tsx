import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { deleteNote, updateNote, type Note } from "../api";

export default function NoteActions({ note, patientId }: { note: Note; patientId: number }) {
  const queryClient = useQueryClient();
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["notes", patientId] });
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(note.note_text);
  const [confirmDelete, setConfirmDelete] = useState(false);

  async function save() {
    await updateNote(note.note_id, text);
    setEditing(false);
    refresh();
  }
  async function remove() {
    if (!confirmDelete) return setConfirmDelete(true);
    await deleteNote(note.note_id);
    refresh();
  }

  if (editing) {
    return (
      <div className="mt-1 text-xs">
        <textarea className="w-full rounded border p-1 text-sm" rows={2} value={text} onChange={(e) => setText(e.target.value)} />
        <button className="text-blue-600" disabled={!text.trim()} onClick={save}>Save</button>
        <button className="ml-3 text-slate-500" onClick={() => { setText(note.note_text); setEditing(false); }}>Cancel</button>
      </div>
    );
  }
  return (
    <div className="mt-1 flex gap-3 text-xs">
      <button className="text-blue-600" onClick={() => setEditing(true)}>Edit</button>
      <button className="text-red-600" onClick={remove}>{confirmDelete ? "Click again to delete" : "Delete"}</button>
      {confirmDelete && <button className="text-slate-500" onClick={() => setConfirmDelete(false)}>Keep</button>}
    </div>
  );
}
