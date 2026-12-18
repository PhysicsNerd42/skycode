import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, type GuideUnit } from "../api";
import Markdown from "../components/Markdown";

/** The Field Guide's contents: searchable, grouped by unit. Used as a page and as a pop-up in lessons. */
export function GuideView({ pid }: { pid: number }) {
  const [units, setUnits] = useState<GuideUnit[] | null>(null);
  const [q, setQ] = useState("");

  useEffect(() => {
    api.guide(pid).then((g) => setUnits(g.units));
  }, [pid]);

  const shown = useMemo(() => {
    if (!units) return [];
    const needle = q.trim().toLowerCase();
    if (!needle) return units;
    return units
      .map((u) => ({
        ...u,
        entries: u.entries.filter((e) => (e.title + " " + e.body + " " + e.lesson_title).toLowerCase().includes(needle)),
        locked: 0,
      }))
      .filter((u) => u.entries.length);
  }, [units, q]);

  if (!units) return <div className="center"><span className="spinner" /></div>;
  const total = units.reduce((n, u) => n + u.entries.length, 0);
  const locked = units.reduce((n, u) => n + u.locked, 0);

  return (
    <div className="guide">
      <input
        className="guide__search no-print"
        type="search"
        placeholder={`Search ${total} entries (try "loop")`}
        value={q}
        onChange={(e) => setQ(e.target.value)}
      />
      {total === 0 && <p className="muted">Finish your first lesson and its tools show up here.</p>}
      {shown.map((u) => (
        <section key={u.id} className="guide__unit">
          {(u.entries.length > 0 || !q) && (
            <h2 className="section-title">
              {u.emoji} {u.title}
            </h2>
          )}
          {u.entries.map((e, i) => (
            <article key={i} className="guide__entry">
              <h3>{e.title}</h3>
              <Markdown text={e.body} />
              <div className="guide__from muted small">from “{e.lesson_title}”</div>
            </article>
          ))}
          {u.locked > 0 && !q && (
            <div className="guide__locked muted small no-print">
              🔒 {u.locked} more {u.locked === 1 ? "entry unlocks" : "entries unlock"} as you finish this unit
            </div>
          )}
        </section>
      ))}
      {q && shown.length === 0 && <p className="muted">Nothing matches “{q}” yet.</p>}
      {!q && locked > 0 && <p className="muted small no-print">{locked} entries still to unlock. Keep going!</p>}
    </div>
  );
}

export function GuideModal({ pid, onClose }: { pid: number; onClose: () => void }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [onClose]);
  return (
    <div className="modal" role="dialog" aria-modal="true" aria-label="Field Guide" onClick={onClose}>
      <div className="modal__panel" onClick={(e) => e.stopPropagation()}>
        <div className="modal__head">
          <h2>📖 Field Guide</h2>
          <button className="iconbtn" onClick={onClose} aria-label="Close">
            ✕
          </button>
        </div>
        <GuideView pid={pid} />
      </div>
    </div>
  );
}

export default function GuidePage() {
  const pid = Number(useParams().pid);
  return (
    <div className="page guide-page">
      <header className="topbar no-print">
        <Link to={`/p/${pid}`} className="iconbtn" aria-label="Back home">
          ←
        </Link>
        <h1 className="topbar__title">📖 Field Guide</h1>
        <button className="btn btn--ghost btn--sm" onClick={() => window.print()}>
          🖨️ Print / PDF
        </button>
      </header>
      <h1 className="print-only">SkyCode Field Guide</h1>
      <p className="muted small no-print">
        Every tool and formula you've learned, in one place. New entries appear as you finish lessons.
      </p>
      <GuideView pid={pid} />
    </div>
  );
}
