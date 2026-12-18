import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, type Summary, type Unit, type Warmup } from "../api";
import SkyBackdrop, { skyEmoji, useSky } from "../components/SkyBackdrop";
import { setSound, soundOn } from "../components/effects";
import { useSite } from "../site";

export function LevelMeter({ s }: { s: Summary }) {
  const { level, xp } = s;
  const span = level.next_xp ? level.next_xp - level.xp : 1;
  const pct = level.next_xp ? Math.min(100, ((xp - level.xp) / span) * 100) : 100;
  return (
    <div className="meter">
      <div className="meter__top">
        <span className="meter__lvl">
          {level.emoji} {level.id}
        </span>
        <span className="muted small">{level.name.split("· ")[1]}</span>
        <span className="meter__xp">{xp} XP</span>
      </div>
      <div className="meter__bar" role="progressbar" aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100}>
        <div className="meter__fill" style={{ width: `${pct}%` }} />
      </div>
      <div className="muted small">
        {level.next_xp ? `${level.next_xp - xp} XP to ${level.next_emoji} ${level.next_name}` : "Maximum intensity reached! 🌊"}
      </div>
    </div>
  );
}

function ProgressRing({ pct }: { pct: number }) {
  const r = 7;
  const c = 2 * Math.PI * r;
  return (
    <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden className="ring">
      <circle cx="9" cy="9" r={r} fill="none" stroke="var(--border)" strokeWidth="3" />
      <circle
        cx="9" cy="9" r={r} fill="none" stroke="var(--good)" strokeWidth="3" strokeLinecap="round"
        strokeDasharray={`${(pct / 100) * c} ${c}`} transform="rotate(-90 9 9)"
      />
    </svg>
  );
}

