import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, type Warmup, type WarmupQuestion } from "../api";
import CodeEditor from "../components/CodeEditor";
import Markdown from "../components/Markdown";
import { celebrateBadges, celebrateLevel, toast } from "../components/Toaster";
import { confettiBurst, passShow } from "../components/effects";

function Question({ pid, q, onSolved }: { pid: number; q: WarmupQuestion; onSolved: (q: WarmupQuestion, done: boolean) => void }) {
  const [wrong, setWrong] = useState<Set<number>>(new Set());
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  const choose = async (i: number) => {
    if (q.correct || busy || wrong.has(i)) return;
    setBusy(true);
    try {
      const r = await api.warmupAnswer(pid, q.lesson_id, q.card_id, i);
      if (r.correct) {
        celebrateBadges(r.new_badges);
        if (r.level_up) celebrateLevel(r.level);
        if (r.xp_awarded) toast({ emoji: "☕", title: `+${r.xp_awarded} XP`, text: r.bonus ? `Including a +${r.bonus} warm-up bonus!` : "Nice recall." });
        onSolved({ ...q, correct: true, answer: r.answer, explain: r.explain }, r.done);
      } else {
        setWrong((w) => new Set(w).add(i));
        setMsg(r.message || "Not quite. Try again!");
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="predict">
      <div className="muted small">From “{q.lesson_title}”</div>
      {q.title && <h2 className="card__title">{q.title}</h2>}
      <Markdown text={q.body} />
      {q.code && <CodeEditor value={q.code} readOnly minLines={1} />}
      <div className="choices">
        {q.choices.map((c, i) => {
          const state = q.correct && q.answer === i ? "right" : wrong.has(i) ? "wrong" : "idle";
          return (
            <button key={i} className={`choice choice--${state}`} onClick={() => choose(i)} disabled={q.correct || wrong.has(i)}>
              <span className="choice__letter">{String.fromCharCode(65 + i)}</span>
              <span className="choice__text">{c}</span>
            </button>
          );
        })}
      </div>
      {msg && !q.correct && <div className="feedback feedback--no">{msg}</div>}
      {q.correct && (
        <div className="feedback feedback--yes">
          <strong>Correct!</strong>
          {q.explain ? <Markdown text={q.explain} /> : null}
        </div>
      )}
    </div>
  );
}

export default function WarmupPage() {
  const pid = Number(useParams().pid);
  const [w, setW] = useState<Warmup | null>(null);
  const [idx, setIdx] = useState(0);

  useEffect(() => {
    api.warmup(pid).then((data) => {
      setW(data);
      const open = data.questions.findIndex((q) => !q.correct);
      setIdx(open === -1 ? 0 : open);
    });
  }, [pid]);

  if (!w) return <div className="page center"><span className="spinner" /></div>;

  const onSolved = (q: WarmupQuestion, done: boolean) => {
    setW((cur) => cur && { ...cur, done, questions: cur.questions.map((x) => (x.lesson_id === q.lesson_id && x.card_id === q.card_id ? q : x)) });
    if (done) {
      passShow(1);
      setTimeout(() => confettiBurst(1.2), 400);
    }
  };

  const q = w.questions[idx];
  return (
    <div className="page lesson warmup">
      <header className="lesson__bar">
        <Link to={`/p/${pid}`} className="iconbtn" aria-label="Back home">
          ✕
        </Link>
        <div className="dots">
          {w.questions.map((x, i) => (
            <button key={i} className={`dot ${i === idx ? "dot--on" : ""} ${x.correct ? "dot--done" : ""}`} onClick={() => setIdx(i)} aria-label={`Question ${i + 1}`} />
          ))}
        </div>
        <span className="chip">☕ Warm-up</span>
      </header>
      {!w.available ? (
        <div className="center">
          <p>Finish a few more lessons and the daily warm-up unlocks: 3 quick questions from things you've already learned.</p>
          <Link className="btn btn--primary" to={`/p/${pid}`}>Back home</Link>
        </div>
      ) : (
        <main className="lesson__card" key={idx}>
          <div className="kind kind--predict">Warm-up {idx + 1} of {w.questions.length}</div>
          <Question pid={pid} q={q} onSolved={onSolved} />
        </main>
      )}
      {w.available && (
        <footer className="lesson__foot">
          <button className="btn btn--ghost" onClick={() => setIdx(Math.max(0, idx - 1))} disabled={idx === 0}>
            ← Back
          </button>
          {idx < w.questions.length - 1 ? (
            <button className="btn btn--primary" onClick={() => setIdx(idx + 1)} disabled={!q.correct}>
              {q.correct ? "Next →" : "Answer to continue"}
            </button>
          ) : (
            <Link className={`btn btn--primary ${w.done ? "" : "btn--disabled"}`} to={`/p/${pid}`} onClick={(e) => !w.done && e.preventDefault()}>
              {w.done ? "Done ☕ Back home" : "Answer to finish"}
            </Link>
          )}
        </footer>
      )}
    </div>
  );
}
