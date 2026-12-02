// "Ask about this patient": the main RAG feature.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import {
  askQuestion,
  getConversationMessages,
  getConversations,
  type AnswerStatus,
  type ChatFilters,
  type Claim,
  type Source,
} from "../api";
import ClaimList from "./ClaimList";
import SourceList from "./SourceList";

type ChatMessage = {
  sender: "therapist" | "ai";
  text: string;
  sources?: Source[];
  status?: AnswerStatus | null;
  claims?: Claim[];
  missingInfo?: string | null;
  followups?: string[];
};

const MAX_QUESTION = 2000; // same limit as the backend

const STATUS_LABELS: Partial<Record<AnswerStatus, { text: string; style: string }>> = {
  partial: { text: "Partial answer", style: "bg-amber-100 text-amber-800" },
  insufficient_evidence: { text: "Not in the records", style: "bg-slate-200 text-slate-700" },
  out_of_scope: { text: "Outside what the assistant does", style: "bg-purple-100 text-purple-800" },
};

export default function ChatPanel({ patientId }: { patientId: number }) {
  const queryClient = useQueryClient();

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [conversationId, setConversationId] = useState<number | null>(null);
  const [showFilters, setShowFilters] = useState(false);
  const [filters, setFilters] = useState<ChatFilters>({});
  const activeFilters = Object.values(filters).some((v) => v !== undefined && v !== "");

  // the patient's saved chats, for the dropdown
  const conversations = useQuery({ queryKey: ["conversations", patientId], queryFn: () => getConversations(patientId) });

  // the messages of the selected saved chat
  const history = useQuery({
    queryKey: ["conversation-messages", conversationId],
    queryFn: () => getConversationMessages(conversationId!),
    enabled: conversationId != null,
  });

  useEffect(() => {
    if (conversationId === null) {
      setMessages([]);
      return;
    }
    if (history.data) {
      setMessages(
        history.data.map((m) => ({
          sender: m.sender_type,
          text: m.message_text,
          sources: m.sources?.length ? m.sources : undefined,
          status: m.status,
          claims: m.claims,
          missingInfo: m.missing_info,
          followups: m.suggested_followups,
        })),
      );
    }
  }, [conversationId, history.data]);

  const ask = useMutation({
    mutationFn: (q: string) => askQuestion(patientId, q, conversationId, cleanFilters(filters)),
    onSuccess: (response) => {
      setConversationId(response.conversation_id);
      setMessages((prev) => [
        ...prev,
        {
          sender: "ai",
          text: response.answer,
          sources: response.sources,
          status: response.status,
          claims: response.claims,
          missingInfo: response.missing_info,
          followups: response.suggested_followups,
        },
      ]);
      queryClient.invalidateQueries({ queryKey: ["conversations", patientId] });
      queryClient.invalidateQueries({ queryKey: ["conversation-messages", response.conversation_id] });
    },
  });

  function send(text: string) {
    const q = text.trim();
    if (!q || ask.isPending) return;
    setMessages((prev) => [...prev, { sender: "therapist", text: q }]);
    ask.mutate(q);
    setQuestion("");
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    send(question);
  }

  const lastAi = [...messages].reverse().find((m) => m.sender === "ai");

  return (
    <section className="flex h-[80vh] flex-col rounded-lg bg-white shadow">
      <header className="border-b p-4">
        <h2 className="font-semibold">Ask about this patient</h2>
        <p className="text-xs text-slate-500">
          Answers use only this patient&apos;s records. Click a statement to see the exact words it&apos;s based on.
        </p>

        {/* pick a saved chat, or start a new one */}
        <div className="mt-3 flex gap-2">
          <select
            aria-label="Saved chats"
            className="min-w-0 flex-1 rounded border p-2 text-sm"
            value={conversationId ?? ""}
            onChange={(event) => {
              const value = event.target.value;
              setConversationId(value ? Number(value) : null);
              setMessages([]);
            }}
          >
            <option value="">New Chat</option>
            {conversations.data?.map((conversation) => (
              <option key={conversation.conversation_id} value={conversation.conversation_id}>
                {conversation.title}
              </option>
            ))}
          </select>
          <button
            type="button"
            className={`rounded border px-3 text-sm ${activeFilters ? "border-blue-500 text-blue-700" : "text-slate-600"}`}
            onClick={() => setShowFilters(!showFilters)}
            aria-expanded={showFilters}
          >
            {activeFilters ? "Search window ●" : "Search window"}
          </button>
        </div>

        {showFilters && <FilterForm filters={filters} onChange={setFilters} />}

        {conversations.error && <p className="mt-2 text-sm text-red-600">{conversations.error.message}</p>}
      </header>

      <div className="flex-1 space-y-3 overflow-y-auto p-4">
        {history.isLoading && <p className="text-sm text-slate-400">Loading saved chat...</p>}
        {conversationId != null && history.error && (
          <p role="alert" className="text-sm text-red-600">
            Couldn&apos;t load this saved chat. {history.error.message}
          </p>
        )}

        {messages.length === 0 && !history.isLoading && (
          <p className="text-sm text-slate-400">Try: &quot;What recurring stressors has this patient mentioned?&quot;</p>
        )}

        {messages.map((message, index) =>
          message.sender === "therapist" ? (
            <div key={index} className="ml-12 rounded-lg bg-blue-600 p-3 text-sm whitespace-pre-wrap text-white">
              {message.text}
            </div>
          ) : (
            <AiMessage key={index} message={message} />
          ),
        )}

        {ask.isPending && <p className="text-sm text-slate-400">Searching records and writing an answer…</p>}
        {ask.error && <p className="text-sm text-red-600">{ask.error.message}</p>}

        {!ask.isPending && lastAi?.followups && lastAi.followups.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {lastAi.followups.map((followup) => (
              <button
                key={followup}
                className="rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-left text-xs text-blue-800 hover:bg-blue-100"
                onClick={() => send(followup)}
              >
                {followup}
              </button>
            ))}
          </div>
        )}
      </div>

      <form onSubmit={handleSubmit} className="border-t p-4">
        <div className="flex gap-2">
          <input
            className="flex-1 rounded border p-2 text-sm"
            placeholder={conversationId ? "Ask a follow-up…" : "Ask a question…"}
            maxLength={MAX_QUESTION}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          <button className="rounded bg-blue-600 px-4 text-sm text-white disabled:opacity-50" disabled={ask.isPending || !question.trim()}>
            Ask
          </button>
        </div>
        {question.length > MAX_QUESTION * 0.9 && (
          <p className="mt-1 text-xs text-slate-500">
            {question.length} / {MAX_QUESTION} characters
          </p>
        )}
      </form>
    </section>
  );
}

