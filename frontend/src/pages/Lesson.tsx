import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, store, type CardProgress, type CheckResult, type Lesson } from "../api";
import { ConceptRunner, DownloadButton, Exercise, Predict } from "../components/LessonCards";
import Markdown from "../components/Markdown";
import { burst, celebrateBadges, celebrateLevel } from "../components/Toaster";
import { GuideModal } from "./Guide";

const GRADED = new Set(["predict", "fix", "write", "challenge", "project"]);
const EXERCISE = new Set(["fix", "write", "challenge", "project"]);
const TYPE_LABEL: Record<string, string> = {
  hook: "Forecast",
  project: "Project",
  concept: "Learn",
  predict: "Predict",
  fix: "Fix the bug",
  write: "Write it",
  challenge: "Bonus challenge",
};

function resumeIndex(lesson: Lesson): number {
  if (lesson.state === "done") return 0;
  const firstOpen = lesson.cards.findIndex(
    (c) => GRADED.has(c.type) && c.type !== "challenge" && !lesson.progress[c.id]?.passed,
  );
  if (firstOpen <= 0) return 0;
  // Step back over the hook/concept cards that lead into it.
  let i = firstOpen;
  while (i > 0 && !GRADED.has(lesson.cards[i - 1].type)) i--;
  return i;
}

