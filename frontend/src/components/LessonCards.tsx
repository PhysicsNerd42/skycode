import { useMemo, useState } from "react";
import { api, store, type Card, type CardProgress, type CheckResult, type RunResult } from "../api";
import CodeEditor from "./CodeEditor";
import Markdown from "./Markdown";
import Output, { TestList } from "./Output";
import { celebrateBadges } from "./Toaster";
import { passShow } from "./effects";

export function DownloadButton({ pid, lid }: { pid: number; lid: string }) {
  const [msg, setMsg] = useState("");
  const get = async () => {
    setMsg("");
    const res = await fetch(`/api/p/${pid}/export/${lid}`);
    if (!res.ok) {
      let detail = "Couldn't build the download.";
      try {
        detail = (await res.json()).detail ?? detail;
      } catch {
        /* not json */
      }
      setMsg(detail);
      return;
    }
    const url = URL.createObjectURL(await res.blob());
    const a = document.createElement("a");
    a.href = url;
    a.download = `${lid}.zip`;
    const cd = res.headers.get("Content-Disposition") || "";
    const m = cd.match(/filename="([^"]+)"/);
    if (m) a.download = m[1];
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return (
    <div className="download">
      <button className="btn btn--primary btn--block" onClick={get}>
        ⬇️ Download the program (zip)
      </button>
      {msg && <div className="feedback feedback--no">{msg}</div>}
    </div>
  );
}

// ------------------------------------------------------------------ concept
export function ConceptRunner({ pid, code: initial }: { pid: number; code: string }) {
  const [code, setCode] = useState(initial);
  const [result, setResult] = useState<RunResult | null>(null);
  const [running, setRunning] = useState(false);
  const run = async () => {
    setRunning(true);
    try {
      const r = await api.run(pid, code);
      setResult(r);
      celebrateBadges(r.new_badges);
    } finally {
      setRunning(false);
    }
  };
  return (
    <div className="workspace">
      <CodeEditor value={code} onChange={setCode} onRun={run} minLines={2} />
      <div className="row">
        <button className="btn btn--run" onClick={run} disabled={running}>
          ▶ Run
        </button>
        {code !== initial && (
          <button className="btn btn--ghost btn--sm" onClick={() => setCode(initial)}>
            Reset
          </button>
        )}
      </div>
      <Output result={result} running={running} />
    </div>
  );
}

// ------------------------------------------------------------------ predict
export type CardProps = {
  pid: number;
  lid: string;
  card: Card;
  prog?: CardProgress;
  preview: boolean;
  onProgress: (cardId: string, patch: Partial<CardProgress>, check?: CheckResult) => void;
};

