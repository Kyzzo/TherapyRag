// "Ask about this patient": the main RAG feature.
import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { askQuestion, type Source } from "../api";
import SourceList from "./SourceList";

type Message = { sender: "therapist" | "ai"; text: string; sources?: Source[] };

export default function ChatPanel({ patientId }: { patientId: number }) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState("");
  const [conversationId, setConversationId] = useState<number | null>(null);

  const ask = useMutation({
    mutationFn: (q: string) => askQuestion(patientId, q, conversationId),
    onSuccess: (response) => {
      setConversationId(response.conversation_id);
      setMessages((prev) => [...prev, { sender: "ai", text: response.answer, sources: response.sources }]);
    },
  });

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!question.trim()) return;
    setMessages((prev) => [...prev, { sender: "therapist", text: question }]);
    ask.mutate(question);
    setQuestion("");
  }

  // TODO (Frontend, Week 5): list past conversations (GET /patients/{id}/conversations) and let the therapist reopen them.

  return (
    <section className="flex h-[80vh] flex-col rounded-lg bg-white shadow">
      <header className="border-b p-4">
        <h2 className="font-semibold">Ask about this patient</h2>
        <p className="text-xs text-slate-500">Answers use only this patient's records. Always verify against the sources.</p>
      </header>

      <div className="flex-1 space-y-3 overflow-y-auto p-4">
        {messages.length === 0 && (
          <p className="text-sm text-slate-400">Try: "What recurring stressors has this patient mentioned?"</p>
        )}
        {messages.map((message, index) => (
          <div
            key={index}
            className={`rounded-lg p-3 text-sm ${message.sender === "therapist" ? "ml-12 bg-blue-600 text-white" : "mr-12 bg-slate-100"}`}
          >
            <p className="whitespace-pre-wrap">{message.text}</p>
            {message.sources && <SourceList sources={message.sources} />}
          </div>
        ))}
        {ask.isPending && <p className="text-sm text-slate-400">Searching records and writing an answer…</p>}
        {ask.error && <p className="text-sm text-red-600">{ask.error.message}</p>}
      </div>

      <form onSubmit={handleSubmit} className="flex gap-2 border-t p-4">
        <input
          className="flex-1 rounded border p-2 text-sm"
          placeholder="Ask a question…"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <button className="rounded bg-blue-600 px-4 text-sm text-white disabled:opacity-50" disabled={ask.isPending}>
          Ask
        </button>
      </form>
    </section>
  );
}