function AiMessage({ message }: { message: ChatMessage }) {
  const label = message.status ? STATUS_LABELS[message.status] : undefined;
  const claims = message.claims ?? [];
  // A decline's wording comes first in the text, before the facts the AI was still allowed to cite.
  const intro = message.status === "out_of_scope" ? message.text.split("\n\nRelevant records:")[0] : null;

  return (
    <div className="mr-12 rounded-lg bg-slate-100 p-3 text-sm">
      {label && <span className={`mb-1 inline-block rounded px-2 py-0.5 text-xs font-medium ${label.style}`}>{label.text}</span>}
      {claims.length > 0 ? (
        <>
          {intro && <p className="mb-2">{intro}</p>}
          <ClaimList claims={claims} sources={message.sources ?? []} />
          {message.missingInfo && message.status === "partial" && (
            <p className="mt-2 text-slate-600">Not found in the records: {message.missingInfo}</p>
          )}
        </>
      ) : (
        <p className="whitespace-pre-wrap">{message.text}</p>
      )}
      {message.sources && <SourceList sources={message.sources} />}
    </div>
  );
}

// Only search part of the record: between two dates, and/or the last N sessions.
function FilterForm({ filters, onChange }: { filters: ChatFilters; onChange: (f: ChatFilters) => void }) {
  const field = "rounded border p-1 text-sm";
  return (
    <div className="mt-2 flex flex-wrap items-center gap-2 rounded bg-slate-50 p-2 text-xs text-slate-600">
      <label className="flex items-center gap-1">
        From
        <input type="date" className={field} value={filters.date_from ?? ""} onChange={(e) => onChange({ ...filters, date_from: e.target.value || undefined })} />
      </label>
      <label className="flex items-center gap-1">
        to
        <input type="date" className={field} value={filters.date_to ?? ""} onChange={(e) => onChange({ ...filters, date_to: e.target.value || undefined })} />
      </label>
      <label className="flex items-center gap-1">
        or the last
        <input
          type="number"
          min={1}
          max={100}
          className={`${field} w-16`}
          value={filters.last_sessions ?? ""}
          onChange={(e) => onChange({ ...filters, last_sessions: e.target.value ? Number(e.target.value) : undefined })}
        />
        sessions
      </label>
      {Object.keys(cleanFilters(filters)).length > 0 && (
        <button type="button" className="text-blue-600 hover:underline" onClick={() => onChange({})}>
          Clear
        </button>
      )}
      <span className="w-full">Applies to the next questions you ask. Empty = search all records.</span>
    </div>
  );
}

function cleanFilters(filters: ChatFilters): ChatFilters {
  return Object.fromEntries(Object.entries(filters).filter(([, v]) => v !== undefined && v !== "")) as ChatFilters;
}
