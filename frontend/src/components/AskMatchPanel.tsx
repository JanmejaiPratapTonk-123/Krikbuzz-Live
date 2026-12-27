import { FormEvent, useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Bot, Loader2, Mic, MicOff, Send, Volume2, VolumeX } from "lucide-react";
import { api, ApiError } from "../services/api";

interface AskMatchPanelProps {
  matchId: string;
}

interface QaItem {
  id: string;
  question: string;
  answer: string;
  intent: string;
}

const SUGGESTED = [
  "Who is the top scorer?",
  "What is the current run rate?",
  "How many sixes have been hit?",
  "Who has taken the most wickets?",
  "How many runs are needed to win?",
  "What happened in the last over?",
  "Who is currently batting?",
  "How many boundaries have been scored?",
];

interface SpeechRecognitionEventLike {
  results: {
    [index: number]: {
      [index: number]: {
        transcript: string;
      };
    };
  };
}

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  onresult: ((e: SpeechRecognitionEventLike) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

type SpeechRecognitionCtor = new () => SpeechRecognitionLike;

function getSpeechCtor(): SpeechRecognitionCtor | null {
  const win = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor;
    webkitSpeechRecognition?: SpeechRecognitionCtor;
  };
  return win.SpeechRecognition || win.webkitSpeechRecognition || null;
}

export function AskMatchPanel({ matchId }: AskMatchPanelProps) {
  const [question, setQuestion] = useState("");
  const [history, setHistory] = useState<QaItem[]>([]);
  const [listening, setListening] = useState(false);
  const [speakAnswers, setSpeakAnswers] = useState(false);
  const [voiceNote, setVoiceNote] = useState<string | null>(null);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);

  const speechAvailable = typeof window !== "undefined" && Boolean(getSpeechCtor());
  const ttsAvailable = typeof window !== "undefined" && "speechSynthesis" in window;

  const askMutation = useMutation({
    mutationFn: (q: string) => api.askMatch(matchId, q),
    onSuccess: (res, q) => {
      const item: QaItem = {
        id: `${Date.now()}`,
        question: q,
        answer: res.answer,
        intent: res.intent,
      };
      setHistory((prev) => [...prev, item]);
      setQuestion("");
      if (speakAnswers && ttsAvailable) {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(res.answer);
        utter.rate = 1.02;
        window.speechSynthesis.speak(utter);
      }
    },
    onError: (err, q) => {
      const msg =
        err instanceof ApiError ? err.message : "Could not get an answer right now.";
      setHistory((prev) => [
        ...prev,
        { id: `${Date.now()}`, question: q, answer: msg, intent: "error" },
      ]);
    },
  });

  const submitQuestion = (q: string) => {
    const trimmed = q.trim();
    if (trimmed.length < 2 || askMutation.isPending) return;
    askMutation.mutate(trimmed);
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    submitQuestion(question);
  };

  const handleToggleVoice = () => {
    if (listening && recognitionRef.current) {
      recognitionRef.current.stop();
      setListening(false);
      return;
    }
    const Ctor = getSpeechCtor();
    if (!Ctor) {
      setVoiceNote("Voice recognition is not supported in this browser; please type your question.");
      return;
    }
    setVoiceNote(null);
    const rec = new Ctor();
    rec.lang = "en-IN";
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    rec.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      if (transcript.trim()) {
        setQuestion(transcript);
        submitQuestion(transcript);
      }
    };
    rec.onerror = () => {
      setVoiceNote("Voice input could not be captured; please try again or type.");
      setListening(false);
    };
    rec.onend = () => setListening(false);
    recognitionRef.current = rec;
    setListening(true);
    rec.start();
  };

  return (
    <div className="flex h-[520px] flex-col rounded-xl border border-slate-200 bg-white dark:border-navy-700/80 dark:bg-navy-900">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3 dark:border-navy-800">
        <div className="flex items-center gap-2">
          <Bot className="h-4 w-4 text-electric-500" />
          <h3 className="text-sm font-bold">Ask the Match (Grounded AI)</h3>
        </div>
        {ttsAvailable && (
          <button
            type="button"
            onClick={() => {
              if (speakAnswers) window.speechSynthesis.cancel();
              setSpeakAnswers((v) => !v);
            }}
            aria-label={speakAnswers ? "Mute spoken answers" : "Speak AI answers aloud"}
            className={`inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-semibold ${
              speakAnswers
                ? "bg-emerald-500/15 text-emerald-400"
                : "text-slate-400 hover:bg-slate-100 dark:hover:bg-navy-800"
            }`}
          >
            {speakAnswers ? <Volume2 className="h-3.5 w-3.5" /> : <VolumeX className="h-3.5 w-3.5" />}
            <span>Voice Reply</span>
          </button>
        )}
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto p-4">
        <div className="flex flex-wrap gap-1.5">
          {SUGGESTED.slice(0, 6).map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => submitQuestion(q)}
              className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-[11px] font-medium text-slate-700 transition-colors hover:border-electric-500 hover:text-electric-500 dark:border-navy-700 dark:bg-navy-850 dark:text-slate-300"
            >
              {q}
            </button>
          ))}
        </div>

        {history.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-400 dark:border-navy-800">
            Ask any verified match-data question — scores, top batter, bowler wickets, run rate,
            sixes, or the last over. Answers are computed strictly from stored match records.
          </div>
        ) : (
          <div className="space-y-3">
            {history.map((item) => (
              <div key={item.id} className="space-y-1.5">
                <div className="ml-8 rounded-xl bg-electric-500/15 px-3.5 py-2 text-xs font-medium text-slate-800 dark:text-slate-100">
                  {item.question}
                </div>
                <div className="mr-6 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs leading-relaxed dark:border-navy-700 dark:bg-navy-850 sm:text-sm">
                  {item.answer}
                </div>
              </div>
            ))}
          </div>
        )}

        {askMutation.isPending && (
          <div className="inline-flex items-center gap-2 rounded-xl bg-slate-100 px-3 py-2 text-xs text-slate-500 dark:bg-navy-850">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-electric-500" />
            Checking verified match records...
          </div>
        )}
      </div>

      <div className="border-t border-slate-200 p-3 dark:border-navy-800">
        {voiceNote && (
          <p className="mb-2 text-[11px] text-amber-400">{voiceNote}</p>
        )}
        <form onSubmit={handleSubmit} className="flex items-center gap-2">
          {speechAvailable && (
            <button
              type="button"
              onClick={handleToggleVoice}
              aria-label={listening ? "Stop voice input" : "Ask using voice"}
              title={listening ? "Listening..." : "Ask by voice"}
              className={`rounded-xl border p-2 transition-colors ${
                listening
                  ? "border-rose-500 bg-rose-500/15 text-rose-400 animate-pulse"
                  : "border-slate-200 text-slate-500 hover:bg-slate-100 dark:border-navy-700 dark:text-slate-300 dark:hover:bg-navy-800"
              }`}
            >
              {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
            </button>
          )}
          <input
            type="text"
            value={question}
            maxLength={300}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder={listening ? "Listening..." : "Ask about scores, batters, wickets..."}
            aria-label="Ask a question about the match"
            className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-sm outline-none focus:border-electric-500 dark:border-navy-700 dark:bg-navy-950"
          />
          <button
            type="submit"
            disabled={askMutation.isPending || question.trim().length < 2}
            aria-label="Submit question"
            className="inline-flex items-center gap-1.5 rounded-xl bg-electric-500 px-3.5 py-2 text-sm font-semibold text-white hover:bg-electric-400 disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
          </button>
        </form>
      </div>
    </div>
  );
}
