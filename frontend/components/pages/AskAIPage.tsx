"use client";

import { useState, useRef, useEffect, useId } from "react";
import {
  Send,
  ShieldCheck,
  AlertCircle,
  Brain,
  Loader2,
  RotateCcw,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import { submitQuery } from "@/lib/api";
import { ConfidenceMeter } from "@/components/ui/ConfidenceMeter";
import { EvidenceCard } from "@/components/ui/EvidenceCard";
import { cn } from "@/lib/utils";
import type { QueryResponse } from "@/lib/api";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  response?: QueryResponse;
  timestamp: Date;
}

const EXAMPLE_QUERIES = [
  "What are the top 3 issues with Havells fans in the last 30 days?",
  "Is the noise complaint trend rising or declining?",
  "Which product has the worst motor performance reviews?",
  "What should we fix first to improve customer satisfaction?",
  "Show me evidence of packaging complaints",
];

export function AskAIPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [sessionId] = useState(() => `session_${Date.now()}`);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const inputId = useId();

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSubmit = async (queryText?: string) => {
    const query = queryText ?? input.trim();
    if (!query || isLoading) return;

    const userMsg: Message = {
      id: `msg_${Date.now()}`,
      role: "user",
      content: query,
      timestamp: new Date(),
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setIsLoading(true);

    try {
      const response = await submitQuery(query, {}, sessionId);
      const assistantMsg: Message = {
        id: `msg_${Date.now() + 1}`,
        role: "assistant",
        content: response.answer,
        response,
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      const errorMsg: Message = {
        id: `msg_${Date.now() + 1}`,
        role: "assistant",
        content: "I encountered an error processing your query. Please try again.",
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setIsLoading(false);
      inputRef.current?.focus();
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="border-b px-6 py-4 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 bg-havells-red rounded-lg flex items-center justify-center">
            <Brain size={16} className="text-white" aria-hidden="true" />
          </div>
          <div>
            <h1 className="font-semibold">Ask AI</h1>
            <p className="text-xs text-muted-foreground">
              Evidence-grounded product intelligence Q&amp;A
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 text-xs text-emerald-600 bg-emerald-50 border border-emerald-200 px-3 py-1.5 rounded-full">
          <ShieldCheck size={12} aria-hidden="true" />
          Hallucination protection active
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-6 py-4 space-y-6">
        {messages.length === 0 ? (
          <EmptyState onExample={handleSubmit} />
        ) : (
          messages.map((msg) => (
            <MessageBubble key={msg.id} message={msg} />
          ))
        )}

        {/* Loading indicator */}
        {isLoading && (
          <div className="flex items-start gap-3" aria-live="polite" aria-label="Processing query">
            <div className="w-8 h-8 bg-havells-red rounded-lg flex items-center justify-center shrink-0 mt-0.5">
              <Loader2 size={14} className="text-white animate-spin" aria-hidden="true" />
            </div>
            <div className="bg-muted rounded-2xl rounded-tl-sm px-4 py-3">
              <p className="text-sm text-muted-foreground">
                Retrieving evidence and grounding answer…
              </p>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input area */}
      <div className="border-t px-6 py-4 shrink-0">
        <div className="flex gap-3 items-end">
          <div className="flex-1">
            <label htmlFor={inputId} className="sr-only">
              Ask a product intelligence question
            </label>
            <textarea
              id={inputId}
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask about product issues, trends, recommendations… (Enter to send)"
              rows={2}
              className="w-full resize-none rounded-xl border bg-card px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-havells-red/40 disabled:opacity-50"
              disabled={isLoading}
            />
          </div>
          <button
            onClick={() => handleSubmit()}
            disabled={!input.trim() || isLoading}
            className="w-10 h-10 rounded-xl bg-havells-red text-white flex items-center justify-center disabled:opacity-40 disabled:cursor-not-allowed hover:bg-red-700 transition-colors shrink-0"
            aria-label="Send query"
          >
            <Send size={16} aria-hidden="true" />
          </button>
          {messages.length > 0 && (
            <button
              onClick={() => setMessages([])}
              className="w-10 h-10 rounded-xl border text-muted-foreground flex items-center justify-center hover:bg-muted transition-colors shrink-0"
              aria-label="Clear conversation"
              title="Clear conversation"
            >
              <RotateCcw size={14} aria-hidden="true" />
            </button>
          )}
        </div>
        <p className="text-xs text-muted-foreground mt-2 text-center">
          Every answer is grounded in real evidence. Unsupported claims are refused.
        </p>
      </div>
    </div>
  );
}

function EmptyState({ onExample }: { onExample: (q: string) => void }) {
  return (
    <div className="flex flex-col items-center justify-center py-12 space-y-6">
      <div className="w-16 h-16 bg-havells-red/10 rounded-2xl flex items-center justify-center">
        <Brain size={32} className="text-havells-red" aria-hidden="true" />
      </div>
      <div className="text-center space-y-2">
        <h2 className="text-lg font-semibold">Product Intelligence Q&amp;A</h2>
        <p className="text-sm text-muted-foreground max-w-md">
          Ask any question about product performance, customer issues, trends, or
          recommendations. Every answer is grounded in real customer review evidence.
        </p>
      </div>
      <div className="space-y-2 w-full max-w-lg">
        <p className="text-xs text-muted-foreground text-center font-medium uppercase tracking-wide">
          Example queries
        </p>
        {EXAMPLE_QUERIES.map((q) => (
          <button
            key={q}
            onClick={() => onExample(q)}
            className="w-full text-left text-sm px-4 py-2.5 rounded-lg border bg-card hover:bg-muted/50 hover:border-havells-red/30 transition-colors"
          >
            {q}
          </button>
        ))}
      </div>
    </div>
  );
}

function MessageBubble({ message }: { message: Message }) {
  const [showEvidence, setShowEvidence] = useState(false);
  const resp = message.response;

  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-2xl bg-havells-dark text-white rounded-2xl rounded-tr-sm px-4 py-3">
          <p className="text-sm">{message.content}</p>
        </div>
      </div>
    );
  }

  // Assistant message
  return (
    <div className="flex items-start gap-3">
      <div className="w-8 h-8 bg-havells-red rounded-lg flex items-center justify-center shrink-0 mt-0.5">
        <Brain size={14} className="text-white" aria-hidden="true" />
      </div>
      <div className="flex-1 max-w-3xl space-y-4">
        {/* Answer bubble */}
        <div
          className={cn(
            "rounded-2xl rounded-tl-sm px-4 py-3",
            resp?.refused
              ? "bg-orange-50 border border-orange-200"
              : "bg-card border"
          )}
        >
          {resp?.refused && (
            <div className="flex items-center gap-2 text-orange-600 text-xs font-medium mb-2">
              <AlertCircle size={12} aria-hidden="true" />
              Refused — Insufficient evidence
            </div>
          )}
          <p className="text-sm leading-relaxed whitespace-pre-wrap">{message.content}</p>
        </div>

        {/* Confidence + stats row */}
        {resp && !resp.refused && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Confidence meter */}
            <div className="rounded-lg border bg-card p-3">
              <ConfidenceMeter
                confidence={resp.confidence}
                label={resp.confidence_label}
                showComponents={Object.keys(resp.confidence_components).length > 0}
                components={resp.confidence_components}
              />
            </div>

            {/* Query metadata */}
            <div className="rounded-lg border bg-card p-3 space-y-2 text-xs text-muted-foreground">
              <div className="flex justify-between">
                <span>Evidence count</span>
                <span className="font-medium text-foreground">{resp.evidence_count} reviews</span>
              </div>
              <div className="flex justify-between">
                <span>Query type</span>
                <span className="font-medium text-foreground">{resp.query_type?.replace("_", " ")}</span>
              </div>
              <div className="flex justify-between">
                <span>Grounding score</span>
                <span className="font-medium text-foreground">{Math.round(resp.grounding_score * 100)}%</span>
              </div>
              {resp.llm_tokens_used && (
                <div className="flex justify-between">
                  <span>Tokens used</span>
                  <span className="font-medium text-foreground">{resp.llm_tokens_used.toLocaleString()}</span>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Evidence toggle */}
        {resp && resp.evidence.length > 0 && (
          <div>
            <button
              onClick={() => setShowEvidence(!showEvidence)}
              className="flex items-center gap-2 text-xs font-medium text-muted-foreground hover:text-foreground transition-colors"
              aria-expanded={showEvidence}
              aria-controls={`evidence-${message.id}`}
            >
              {showEvidence ? (
                <ChevronUp size={14} aria-hidden="true" />
              ) : (
                <ChevronDown size={14} aria-hidden="true" />
              )}
              {showEvidence ? "Hide" : "Show"} {resp.evidence.length} supporting reviews
            </button>

            {showEvidence && (
              <div
                id={`evidence-${message.id}`}
                className="mt-3 space-y-3"
                role="region"
                aria-label="Supporting evidence"
              >
                {resp.evidence.map((ev, i) => (
                  <EvidenceCard key={ev.review_id} evidence={ev} rank={i + 1} />
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