export default function Home() {
  const pid = Number(useParams().pid);
  const [s, setS] = useState<Summary | null>(null);
  const [units, setUnits] = useState<Unit[]>([]);
  const [warm, setWarm] = useState<Warmup | null>(null);
  const [sound, setSoundState] = useState(soundOn());
  const [error, setError] = useState("");
  const sky = useSky();
  const site = useSite();

  useEffect(() => {
    Promise.all([api.summary(pid), api.curriculum(pid)])
      .then(([sum, cur]) => {
        setS(sum);
        setUnits(cur.units);
      })
      .catch((e) => setError(String(e.message)));
    api.warmup(pid).then(setWarm).catch(() => setWarm(null));
  }, [pid]);

  if (error) return <div className="page"><div className="errbox">{error}</div><Link to="/">Back</Link></div>;
  if (!s) return <div className="page center"><span className="spinner" /></div>;

  const next = units.flatMap((u) => u.lessons).find((l) => l.id === s.next_lesson);
  const skipTo = units.flatMap((u) => u.lessons).find((l) => l.id === s.skip_to);
  const hereUnit = units.find((u) => u.lessons.some((l) => l.id === s.next_lesson))?.id;
  const earned = s.badges.filter((b) => b.earned);
  const stormy = s.level.id.startsWith("EF") || s.level.id.startsWith("Cat") || s.level.id === "Perfect Storm";
  const toggleSound = () => {
    setSound(!sound);
    setSoundState(!sound);
  };

  return (
    <div className="page home">
      <SkyBackdrop sky={sky} />
      <header className="topbar">
        <Link to={s.profile.is_preview ? "/admin" : "/"} className="who" title={s.profile.is_preview ? "Back to admin" : "Switch profile"}>
          <span className="who__avatar" style={{ background: s.profile.color }}>
            {s.profile.avatar}
          </span>
          <span className="who__text">
            <span className="who__name">{s.profile.name}</span>
            <span className="who__lvl">
              {s.level.emoji} {s.level.id}
            </span>
          </span>
        </Link>
        <div className="topbar__right">
          <span className="chip chip--progress" title={`${s.lessons_done} of ${s.lessons_total} lessons complete`}>
            <ProgressRing pct={s.progress_pct} /> {s.progress_pct}%
          </span>
          <span className="chip" title="Day streak">
            🔥 {s.streak}
          </span>
          <Link to={`/p/${pid}/playground`} className="btn btn--ghost btn--sm" aria-label="Playground">
            🧪<span className="hide-mobile"> Playground</span>
          </Link>
        </div>
      </header>

      {s.profile.is_preview && (
        <div className="notice">
          <span><strong>Preview.</strong> Every lesson is open, and nothing here shows up in reports.</span>
          <Link className="btn btn--ghost btn--sm" to="/admin/lessons">Back to admin</Link>
        </div>
      )}

      <div className="skybar">
        {sky?.scene ? (
          <span className="chip skybar__now" title={sky.observed_at ? `Observed ${new Date(sky.observed_at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}` : ""}>
            {skyEmoji(sky)}
            {sky.preview ? (
              ` Preview: ${sky.scene}${sky.night ? " at night" : ""}`
            ) : (
              <>
                {` ${site?.station ?? "Sky"} now${sky.temp_f != null ? `: ${sky.temp_f}°F` : ""}`}
                {sky.text ? <span className="hide-mobile">{`· ${sky.text}`}</span> : null}
                {sky.wind_mph ? <span className="hide-mobile">{`· wind ${sky.wind_mph} mph`}</span> : null}
              </>
            )}
          </span>
        ) : (
          <span />
        )}
        <span className="skybar__tools">
          <Link to={`/p/${pid}/guide`} className="btn btn--ghost btn--sm" aria-label="Field Guide">
            📖<span className="hide-mobile"> Field Guide</span>
          </Link>
          <button className="iconbtn iconbtn--sm" onClick={toggleSound} aria-label={sound ? "Turn sound off" : "Turn sound on"} title={sound ? "Thunder sounds on" : "Thunder sounds off"}>
            {sound ? "🔊" : "🔇"}
          </button>
        </span>
      </div>

      <section className="hero card">
        <LevelMeter s={s} />
        {next ? (
          <Link to={`/p/${pid}/lesson/${next.id}`} className="btn btn--primary btn--block btn--lg">
            {s.lessons_done === 0 ? "Start your first lesson" : "Continue"} · {next.title} →
          </Link>
        ) : s.course_complete ? (
          <Link to={`/p/${pid}/certificate`} className="btn btn--primary btn--block btn--lg">
            🎓 You did it! See your certificate →
          </Link>
        ) : (
          <div className="done-note">
            🎉 You've finished every lesson available so far! Try the Playground while new units are on the way.
          </div>
        )}
        {skipTo && (
          <div className="skip small">
            <span className="muted">{next?.title} is optional.</span>{" "}
            <Link to={`/p/${pid}/lesson/${skipTo.id}`}>Skip to {skipTo.title}</Link>
          </div>
        )}
        {warm?.available &&
          (warm.done ? (
            <div className="warm warm--done">☕ Warm-up done for today ✓ <span className="muted small">+{warm.xp} XP</span></div>
          ) : (
            <Link to={`/p/${pid}/warmup`} className="warm">
              <span className="warm__icon">☕</span>
              <span>
                <strong>Daily warm-up</strong>
                <span className="muted small"> · 3 quick questions from earlier lessons, about 1 minute</span>
              </span>
              <span className="warm__go">→</span>
            </Link>
          ))}
        <div className="course">
          <div className="course__top">
            <strong>Course progress</strong>
            <span className="muted small">{s.progress_pct}%</span>
          </div>
          <div className="meter__bar meter__bar--course" role="progressbar" aria-valuenow={s.progress_pct} aria-valuemin={0} aria-valuemax={100}>
            <div className="meter__fill meter__fill--course" style={{ width: `${s.progress_pct}%` }} />
          </div>
          <div className="stats">
            <div className="stat"><strong>{s.lessons_done}/{s.lessons_total}</strong><span>lessons</span></div>
            <div className="stat"><strong>{s.projects_done}/{s.projects_total}</strong><span>projects</span></div>
            <div className="stat"><strong>{s.units_done}/{s.units_total}</strong><span>units</span></div>
            <div className="stat"><strong>{earned.length}/{s.badges.length}</strong><span>badges</span></div>
          </div>
        </div>
      </section>

      <section className="card recap">
        <div className="recap__head">
          <strong>📅 This week</strong>
          <span className="muted small">since Monday</span>
        </div>
        <div className="stats">
          <div className="stat"><strong>{s.week.xp}</strong><span>XP</span></div>
          <div className="stat"><strong>{s.week.lessons}</strong><span>lessons</span></div>
          <div className="stat"><strong>{s.week.cards}</strong><span>exercises</span></div>
          <div className="stat"><strong>{s.week.active_days}/7</strong><span>days</span></div>
        </div>
        <div className="muted small recap__note">
          {s.week.xp === 0
            ? "A new week, a clear sky. One lesson gets the storm going!"
            : s.week.active_days >= 5
              ? `Blocking high! ${s.week.active_days} days of coding this week. 🏔️`
              : s.week.xp >= 100
                ? "Big week. The storm is intensifying! 🌪️"
                : "Building nicely. Keep the streak alive! 🔥"}
          {s.best_streak > 1 && ` Best streak ever: ${s.best_streak} days.`}
        </div>
      </section>

      <section>
        <h2 className="section-title">Your storm track</h2>
        <ol className="track">
          {units.map((u) => {
            const doneCount = u.lessons.filter((l) => l.state === "done").length;
            const required = u.lessons.filter((l) => !l.optional);
            const unitDone = !u.coming_soon && (required.length ? required : u.lessons).every((l) => l.state === "done");
            return (
              <li key={u.id} className={`unit ${u.coming_soon ? "unit--soon" : ""} ${unitDone ? "unit--done" : ""} ${u.id === hereUnit ? "unit--here" : ""}`}>
                {u.id === hereUnit ? (
                  <div className="unit__node unit__node--storm" aria-label={`You are here: ${s.level.id}`}>
                    <span
                      className={`storm ${stormy ? "storm--spin" : "storm--bob"}`}
                      style={{ fontSize: `${22 + s.level.index * 1.6}px` }}
                    >
                      {s.level.emoji}
                    </span>
                    <span className="storm__label">You</span>
                  </div>
                ) : (
                  <div className="unit__node" aria-hidden>
                    {u.emoji}
                  </div>
                )}
                <div className="unit__body">
                  <div className="unit__head">
                    <h3>{u.title}</h3>
                    {u.coming_soon ? (
                      <span className="chip chip--dim">Coming soon</span>
                    ) : (
                      <span className="chip chip--dim">
                        {doneCount}/{u.lessons.length}
                      </span>
                    )}
                  </div>
                  <p className="muted small">{u.blurb}</p>
                  {!u.coming_soon && (
                    <ul className="lessons">
                      {u.lessons.map((l) => (
                        <li key={l.id}>
                          {l.state === "locked" ? (
                            <span className={`lrow lrow--locked lrow--${l.kind === "capstone" ? "project lrow--capstone" : l.kind}`}>
                              <span className="lrow__dot">🔒</span>
                              <span>
                                {l.kind !== "lesson" && <span className="lrow__tag">{l.kind === "capstone" ? "Capstone" : "Project"}</span>}
                                {l.title}
                                {l.optional && <span className="muted small"> · optional</span>}
                              </span>
                            </span>
                          ) : (
                            <Link to={`/p/${pid}/lesson/${l.id}`} className={`lrow lrow--${l.state} lrow--${l.kind === "capstone" ? "project lrow--capstone" : l.kind}`}>
                              <span className="lrow__dot">{l.state === "done" ? "✓" : l.kind === "capstone" ? "🏆" : l.kind === "project" ? "🛠️" : "▶"}</span>
                              <span>
                                {l.kind !== "lesson" && <span className="lrow__tag">{l.kind === "capstone" ? "Capstone" : "Project"}</span>}
                                {l.title}
                                {l.optional && <span className="muted small"> · optional</span>}
                              </span>
                              <span className="muted small lrow__min">{l.minutes >= 60 ? `~${Math.round(l.minutes / 60)} hr` : `${l.minutes} min`}</span>
                            </Link>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </li>
            );
          })}
        </ol>
      </section>

      <section className="card duel">
        <div className="duel__icon" aria-hidden>⚔️</div>
        <div>
          <div className="duel__title">
            <strong>Forecast Duel</strong> <span className="chip chip--dim">Coming soon</span>
          </div>
          <p className="muted small">
            Every morning, you and a partner each call the chance of rain at {site?.station}. The next day, real
            observations decide who was closer, scored with the Brier score you'll learn in Forecast Lab. Can you beat
            the National Weather Service?
          </p>
        </div>
      </section>

      <section>
        <h2 className="section-title">
          Badges <span className="muted small">{earned.length}/{s.badges.length}</span>
        </h2>
        <div className="badges">
          {s.badges.map((b) => (
            <div key={b.id} className={`badge ${b.earned ? "" : "badge--locked"}`} title={b.desc}>
              <div className="badge__emoji">{b.earned ? b.emoji : "❔"}</div>
              <div className="badge__name">{b.name}</div>
              <div className="badge__desc">{b.desc}</div>
            </div>
          ))}
        </div>
      </section>

      <section>
        <h2 className="section-title">Levels</h2>
        <div className="levels">
          {s.levels.map((l) => (
            <div
              key={l.id}
              className={`lvl ${s.xp >= l.xp ? "lvl--on" : ""} ${l.id === s.level.id ? "lvl--current" : ""}`}
              title={l.name}
            >
              <span className="lvl__emoji">{s.xp >= l.xp ? l.emoji : "❔"}</span>
              <strong>{l.id}</strong>
              <span className="small muted">{l.xp} XP</span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
