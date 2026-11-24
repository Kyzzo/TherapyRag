import { useQueryClient } from "@tanstack/react-query";
import { deleteNote, updateNote, type Note } from "../api";

export default function NoteActions({ note, patientId }: { note: Note; patientId: number }) {
  const queryClient = useQueryClient();
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["notes", patientId] });

  async function edit() {
    const newText = window.prompt("Edit note", note.note_text);
    if (newText?.trim() && newText !== note.note_text) await updateNote(note.note_id, newText).then(refresh);
  }
  async function remove() {
    if (window.confirm("Delete this note?")) await deleteNote(note.note_id).then(refresh);
  }

  return (
    <div className="mt-1 flex gap-3 text-xs">
      <button className="text-blue-600" onClick={edit}>Edit</button>
      <button className="text-red-600" onClick={remove}>Delete</button>
    </div>
  );
}