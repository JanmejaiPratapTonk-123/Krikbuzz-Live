import { FormEvent, useEffect, useRef, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { AlertTriangle, MessageSquare, Send } from "lucide-react";
import { api, ApiError } from "../services/api";
import { useAuthStore } from "../stores/useAuthStore";
import { useMatchStore } from "../stores/useMatchStore";

interface FanChatPanelProps {
  matchId: string;
  onOpenAuth: () => void;
}

export function FanChatPanel({ matchId, onOpenAuth }: FanChatPanelProps) {
  const user = useAuthStore((s) => s.user);
  const messages = useMatchStore((s) => s.chatMessages);
  const setChatHistory = useMatchStore((s) => s.setChatHistory);
  const appendChatMessage = useMatchStore((s) => s.appendChatMessage);

  const [text, setText] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const listEndRef = useRef<HTMLDivElement | null>(null);

  const historyQuery = useQuery({
    queryKey: ["chat", matchId],
    queryFn: () => api.getChatHistory(matchId),
  });

  useEffect(() => {
    if (historyQuery.data?.messages) {
      setChatHistory(historyQuery.data.messages);
    }
  }, [historyQuery.data, setChatHistory]);

  useEffect(() => {
    listEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length]);

  const sendMutation = useMutation({
    mutationFn: (msgText: string) => api.sendChatMessage(matchId, msgText),
    onSuccess: (msg) => {
      setText("");
      setErrorMsg(null);
      appendChatMessage(msg);
    },
    onError: (err) => {
      if (err instanceof ApiError) {
        if (err.status === 429) {
          setErrorMsg("Slow down! Maximum 5 messages per 10 seconds.");
        } else if (err.status === 422) {
          setErrorMsg(err.message || "Message blocked by AI moderation.");
        } else {
          setErrorMsg(err.message);
        }
      } else {
        setErrorMsg("Failed to send message.");
      }
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = text.trim();
    if (!trimmed) return;
    sendMutation.mutate(trimmed);
  };

  return (
    <div className="flex h-[520px] flex-col rounded-xl border border-slate-200 bg-white dark:border-navy-700/80 dark:bg-navy-900">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3 dark:border-navy-800">
        <div className="flex items-center gap-2">
          <MessageSquare className="h-4 w-4 text-emerald-500" />
          <h3 className="text-sm font-bold">Moderated Fan Chat</h3>
        </div>
        <span className="text-[11px] text-slate-400">AI Shield · Max 5 msgs / 10s</span>
      </div>

      <div className="flex-1 space-y-2.5 overflow-y-auto p-4">
        {messages.length === 0 ? (
          <div className="flex h-full items-center justify-center text-xs text-slate-400">
            No messages yet. Start cheering for your team!
          </div>
        ) : (
          messages.map((m) => {
            const isMine = user?.id === m.user_id;
            return (
              <div
                key={m.id}
                className={`rounded-xl px-3.5 py-2 text-sm ${
                  isMine
                    ? "ml-6 bg-electric-500/15 dark:bg-electric-500/20"
                    : "mr-6 bg-slate-100 dark:bg-navy-850"
                }`}
              >
                <div className="flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400">
                  <span className="font-semibold text-slate-700 dark:text-slate-200">
                    {m.user_name}
                  </span>
                  <span>{new Date(m.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</span>
                </div>
                <p className="mt-0.5 break-words text-xs leading-relaxed text-slate-800 dark:text-slate-100 sm:text-sm">
                  {m.text}
                </p>
              </div>
            );
          })
        )}
        <div ref={listEndRef} />
      </div>

      <div className="border-t border-slate-200 p-3 dark:border-navy-800">
        {errorMsg && (
          <div
            role="alert"
            className="mb-2 flex items-center gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-1.5 text-xs text-rose-400"
          >
            <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
            <span>{errorMsg}</span>
          </div>
        )}

        {!user ? (
          <div className="flex items-center justify-between gap-3 rounded-xl bg-slate-100 px-3.5 py-2.5 text-xs dark:bg-navy-850">
            <span className="text-slate-500 dark:text-slate-400">
              Sign in to join the live fan chat.
            </span>
            <button
              type="button"
              onClick={onOpenAuth}
              className="rounded-lg bg-electric-500 px-3 py-1.5 font-semibold text-white hover:bg-electric-400"
            >
              Sign In
            </button>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="flex items-center gap-2">
            <input
              type="text"
              value={text}
              maxLength={500}
              onChange={(e) => setText(e.target.value)}
              placeholder="Say something about the match..."
              aria-label="Chat message"
              className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-sm outline-none focus:border-electric-500 dark:border-navy-700 dark:bg-navy-950"
            />
            <span className="hidden font-mono text-[11px] text-slate-400 sm:inline">
              {text.length}/500
            </span>
            <button
              type="submit"
              disabled={sendMutation.isPending || !text.trim()}
              aria-label="Send message"
              className="inline-flex items-center gap-1.5 rounded-xl bg-electric-500 px-3.5 py-2 text-sm font-semibold text-white hover:bg-electric-400 disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