export default function LessonPage() {
  const { pid: pidStr, lid = "" } = useParams();
  const pid = Number(pidStr);
  const nav = useNavigate();
  const [lesson, setLesson] = useState<Lesson | null>(null);
  const [idx, setIdx] = useState(0);
  const [maxSeen, setMaxSeen] = useState(0);
  const [finished, setFinished] = useState<{ xp: number } | null>(null);
  const [sessionXp, setSessionXp] = useState(0);
  const [error, setError] = useState("");
  const [guideOpen, setGuideOpen] = useState(false);

  const load = useCallback(
    (resume = false) =>
      api
        .lesson(pid, lid)
        .then((l) => {
          setLesson(l);
          if (resume) {
            const r = resumeIndex(l);
            setIdx(r);
            setMaxSeen(r);
          }
        })
        .catch((e) => setError(String(e.message))),
    [pid, lid],
  );

  useEffect(() => setMaxSeen((m) => Math.max(m, idx)), [idx]);

  useEffect(() => {
    setFinished(null);
    setSessionXp(0);
    load(true);
  }, [load]);

  const onProgress = (cardId: string, patch: Partial<CardProgress>, check?: CheckResult) => {
    setLesson((l) => {
      if (!l) return l;
      const prev = l.progress[cardId] || {
        passed: false, attempts: 0, hints: [], solution: null, last_code: null, explain: null, answer: null,
      };
      return { ...l, progress: { ...l.progress, [cardId]: { ...prev, ...patch } } };
    });
    if (check) {
      if (check.xp_awarded || check.lesson_bonus) setSessionXp((x) => x + check.xp_awarded + check.lesson_bonus);
      celebrateBadges(check.new_badges);
      if (check.level_up) celebrateLevel(check.level);
      if (check.lesson_complete) setLesson((l) => (l ? { ...l, state: "done" } : l));
    }
  };

  if (error)
    return (
      <div className="page">
        <div className="errbox">{error}</div>
        <Link to={`/p/${pid}`}>Back home</Link>
      </div>
    );
  if (!lesson) return <div className="page center"><span className="spinner" /></div>;

  if (lesson.state === "locked")
    return (
      <div className="page center">
        <p>🔒 Finish the earlier lessons first.</p>
        <Link className="btn btn--primary" to={`/p/${pid}`}>Back home</Link>
      </div>
    );

  const card = lesson.cards[idx];
  const prog = lesson.progress[card.id];
  const required = GRADED.has(card.type) && card.type !== "challenge";
  const canAdvance = !required || prog?.passed || lesson.preview;
  const isLast = idx === lesson.cards.length - 1;

  const next = () => {
    if (isLast) {
      if (lesson.preview) {
        nav(`/p/${pid}`);
        return;
      }
      if (lesson.state === "done") {
        burst();
        setFinished({ xp: sessionXp });
      } else {
        const open = lesson.cards.findIndex(
          (c) => GRADED.has(c.type) && c.type !== "challenge" && !lesson.progress[c.id]?.passed,
        );
        if (open >= 0) setIdx(open);
      }
      return;
    }
    setIdx(idx + 1);
    window.scrollTo({ top: 0 });
  };

  if (finished) {
    return (
      <div className="page finish">
        <div className="finish__emoji">{lesson.kind === "capstone" ? "🏆" : isProjectLesson(lesson) ? "🛠️" : "🌪️"}</div>
        <h1>{lesson.kind === "capstone" ? "Capstone complete!" : isProjectLesson(lesson) ? "Project complete!" : "Lesson complete!"}</h1>
        <p className="muted">{lesson.title}</p>
        {finished.xp > 0 && <div className="finish__xp">+{finished.xp} XP</div>}
        <div className="col">
          {lesson.exportable && <DownloadButton pid={pid} lid={lesson.id} />}
          {lesson.next_lesson ? (
            <button className="btn btn--primary btn--lg btn--block" onClick={() => nav(`/p/${pid}/lesson/${lesson.next_lesson}`)}>
              Next lesson →
            </button>
          ) : null}
          <Link className="btn btn--ghost btn--block" to={`/p/${pid}`}>
            Back to storm track
          </Link>
        </div>
      </div>
    );
  }

  const isProject = lesson.kind === "project";

  return (
    <div className={`page lesson ${isProject ? "lesson--project" : ""}`}>
      <header className="lesson__bar">
        <Link to={`/p/${pid}`} className="iconbtn" aria-label="Close lesson">
          ✕
        </Link>
        <div className="dots" aria-label={`Card ${idx + 1} of ${lesson.cards.length}`}>
          {lesson.cards.map((c, i) => {
            const p = lesson.progress[c.id];
            const far = furthest(lesson);
            const reachable = lesson.preview || i <= idx || lesson.state === "done" || i <= far;
            // Reading cards are done once passed; graded cards once solved.
            const done = GRADED.has(c.type) ? !!p?.passed : lesson.state === "done" || i < maxSeen || (i === maxSeen && i !== idx);
            const skipped = c.type === "challenge" && !p?.passed && (i < idx || lesson.state === "done");
            return (
              <button
                key={i}
                className={`dot ${i === idx ? "dot--on" : ""} ${done ? "dot--done" : ""} ${skipped ? "dot--skipped" : ""} ${c.type === "challenge" ? "dot--bonus" : ""}`}
                onClick={() => reachable && setIdx(i)}
                disabled={!reachable}
                aria-label={`Card ${i + 1}`}
              />
            );
          })}
        </div>
        <button className="iconbtn" onClick={() => setGuideOpen(true)} aria-label="Open the Field Guide" title="Field Guide">
          📖
        </button>
        {lesson.preview ? (
          <Link className="btn btn--ghost btn--sm" to={`/admin/lessons/${lid}`}>✏️ Edit</Link>
        ) : (
          <span className="chip">+{sessionXp} XP</span>
        )}
      </header>
      {guideOpen && <GuideModal pid={pid} onClose={() => setGuideOpen(false)} />}

      <main className="lesson__card" key={`${lid}-${idx}`}>
        <div className={`kind kind--${card.type}`}>
          {card.milestone ? `Milestone ${card.milestone}` : TYPE_LABEL[card.type]}
          {card.xp ? <span className="kind__xp">{card.xp} XP</span> : null}
        </div>
        {card.type === "hook" && card.emoji && <div className="hook__emoji">{card.emoji}</div>}
        {idx === 0 && lesson.skip_to && !lesson.preview && (
          <div className="notice">
            <span>This lesson is optional.</span>
            <Link className="btn btn--ghost btn--sm" to={`/p/${pid}/lesson/${lesson.skip_to}`}>Skip it</Link>
          </div>
        )}
        {card.title && <h1 className="card__title">{card.title}</h1>}
        <Markdown text={card.body} />

        {card.type === "concept" && card.code && <ConceptRunner pid={pid} code={card.code} />}
        {card.type === "predict" && <Predict pid={pid} lid={lid} card={card} prog={prog} preview={lesson.preview} onProgress={onProgress} />}
        {EXERCISE.has(card.type) && (
          <Exercise pid={pid} lid={lid} card={card} prog={prog} preview={lesson.preview} onProgress={onProgress} carry={carryCode(lesson, idx, pid, lid)} />
        )}
        {card.download && <DownloadButton pid={pid} lid={card.download} />}
      </main>

      <footer className="lesson__foot">
        <button className="btn btn--ghost" onClick={() => setIdx(Math.max(0, idx - 1))} disabled={idx === 0}>
          ← Back
        </button>
        <button className="btn btn--primary" onClick={next} disabled={!canAdvance}>
          {isLast
            ? lesson.state === "done"
              ? "Finish 🎉"
              : "Finish"
            : card.type === "challenge" && !prog?.passed
              ? "Skip →"
              : canAdvance
                ? "Next →"
                : "Solve it to continue"}
        </button>
      </footer>
    </div>
  );
}

function isProjectLesson(lesson: Lesson) {
  return lesson.kind === "project" || lesson.kind === "capstone";
}

/** The latest code from the previous exercise card, for a milestone that continues the same program. */
function carryCode(lesson: Lesson, idx: number, pid: number, lid: string): string | undefined {
  if (!lesson.cards[idx].continues) return undefined;
  for (let i = idx - 1; i >= 0; i--) {
    const c = lesson.cards[i];
    if (!EXERCISE.has(c.type) || c.type === "challenge") continue;
    return store.get(`skycode:draft:${pid}:${lid}:${c.id}`) ?? lesson.progress[c.id]?.last_code ?? undefined;
  }
  return undefined;
}

/** The last card that can be opened: the first unfinished required one. */
function furthest(lesson: Lesson) {
  const open = lesson.cards.findIndex(
    (c) => GRADED.has(c.type) && c.type !== "challenge" && !lesson.progress[c.id]?.passed,
  );
  return open === -1 ? lesson.cards.length - 1 : open;
}