export function Predict({ pid, lid, card, prog, onProgress }: CardProps) {
  const [picked, setPicked] = useState<number | null>(prog?.passed ? prog.answer : null);
  const [wrong, setWrong] = useState<Set<number>>(new Set());
  const [msg, setMsg] = useState<string>("");
  const [busy, setBusy] = useState(false);
  const solved = !!prog?.passed;

  const choose = async (i: number) => {
    if (solved || busy || wrong.has(i)) return;
    setBusy(true);
    setPicked(i);
    try {
      const r = await api.check(pid, lid, card.id, { choice: i });
      if (r.correct) {
        onProgress(card.id, { passed: true, explain: r.explain ?? null, answer: r.answer ?? i }, r);
        setMsg("");
      } else {
        setWrong((w) => new Set(w).add(i));
        setMsg(r.message || "Not quite. Try again!");
        onProgress(card.id, { attempts: (prog?.attempts || 0) + 1 }, r);
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="predict">
      {card.code && <CodeEditor value={card.code} readOnly minLines={1} />}
      <div className="choices">
        {card.choices?.map((c, i) => {
          const state = solved && (prog?.answer ?? picked) === i ? "right" : wrong.has(i) ? "wrong" : "";
          return (
            <button
              key={i}
              className={`choice choice--${state || "idle"}`}
              onClick={() => choose(i)}
              disabled={solved || wrong.has(i)}
            >
              <span className="choice__letter">{String.fromCharCode(65 + i)}</span>
              <span className="choice__text">{c}</span>
            </button>
          );
        })}
      </div>
      {msg && !solved && <div className="feedback feedback--no">{msg}</div>}
      {solved && (
        <div className="feedback feedback--yes">
          <strong>Correct!</strong>
          {prog?.explain ? <Markdown text={prog.explain} /> : null}
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ exercises
export function Exercise({ pid, lid, card, prog, preview, onProgress, carry }: CardProps & { carry?: string }) {
  const draftKey = `skycode:draft:${pid}:${lid}:${card.id}`;
  const starter = card.starter ?? "";
  // A continuing milestone adds its starter to the end of the previous milestone's code.
  const fresh = carry ? `${carry.trimEnd()}\n\n\n${starter}` : starter;
  const initial = useMemo(() => store.get(draftKey) ?? prog?.last_code ?? fresh, []); // eslint-disable-line react-hooks/exhaustive-deps
  const [code, setCode] = useState(initial);
  const [result, setResult] = useState<RunResult | null>(null);
  const [running, setRunning] = useState<"" | "run" | "check">("");
  const [hints, setHints] = useState<string[]>(prog?.hints ?? []);
  const [solution, setSolution] = useState<string | null>(prog?.solution ?? null);
  const [justPassed, setJustPassed] = useState<CheckResult | null>(null);
  const passed = !!prog?.passed;

  const edit = (c: string) => {
    setCode(c);
    store.set(draftKey, c);
  };

  const run = async () => {
    setRunning("run");
    try {
      const r = await api.run(pid, code);
      setResult(r);
      celebrateBadges(r.new_badges);
    } finally {
      setRunning("");
    }
  };

  const check = async () => {
    setRunning("check");
    try {
      const r = await api.check(pid, lid, card.id, { code });
      setResult(r.result ?? null);
      if (r.correct) {
        setJustPassed(r);
        onProgress(card.id, { passed: true, last_code: code }, r);
        if (!passed) passShow(0.6);
      } else {
        onProgress(card.id, { attempts: (prog?.attempts || 0) + 1, last_code: code }, r);
      }
    } finally {
      setRunning("");
    }
  };

  const getHint = async () => {
    const r = await api.hint(pid, lid, card.id);
    setHints(r.hints);
    onProgress(card.id, { hints: r.hints });
  };

  const getSolution = async () => {
    if (!preview && !window.confirm("Show the solution? You'll still need to run it, but you won't earn XP for this card.")) return;
    const r = await api.solution(pid, lid, card.id);
    setSolution(r.solution);
    onProgress(card.id, { solution: r.solution });
  };

  const hintsLeft = card.hint_count - hints.length;
  const isProject = card.type === "project";

  return (
    <div className={`workspace ${isProject ? "workspace--project" : ""}`}>
      {isProject && <div className="objectives__title">🎯 Mission objectives</div>}
      {isProject && <TestList names={card.tests} results={result?.tests?.length ? result.tests : undefined} />}
      <CodeEditor value={code} onChange={edit} onRun={check} minLines={isProject ? 22 : 4} />
      <div className="row row--wrap">
        <button className="btn btn--primary" onClick={check} disabled={!!running}>
          {running === "check" ? "Checking…" : "✓ Check"}
        </button>
        <button className="btn btn--run" onClick={run} disabled={!!running}>
          ▶ Run
        </button>
        <span className="spacer" />
        {code !== fresh && (
          <button
            className="btn btn--ghost btn--sm"
            onClick={() => {
              if (window.confirm(carry ? "Start this step over from your previous milestone's code?" : "Start over with the original code?")) {
                edit(fresh);
                setResult(null);
              }
            }}
          >
            Reset
          </button>
        )}
      </div>

      {!isProject && <TestList names={card.tests} results={result?.tests?.length ? result.tests : undefined} />}
      <Output result={result} running={running !== ""} />

      {(passed || justPassed) && (
        <div className="feedback feedback--yes">
          <strong>Nice work! ✓</strong>{" "}
          {justPassed && justPassed.xp_awarded > 0 ? `+${justPassed.xp_awarded} XP` : passed && !justPassed ? "Already solved." : ""}
        </div>
      )}

      {!passed && card.hint_count > 0 && (
        <div className="hints">
          {hints.map((h, i) => (
            <div key={i} className="hint">
              <div className="hint__label">💡 Hint {i + 1}</div>
              <Markdown text={h} />
            </div>
          ))}
          {hintsLeft > 0 ? (
            <button className="btn btn--ghost btn--sm" onClick={getHint}>
              💡 {hints.length ? "Another hint" : "Get a hint"} ({hintsLeft} left)
            </button>
          ) : null}
          {(preview || hintsLeft <= 0) && !solution && (
            <button className="btn btn--ghost btn--sm" onClick={getSolution}>
              👀 Show solution
            </button>
          )}
          {hints.length > 0 && hintsLeft > 0 && <div className="muted small">Each hint lowers the XP for this card a little.</div>}
        </div>
      )}

      {solution && (
        <div className="hint hint--solution">
          <div className="hint__label">Solution</div>
          <CodeEditor value={solution} readOnly minLines={1} />
          <button className="btn btn--ghost btn--sm" onClick={() => edit(solution)}>
            Copy into my editor
          </button>
        </div>
      )}
    </div>
  );
}
