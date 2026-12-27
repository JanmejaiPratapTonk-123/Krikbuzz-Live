import { useEffect, useState } from "react";
import {
  Bell,
  BellOff,
  Download,
  LogIn,
  LogOut,
  Moon,
  Radio,
  RefreshCw,
  Shield,
  Sun,
  WifiOff,
  Zap,
} from "lucide-react";
import { api } from "../services/api";
import { useAuthStore } from "../stores/useAuthStore";
import { useMatchStore } from "../stores/useMatchStore";
import { useThemeStore } from "../stores/useThemeStore";

interface HeaderProps {
  onOpenAuth: () => void;
  matchId: string;
}

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

function urlBase64ToUint8Array(base64String: string): Uint8Array {
  const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
  const rawData = window.atob(base64);
  const outputArray = new Uint8Array(rawData.length);
  for (let i = 0; i < rawData.length; ++i) {
    outputArray[i] = rawData.charCodeAt(i);
  }
  return outputArray;
}

export function Header({ onOpenAuth, matchId }: HeaderProps) {
  const { user, logout } = useAuthStore();
  const { theme, toggleTheme } = useThemeStore();
  const connectionState = useMatchStore((s) => s.connectionState);
  const lastUpdatedAt = useMatchStore((s) => s.lastUpdatedAt);

  const [installPrompt, setInstallPrompt] = useState<BeforeInstallPromptEvent | null>(null);
  const [pushSubscribed, setPushSubscribed] = useState(false);
  const [pushSupported, setPushSupported] = useState(false);
  const [pushHint, setPushHint] = useState<string | null>(null);
  const [simulating, setSimulating] = useState(false);

  useEffect(() => {
    const handler = (e: Event) => {
      e.preventDefault();
      setInstallPrompt(e as BeforeInstallPromptEvent);
    };
    window.addEventListener("beforeinstallprompt", handler);

    if ("serviceWorker" in navigator && "PushManager" in window) {
      setPushSupported(true);
      navigator.serviceWorker.ready
        .then((reg) => reg.pushManager.getSubscription())
        .then((sub) => setPushSubscribed(Boolean(sub)))
        .catch(() => {});
    }

    return () => window.removeEventListener("beforeinstallprompt", handler);
  }, []);

  const handleInstallClick = async () => {
    if (!installPrompt) return;
    await installPrompt.prompt();
    await installPrompt.userChoice;
    setInstallPrompt(null);
  };

  const handleTogglePush = async () => {
    if (!pushSupported) return;
    setPushHint(null);
    try {
      const reg = await navigator.serviceWorker.ready;
      const existing = await reg.pushManager.getSubscription();
      if (existing) {
        await api.unsubscribePush(existing.endpoint).catch(() => {});
        await existing.unsubscribe();
        setPushSubscribed(false);
        return;
      }
      const permission = await Notification.requestPermission();
      if (permission !== "granted") {
        setPushHint("Notification permission denied");
        return;
      }
      const vapid = await api.getVapidPublicKey();
      if (!vapid.enabled || !vapid.public_key) {
        setPushHint("Push enabled locally (server VAPID keys optional)");
        return;
      }
      const keyBytes = urlBase64ToUint8Array(vapid.public_key);
      const sub = await reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: keyBytes.buffer as ArrayBuffer,
      });
      const json = sub.toJSON();
      if (json.endpoint && json.keys?.p256dh && json.keys?.auth) {
        await api.subscribePush({
          endpoint: json.endpoint,
          keys: { p256dh: json.keys.p256dh, auth: json.keys.auth },
          match_id: matchId,
          notify_wickets: true,
          notify_innings: true,
        });
        setPushSubscribed(true);
      }
    } catch {
      setPushHint("Unable to configure push alerts");
    }
  };

  const handleAdminSimulate = async () => {
    setSimulating(true);
    try {
      await api.simulateStep(matchId, 1);
    } finally {
      setSimulating(false);
    }
  };

  const badge = (() => {
    if (connectionState === "live") {
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 px-2.5 py-1 text-xs font-semibold text-emerald-500 ring-1 ring-emerald-500/30">
          <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
          LIVE
        </span>
      );
    }
    if (connectionState === "offline") {
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-500/15 px-2.5 py-1 text-xs font-semibold text-amber-400 ring-1 ring-amber-500/30">
          <WifiOff className="h-3.5 w-3.5" />
          OFFLINE
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-blue-500/15 px-2.5 py-1 text-xs font-semibold text-blue-400 ring-1 ring-blue-500/30">
        <RefreshCw className="h-3 w-3 animate-spin" />
        SYNCING
      </span>
    );
  })();

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/90 backdrop-blur-md dark:border-navy-700/80 dark:bg-navy-900/90">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-electric-500 text-white shadow-sm">
            <Zap className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-base font-extrabold tracking-tight sm:text-lg">
                Krikbuzz Live
              </span>
              {badge}
            </div>
            <p className="hidden text-[11px] text-slate-500 dark:text-slate-400 sm:block">
              Real-Time AI Cricket Match Centre
              {lastUpdatedAt && (
                <> · Updated {new Date(lastUpdatedAt).toLocaleTimeString()}</>
              )}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {installPrompt && (
            <button
              type="button"
              onClick={handleInstallClick}
              className="inline-flex items-center gap-1.5 rounded-lg border border-electric-500/40 bg-electric-500/10 px-2.5 py-1.5 text-xs font-semibold text-electric-500 hover:bg-electric-500/20"
              aria-label="Install Krikbuzz Live App"
            >
              <Download className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Install</span>
            </button>
          )}

          {pushSupported && (
            <button
              type="button"
              onClick={handleTogglePush}
              title={pushHint || (pushSubscribed ? "Disable wicket alerts" : "Enable wicket alerts")}
              aria-label={pushSubscribed ? "Disable wicket notifications" : "Enable wicket notifications"}
              className={`rounded-lg border p-2 text-xs transition-colors ${
                pushSubscribed
                  ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-400"
                  : "border-slate-200 text-slate-600 hover:bg-slate-100 dark:border-navy-700 dark:text-slate-300 dark:hover:bg-navy-800"
              }`}
            >
              {pushSubscribed ? <Bell className="h-4 w-4" /> : <BellOff className="h-4 w-4" />}
            </button>
          )}

          <button
            type="button"
            onClick={toggleTheme}
            aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
            className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 dark:border-navy-700 dark:text-slate-300 dark:hover:bg-navy-800"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>

          {user?.role === "admin" && (
            <button
              type="button"
              onClick={handleAdminSimulate}
              disabled={simulating}
              className="hidden items-center gap-1 rounded-lg bg-amber-500/15 px-2.5 py-1.5 text-xs font-semibold text-amber-500 ring-1 ring-amber-500/30 hover:bg-amber-500/25 disabled:opacity-50 sm:inline-flex"
            >
              <Radio className="h-3.5 w-3.5" />
              {simulating ? "Bowling..." : "Bowl +1"}
            </button>
          )}

          {user ? (
            <div className="flex items-center gap-2">
              <div className="hidden items-center gap-1.5 rounded-lg bg-slate-100 px-2.5 py-1.5 text-xs font-medium dark:bg-navy-800 sm:flex">
                {user.role === "admin" && <Shield className="h-3.5 w-3.5 text-amber-400" />}
                <span className="max-w-[110px] truncate">{user.name}</span>
              </div>
              <button
                type="button"
                onClick={logout}
                aria-label="Sign out"
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-navy-700 dark:text-slate-200 dark:hover:bg-navy-800"
              >
                <LogOut className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Logout</span>
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={onOpenAuth}
              className="inline-flex items-center gap-1.5 rounded-lg bg-electric-500 px-3 py-1.5 text-xs font-semibold text-white hover:bg-electric-400"
            >
              <LogIn className="h-3.5 w-3.5" />
              Sign In
            </button>
          )}
        </div>
      </div>
      {pushHint && (
        <div className="border-t border-slate-200 bg-slate-50 px-4 py-1 text-center text-xs text-slate-600 dark:border-navy-800 dark:bg-navy-950 dark:text-slate-400">
          {pushHint}
        </div>
      )}
    </header>
  );
}
