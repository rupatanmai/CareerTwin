import React, { useCallback, useEffect, useRef, useState } from "react";
import { Send, Bot, User, Sparkles, Database } from "lucide-react";
import { apiClient } from "../api/client.js";
import LoadingSpinner from "../components/LoadingSpinner.jsx";

const QUICK_PROMPTS = [
  "What should I study next based on my current progress?",
  "Explain Python dictionaries and .get() with a simple example",
  "How do I prepare for Full Stack Developer interviews?",
  "How do Flask Blueprints and Gunicorn work together?",
];

export default function CompanionPage({ studentId = 1, activeStudent }) {
  const [messages, setMessages] = useState([]);
  const [aiStatus, setAiStatus] = useState(null);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [lastMeta, setLastMeta] = useState(null);
  const bottomRef = useRef(null);

  const loadCompanion = useCallback(async () => {
    try {
      setLoading(true);
      setError("");
      const [statusData, historyData] = await Promise.all([
        apiClient.getCompanionStatus(),
        apiClient.getCompanionHistory(studentId),
      ]);
      setAiStatus(statusData);
      setMessages(historyData.messages || []);
    } catch (err) {
      setError(err.message || "Unable to load AI Learning Companion.");
    } finally {
      setLoading(false);
    }
  }, [studentId]);

  useEffect(() => {
    loadCompanion();
  }, [loadCompanion]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  async function handleSend(textToSend) {
    const content = (textToSend ?? input).trim();
    if (!content || sending) return;

    setError("");
    setInput("");
    const optimisticUser = {
      id: `temp-${Date.now()}`,
      role: "user",
      message: content,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUser]);

    try {
      setSending(true);
      const res = await apiClient.sendCompanionMessage(studentId, content);
      setLastMeta({
        method: res.generation_method,
        refs: res.faiss_references || [],
        chromaCount: res.chroma_memories_used || 0,
      });
      await loadCompanionDataSilent();
    } catch (err) {
      setError(err.message || "Failed to get response from AI Companion.");
    } finally {
      setSending(false);
    }
  }

  async function loadCompanionDataSilent() {
    const historyData = await apiClient.getCompanionHistory(studentId);
    setMessages(historyData.messages || []);
  }

  if (loading) {
    return <LoadingSpinner label="Loading AI Learning Companion..." />;
  }

  return (
    <div className="space-y-5 max-w-5xl">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white">
            AI Learning Companion
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Personalized tutor for{" "}
            <span className="text-indigo-300 font-medium">
              {activeStudent?.name || "Student"}
            </span>{" "}
            using Groq AI, Hugging Face embeddings, FAISS & ChromaDB memory.
          </p>
        </div>

        {aiStatus && (
          <div className="flex flex-wrap gap-2 text-[11px]">
            <span
              className={`rounded-full border px-2.5 py-1 ${
                aiStatus.groq_configured
                  ? "border-emerald-800 bg-emerald-950/40 text-emerald-300"
                  : "border-amber-800 bg-amber-950/40 text-amber-300"
              }`}
            >
              Groq: {aiStatus.groq_configured ? aiStatus.groq_model : "Fallback"}
            </span>
            <span className="rounded-full border border-indigo-800 bg-indigo-950/40 px-2.5 py-1 text-indigo-300">
              FAISS + ChromaDB + HF
            </span>
          </div>
        )}
      </div>

      {error && (
        <div className="rounded-lg border border-red-800 bg-red-950/40 p-3 text-sm text-red-300">
          {error}
        </div>
      )}

      {/* Quick Prompts */}
      <div className="flex flex-wrap gap-2">
        {QUICK_PROMPTS.map((prompt, idx) => (
          <button
            key={idx}
            type="button"
            disabled={sending}
            onClick={() => handleSend(prompt)}
            className="inline-flex items-center gap-1.5 rounded-full border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-300 hover:border-indigo-500 hover:text-white disabled:opacity-50"
          >
            <Sparkles className="w-3 h-3 text-indigo-400" />
            {prompt}
          </button>
        ))}
      </div>

      {/* Chat History Window */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 flex flex-col h-[28rem]">
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center text-slate-400 space-y-2">
              <Bot className="w-10 h-10 text-indigo-400" />
              <p className="text-sm font-medium text-slate-200">
                Ask me anything about your coding assessments, weak topics, or{" "}
                {activeStudent?.target_role || "career"} roadmap!
              </p>
              <p className="text-xs text-slate-500 max-w-md">
                Your conversation is grounded in your real SQLite progress and
                saved across sessions.
              </p>
            </div>
          ) : (
            messages.map((msg) => {
              const isUser = msg.role === "user";
              return (
                <div
                  key={msg.id}
                  className={`flex gap-3 ${isUser ? "justify-end" : "justify-start"}`}
                >
                  {!isUser && (
                    <div className="h-8 w-8 shrink-0 rounded-lg bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center text-indigo-300">
                      <Bot className="w-4 h-4" />
                    </div>
                  )}
                  <div
                    className={`max-w-[80%] rounded-xl px-4 py-3 text-sm whitespace-pre-wrap leading-relaxed ${
                      isUser
                        ? "bg-indigo-600 text-white"
                        : "bg-slate-950 border border-slate-800 text-slate-200"
                    }`}
                  >
                    {msg.message}
                  </div>
                  {isUser && (
                    <div className="h-8 w-8 shrink-0 rounded-lg bg-slate-800 flex items-center justify-center text-slate-300">
                      <User className="w-4 h-4" />
                    </div>
                  )}
                </div>
              );
            })
          )}

          {sending && (
            <div className="flex gap-3 items-center text-xs text-indigo-300">
              <div className="h-4 w-4 animate-spin rounded-full border-2 border-indigo-400 border-t-transparent" />
              <span>CareerTwin AI Companion is thinking...</span>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Input Form */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="border-t border-slate-800 p-3 flex gap-3 bg-slate-950/60 rounded-b-xl"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a programming, study, or career question..."
            className="flex-1 rounded-lg border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm text-white outline-none focus:border-indigo-500"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
          >
            <Send className="w-4 h-4" />
            Send
          </button>
        </form>
      </div>

      {lastMeta && (
        <div className="rounded-lg border border-slate-800 bg-slate-900/50 px-4 py-2.5 text-xs text-slate-400 flex flex-wrap items-center gap-3">
          <span className="inline-flex items-center gap-1 text-indigo-300">
            <Database className="w-3.5 h-3.5" />
            Mode: {lastMeta.method}
          </span>
          {lastMeta.refs?.length > 0 && (
            <span>
              FAISS References: {lastMeta.refs.map((r) => r.title).join(", ")}
            </span>
          )}
          <span>ChromaDB memories retrieved: {lastMeta.chromaCount}</span>
        </div>
      )}
    </div>
  );
}
