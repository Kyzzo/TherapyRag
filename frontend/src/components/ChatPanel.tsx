// "Ask about this patient": the main RAG feature.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import {
  askQuestion,
  getConversationMessages,
  getConversations,
  type Source,
} from "../api";
import SourceList from "./SourceList";

type Message = { sender: "therapist" | "ai"; text: string; sources?: Source[] };

export default function ChatPanel({ patientId }: { patientId: number }) {
  const queryClient = useQueryClient();

  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState("");
  const [conversationId, setConversationId] = useState<number | null>(null);

  // load patient's saved chats for the dropdown
  const conversations = useQuery({
    queryKey: ["conversations", patientId],
    queryFn: () => getConversations(patientId),
  });

  // load messages after a saved chat is selected
  const history = useQuery({
    queryKey: ["conversation-messages", conversationId],
    queryFn: () => getConversationMessages(conversationId!),
    enabled: conversationId != null,
  });

  // put selected chat's saved messages into the message area
  useEffect(() => {
    if (conversationId === null) {
      setMessages([]);
      return;
    }

    if (history.data) {
      setMessages(
        history.data.map((message) => ({
          sender: message.sender_type,
          text: message.message_text,
          sources: message.sources?.length ? message.sources : undefined,
        }))
      );
    }
  }, [conversationId, history.data]);

  const ask = useMutation({
    mutationFn: (q: string) => askQuestion(patientId, q, conversationId),
    onSuccess: (response) => {
      setConversationId(response.conversation_id);
      setMessages((prev) => [
        ...prev,
        { sender: "ai", text: response.answer, sources: response.sources },
      ]);
      // refresh saved-chat list and transcript from backend
      queryClient.invalidateQueries({
        queryKey: ["conversations", patientId],
      });

      queryClient.invalidateQueries({
        queryKey: ["conversation-messages", response.conversation_id],
      });
    },
  });

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!question.trim()) return;
    setMessages((prev) => [...prev, { sender: "therapist", text: question }]);
    ask.mutate(question);
    setQuestion("");
  }

  return (
    <section className="flex h-[80vh] flex-col rounded-lg bg-white shadow">
      <header className="border-b p-4">
        <h2 className="font-semibold">Ask about this patient</h2>
        <p className="text-xs text-slate-500">
          Answers use only this patient's records. Always verify against the
          sources.
        </p>

        {/* setlect a saved chat conversation or start a new one. */}
        <div className="mt-3 flex gap-2">
          <select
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
              <option
                key={conversation.conversation_id}
                value={conversation.conversation_id}
              >
                {conversation.title}
              </option>
            ))}
          </select>
        </div>

        {conversations.error && (
          <p className="mt-2 text-sm text-red-600">
            {conversations.error.message}
          </p>
        )}
      </header>

      <div className="flex-1 space-y-3 overflow-y-auto p-4">
        {history.isLoading && (
          <p className="text-sm text-slate-400">Loading saved chat...</p>
        )}

        {conversationId != null && history.error && (
          <p role="alert" className="text-sm text-red-600">
            Couldn't load this saved chat. {history.error.message}
          </p>
        )}

        {messages.length === 0 && (
          <p className="text-sm text-slate-400">
            Try: "What recurring stressors has this patient mentioned?"
          </p>
        )}

        {messages.map((message, index) => (
          <div
            key={index}
            className={`rounded-lg p-3 text-sm ${
              message.sender === "therapist"
                ? "ml-12 bg-blue-600 text-white"
                : "mr-12 bg-slate-100"
            }`}
          >
            <p className="whitespace-pre-wrap">{message.text}</p>
            {message.sources && <SourceList sources={message.sources} />}
          </div>
        ))}

        {ask.isPending && (
          <p className="text-sm text-slate-400">
            Searching records and writing an answer…
          </p>
        )}

        {ask.error && (
          <p className="text-sm text-red-600">{ask.error.message}</p>
        )}
      </div>

      <form onSubmit={handleSubmit} className="flex gap-2 border-t p-4">
        <input
          className="flex-1 rounded border p-2 text-sm"
          placeholder="Ask a question…"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <button
          className="rounded bg-blue-600 px-4 text-sm text-white disabled:opacity-50"
          disabled={ask.isPending}
        >
          Ask
        </button>
      </form>
    </section>
  );
}
