import { useEffect, useState } from "react";
import type { Badge, Level } from "../api";
import { confettiBurst, levelUpShow } from "./effects";

type Toast = { id: number; emoji: string; title: string; text: string };

let nextId = 1;

export function toast(t: Omit<Toast, "id">) {
  window.dispatchEvent(new CustomEvent("skycode:toast", { detail: t }));
}

export function celebrateBadges(badges?: Badge[]) {
  badges?.forEach((b) => toast({ emoji: b.emoji, title: `Badge earned: ${b.name}`, text: b.desc }));
}

export function celebrateLevel(level: Level) {
  toast({ emoji: level.emoji || "🌪️", title: `Level up! ${level.id}`, text: level.name });
  levelUpShow(level.id);
}

export function burst(scale = 1) {
  confettiBurst(scale);
}

export default function Toaster() {
  const [toasts, setToasts] = useState<Toast[]>([]);
  useEffect(() => {
    const onToast = (e: Event) => {
      const t = { ...(e as CustomEvent).detail, id: nextId++ } as Toast;
      setToasts((ts) => [...ts, t]);
      setTimeout(() => setToasts((ts) => ts.filter((x) => x.id !== t.id)), 4500);
    };
    window.addEventListener("skycode:toast", onToast);
    return () => window.removeEventListener("skycode:toast", onToast);
  }, []);
  return (
    <div className="toaster" aria-live="polite">
      {toasts.map((t) => (
        <div key={t.id} className="toast">
          <span className="toast__emoji" aria-hidden>
            {t.emoji}
          </span>
          <div>
            <div className="toast__title">{t.title}</div>
            <div className="toast__text">{t.text}</div>
          </div>
        </div>
      ))}
    </div>
  );
}
