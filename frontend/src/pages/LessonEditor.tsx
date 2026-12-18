import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type LessonPreview, type LessonSource } from "../api";
import CodeEditor from "../components/CodeEditor";
import Markdown from "../components/Markdown";
import { AdminOnly } from "./Admin";

const PREVIEW_DELAY_MS = 600;

function Preview({ lesson }: { lesson: LessonPreview }) {
  return (
    <>
      <div>
        <h2>{lesson.title}</h2>
        <p className="muted small">{lesson.summary}</p>
      </div>
      {lesson.cards.map((c) => (
        <section key={c.id} className="card">
          <div className={`kind kind--${c.type}`}>{c.id} · {c.type}</div>
          <h3>{c.emoji} {c.title}</h3>
          <Markdown text={c.body} />
          {(c.code ?? c.starter) && <pre><code>{c.code ?? c.starter}</code></pre>}
          {c.choices && <ol type="A">{c.choices.map((choice, i) => <li key={i}>{choice}</li>)}</ol>}
          {c.tests.length > 0 && <ul className="small">{c.tests.map((t, i) => <li key={i}>{t}</li>)}</ul>}
        </section>
      ))}
    </>
  );
}

function Editor({ lid }: { lid: string }) {
  const nav = useNavigate();
  const [saved, setSaved] = useState<LessonSource | null>(null);
  const [text, setText] = useState("");
  const [preview, setPreview] = useState<LessonPreview | null>(null);
  const [problems, setProblems] = useState<string[]>([]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState<"" | "check" | "publish">("");
  const [showOriginal, setShowOriginal] = useState(false);
  const dirty = !!saved && text !== saved.source;

  const load = () =>
    api.admin.lesson(lid).then((l) => {
      setSaved(l);
      setText(l.source);
    }).catch((e) => setMessage(e.message));
  useEffect(() => {
    load();
  }, [lid]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!text) return;
    let stale = false;
    const timer = setTimeout(async () => {
      const result = await api.admin.checkLesson(lid, text, false).catch(() => null);
      if (stale || !result) return;
      setProblems(result.problems);
      if (result.preview) setPreview(result.preview);
    }, PREVIEW_DELAY_MS);
    return () => {
      stale = true;
      clearTimeout(timer);
    };
  }, [lid, text]);

  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  if (!saved) return <div className="page center">{message || <span className="spinner" />}</div>;

  const submit = async (kind: "check" | "publish") => {
    setBusy(kind);
    setMessage("");
    try {
      const result = await (kind === "check" ? api.admin.checkLesson(lid, text, true) : api.admin.publishLesson(lid, text));
      setProblems(result.problems);
      if (!result.ok) return setMessage(kind === "publish" ? "Not published. Fix these first:" : "Found some problems:");
      setMessage(kind === "publish" ? "Published. Learners see this version now." : "Everything passes.");
      if (kind === "publish") setSaved(await api.admin.lesson(lid));
    } catch (e) {
      setMessage((e as Error).message);
    } finally {
      setBusy("");
    }
  };
  const reset = async () => {
    if (!window.confirm("Remove your changes and go back to the original lesson?")) return;
    await api.admin.resetLesson(lid);
    await load();
    setMessage("Back to the original.");
  };
  const tryIt = async () => nav(`/p/${(await api.admin.preview()).id}/lesson/${lid}`);
  const leave = (e: React.MouseEvent) => {
    if (dirty && !window.confirm("You have unpublished changes. Leave anyway?")) e.preventDefault();
  };

  return (
    <div className="page admin admin--wide">
      <header className="topbar">
        <Link to="/admin/lessons" className="iconbtn" aria-label="All lessons" onClick={leave}>←</Link>
        <h1 className="topbar__title">{preview?.title ?? lid}</h1>
        <span className="chip chip--dim">{dirty ? "unpublished changes" : saved.edited_at ? "edited" : "original"}</span>
      </header>
      {saved.original_changed && (
        <div className="notice">The original lesson has been updated since you edited it. Compare it with yours, or reset to use it.</div>
      )}
      <div className="row row--wrap">
        <button className="btn btn--run btn--sm" onClick={() => submit("check")} disabled={!!busy}>{busy === "check" ? "Running…" : "▶ Run all checks"}</button>
        <button className="btn btn--primary btn--sm" onClick={() => submit("publish")} disabled={!!busy || !dirty}>
          {busy === "publish" ? "Checking…" : "Publish"}
        </button>
        <button className="btn btn--ghost btn--sm" onClick={tryIt} disabled={dirty} title={dirty ? "Publish first" : ""}>Try it as a learner</button>
        <span className="spacer" />
        {dirty && <button className="btn btn--ghost btn--sm" onClick={() => setText(saved.source)}>Undo changes</button>}
        {saved.edited_at && (
          <>
            <button className="btn btn--ghost btn--sm" onClick={() => setShowOriginal(!showOriginal)}>{showOriginal ? "Show preview" : "Show original"}</button>
            <button className="btn btn--ghost btn--sm danger" onClick={reset}>Reset to original</button>
          </>
        )}
      </div>
      {(message || problems.length > 0) && (
        <div className={problems.length ? "errbox" : "feedback feedback--yes"} role="status">
          {message}
          {problems.length > 0 && <ul className="problems">{problems.map((p, i) => <li key={i}>{p}</li>)}</ul>}
        </div>
      )}
      <div className="edit">
        <div className="edit__pane"><CodeEditor value={text} onChange={setText} language="yaml" /></div>
        <div className="edit__pane">
          {showOriginal ? (
            <CodeEditor key="original" value={saved.original} readOnly language="yaml" />
          ) : (
            <div className="edit__preview">{preview && <Preview lesson={preview} />}</div>
          )}
        </div>
      </div>
    </div>
  );
}

export default function LessonEditor() {
  const { lid = "" } = useParams();
  return <AdminOnly><Editor key={lid} lid={lid} /></AdminOnly>;
}
