import { useCallback, useEffect, useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { api, type AdminUnit, type AuthStatus, type CardDetail, type LearnerReport, type Overview, type StuckCard } from "../api";
import CodeEditor from "../components/CodeEditor";
import Markdown from "../components/Markdown";
import { levelUpShow, passShow } from "../components/effects";

const TYPE: Record<string, string> = { predict: "Predict", fix: "Fix the bug", write: "Write it", challenge: "Bonus", project: "Project" };
const SCENES = ["clear", "partly", "cloudy", "rain", "snow", "storm", "fog"];
const LEVELS = ["Cloudy", "Supercell", "EF3", "Cat 2", "Perfect Storm"];

function ago(day: string | null) {
  if (!day) return "never";
  const days = Math.round((Date.now() - new Date(`${day}T12:00:00`).getTime()) / 86400000);
  return days <= 0 ? "today" : days === 1 ? "yesterday" : `${days} days ago`;
}

function Spinner() {
  return <div className="center"><span className="spinner" /></div>;
}

/** Shows its children to a signed-in admin, and the setup or sign-in form to anyone else. */
export function AdminOnly({ children }: { children: React.ReactNode }) {
  const [status, setStatus] = useState<AuthStatus | null>(null);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const load = () => api.authStatus().then(setStatus).catch((e) => setError(e.message));
  useEffect(() => {
    load();
  }, []);

  if (!status) return <div className="page">{error ? <div className="errbox">{error}</div> : <Spinner />}</div>;
  if (status.admin) return <>{children}</>;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (status.setup_needed && password !== again) return setError("The two passwords don't match.");
    try {
      await (status.setup_needed ? api.setup(code, password) : api.login(username, password));
      load();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <div className="page">
      <form className="card signin" onSubmit={submit}>
        <h1>{status.setup_needed ? "Set up SkyCode" : "Admin sign-in"}</h1>
        {error && <div className="errbox">{error}</div>}
        {status.setup_needed ? (
          <>
            <p className="muted">Choose the admin password. The one-time setup code is in the server's log: <code>docker compose logs web</code></p>
            <label className="field">
              <span>Setup code</span>
              <input value={code} onChange={(e) => setCode(e.target.value)} autoComplete="off" autoFocus />
            </label>
          </>
        ) : (
          <label className="field">
            <span>Username</span>
            <input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" autoFocus />
          </label>
        )}
        <label className="field">
          <span>Password {status.setup_needed && <span className="muted small">(at least {status.min_password} characters)</span>}</span>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
            autoComplete={status.setup_needed ? "new-password" : "current-password"} minLength={status.setup_needed ? status.min_password : undefined} />
        </label>
        {status.setup_needed && (
          <label className="field">
            <span>Password again</span>
            <input type="password" value={again} onChange={(e) => setAgain(e.target.value)} autoComplete="new-password" />
          </label>
        )}
        <div className="row">
          <Link className="btn btn--ghost" to="/">Back</Link>
          <button className="btn btn--primary" disabled={!password}>{status.setup_needed ? "Finish setup" : "Sign in"}</button>
        </div>
      </form>
    </div>
  );
}

function CardRow({ c, onOpen }: { c: StuckCard; onOpen: () => void }) {
  return (
    <button className="prow" onClick={onOpen}>
      <span className="prow__main">
        <strong>{c.card_title || "(untitled card)"}</strong>
        <span className="muted small">
          {c.unit_title} · {c.lesson_title} · {TYPE[c.type] || c.type}
        </span>
      </span>
      <span className="prow__nums small">
        {c.attempts} {c.attempts === 1 ? "try" : "tries"}
        {c.hints_used > 0 && ` · ${c.hints_used}/${c.hint_count} hints`}
        {c.saw_solution && " · saw solution"}
      </span>
    </button>
  );
}

function CardModal({ pid, c, onClose }: { pid: number; c: StuckCard; onClose: () => void }) {
  const [d, setD] = useState<CardDetail | null>(null);
  const [showSolution, setShowSolution] = useState(false);
  useEffect(() => {
    api.admin.card(pid, c.lesson_id, c.card_id).then(setD);
  }, [pid, c]);
  return (
    <div className="modal" role="dialog" aria-modal="true" onClick={onClose}>
      <div className="modal__panel" onClick={(e) => e.stopPropagation()}>
        <div className="modal__head">
          <h2>{c.card_title}</h2>
          <button className="iconbtn" onClick={onClose} aria-label="Close">✕</button>
        </div>
        {!d ? (
          <Spinner />
        ) : (
          <>
            <p className="muted small">
              {d.unit_title} · {d.lesson_title} · {d.attempts} tries · {d.passed ? "✓ solved" : "not solved yet"} ·{" "}
              <Link to={`/admin/lessons/${d.lesson_id}`}>edit lesson</Link>
            </p>
            <Markdown text={d.body} />
            {d.tests.length > 0 && (
              <>
                <h3>Checks</h3>
                <ul className="small">{d.tests.map((t, i) => <li key={i}>{t}</li>)}</ul>
              </>
            )}
            <h3>Latest code</h3>
            {d.last_code ? <CodeEditor value={d.last_code} readOnly minLines={2} /> : <p className="muted">Nothing checked yet.</p>}
            {d.hints.length > 0 && (
              <>
                <h3>Hints ({Math.min(d.hints_used, d.hints.length)} of {d.hints.length} used)</h3>
                {d.hints.map((h, i) => (
                  <div key={i} className="hint"><div className="hint__label">💡 Hint {i + 1}</div><Markdown text={h} /></div>
                ))}
              </>
            )}
            {d.solution && (
              <div className="row">
                <button className="btn btn--ghost btn--sm" onClick={() => setShowSolution(!showSolution)}>
                  {showSolution ? "Hide" : "Show"} the solution
                </button>
              </div>
            )}
            {showSolution && d.solution && <CodeEditor value={d.solution} readOnly minLines={2} />}
          </>
        )}
      </div>
    </div>
  );
}

function Learner({ p, onChange }: { p: LearnerReport; onChange: () => void }) {
  const [open, setOpen] = useState<StuckCard | null>(null);
  const pct = Math.round((100 * p.lessons_done) / Math.max(1, p.lessons_total));

  const update = async (patch: Parameters<typeof api.admin.updateProfile>[1]) => {
    try {
      await api.admin.updateProfile(p.id, patch);
      onChange();
    } catch (e) {
      window.alert((e as Error).message);
    }
  };
  const rename = () => {
    const name = window.prompt("New name:", p.name)?.trim();
    if (name) update({ name });
  };
  const setPin = () => {
    const pin = window.prompt(`New PIN for ${p.name} (4 to 12 digits):`)?.trim();
    if (!pin) return;
    if (/^\d{4,12}$/.test(pin)) update({ pin });
    else window.alert("A PIN must be 4 to 12 digits.");
  };
  const remove = async () => {
    if (!window.confirm(`Delete ${p.name}'s profile and all of its progress? This can't be undone.`)) return;
    await api.admin.deleteProfile(p.id);
    onChange();
  };

  return (
    <section className="card report">
      <div className="report__head">
        <span className="who__avatar" style={{ background: p.color }}>{p.avatar}</span>
        <div>
          <h2>{p.name}</h2>
          <div className="muted small">
            {p.level.emoji} {p.level.id} · {p.xp} XP · 🔥 {p.streak} (best {p.best_streak}) · last active {ago(p.last_active)}
          </div>
        </div>
      </div>

      <div className="meter__bar meter__bar--course">
        <div className="meter__fill meter__fill--course" style={{ width: `${pct}%` }} />
      </div>
      <div className="small">
        {p.lessons_done} of {p.lessons_total} lessons ({pct}%)
        {p.current && <> · now on <strong>{p.current.title}</strong> <span className="muted">({p.current.unit})</span></>}
      </div>

      <div className="pdays" title="Last 14 days (today on the right)">
        {p.active_last_14.map((on, i) => <span key={i} className={`pdays__d ${on ? "pdays__d--on" : ""}`} />)}
        <span className="muted small">last 14 days</span>
      </div>

      <div className="stats">
        <div className="stat"><strong>{p.week.xp}</strong><span>XP this week</span></div>
        <div className="stat"><strong>{p.week.lessons}</strong><span>lessons this week</span></div>
        <div className="stat"><strong>{p.hints_used}</strong><span>hints used</span></div>
        <div className="stat"><strong>{p.solutions_viewed}</strong><span>solutions seen</span></div>
      </div>

      <h3 className="report__h">Stuck right now</h3>
      {p.stuck.map((c) => <CardRow key={c.lesson_id + c.card_id} c={c} onOpen={() => setOpen(c)} />)}
      {!p.stuck.length && <p className="muted small">Nothing unsolved with 3 or more tries, or 2 or more hints.</p>}

      <h3 className="report__h">Hardest ones solved</h3>
      {p.toughest.map((c) => <CardRow key={c.lesson_id + c.card_id} c={c} onOpen={() => setOpen(c)} />)}
      {!p.toughest.length && <p className="muted small">None yet.</p>}

      <div className="report__settings">
        <label className="switch">
          <input type="checkbox" checked={p.unlock_all} onChange={() => update({ unlock_all: !p.unlock_all })} />
          <span>Unlock every lesson</span>
        </label>
        <div className="row row--wrap">
          <button className="btn btn--ghost btn--sm" onClick={rename}>Rename</button>
          <button className="btn btn--ghost btn--sm" onClick={setPin}>{p.has_pin ? "Change PIN" : "Set a PIN"}</button>
          {p.has_pin && <button className="btn btn--ghost btn--sm" onClick={() => update({ clear_pin: true })}>Remove PIN</button>}
          <Link className="btn btn--ghost btn--sm" to={`/p/${p.id}/certificate?preview=1`}>Certificate</Link>
          <button className="btn btn--ghost btn--sm danger" onClick={remove}>Delete</button>
        </div>
      </div>
      {open && <CardModal pid={p.id} c={open} onClose={() => setOpen(null)} />}
    </section>
  );
}

function Learners({ data, reload }: { data: Overview; reload: () => void }) {
  return (
    <>
      {data.profiles.map((p) => <Learner key={p.id} p={p} onChange={reload} />)}
      {!data.profiles.length && (
        <section className="card center">
          <p>No learners yet.</p>
          <Link className="btn btn--primary" to="/">Add a profile</Link>
        </section>
      )}
    </>
  );
}

function Lessons() {
  const nav = useNavigate();
  const [units, setUnits] = useState<AdminUnit[] | null>(null);
  useEffect(() => {
    api.admin.lessons().then((r) => setUnits(r.units));
  }, []);
  if (!units) return <Spinner />;

  const preview = async (reset: boolean) => {
    if (reset && !window.confirm("Clear everything done in the preview?")) return;
    const { id } = await api.admin.preview(reset);
    nav(`/p/${id}`);
  };
  return (
    <>
      <section className="card report">
        <h2>Preview the course</h2>
        <p className="muted small">Go through the lessons as a learner would. Every lesson is open, solutions are always available, and nothing counts toward anyone's progress.</p>
        <div className="row row--wrap">
          <button className="btn btn--primary btn--sm" onClick={() => preview(false)}>Open the preview</button>
          <button className="btn btn--ghost btn--sm" onClick={() => preview(true)}>Start the preview over</button>
        </div>
      </section>
      {units.map((u) => (
        <section key={u.id} className="card report">
          <h2>{u.emoji} {u.title}</h2>
          {u.lessons.map((l) => (
            <Link key={l.id} className="prow" to={`/admin/lessons/${l.id}`}>
              <span className="prow__main">
                <strong>{l.title}</strong>
                <span className="muted small">{l.id} · {l.cards} cards{l.kind !== "lesson" && ` · ${l.kind}`}</span>
              </span>
              <span className="prow__nums small">
                {l.original_changed ? "⚠️ edited, original updated" : l.edited_at ? "✏️ edited" : ""}
              </span>
            </Link>
          ))}
        </section>
      ))}
    </>
  );
}

function Settings({ data, reload }: { data: Overview; reload: () => void }) {
  const nav = useNavigate();
  const [busy, setBusy] = useState(false);
  const [current, setCurrent] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");

  const backup = async () => {
    setBusy(true);
    try {
      await api.admin.backup();
      reload();
    } finally {
      setBusy(false);
    }
  };
  const changePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.admin.changePassword(current, password);
      setCurrent("");
      setPassword("");
      setMessage("Password changed. Other devices were signed out.");
    } catch (err) {
      setMessage((err as Error).message);
    }
  };
  const showSky = async (query: string) => nav(`/p/${(await api.admin.preview()).id}?sky=${query}`);
  const { backups, station_data: record } = data;

  return (
    <>
      <section className="card report">
        <h2>Profiles</h2>
        <label className="switch">
          <input type="checkbox" checked={data.open_signup}
            onChange={() => api.admin.saveSettings({ open_signup: !data.open_signup }).then(reload)} />
          <span>Let anyone who can open the site add a profile</span>
        </label>
      </section>

      <section className="card report">
        <h2>Backups</h2>
        <p className="small">
          {backups.count} {backups.count === 1 ? "backup" : "backups"} · newest: <strong>{backups.latest || "none yet"}</strong>
          {backups.latest_at && <span className="muted"> ({backups.latest_at.slice(0, 16).replace("T", " ")})</span>}
        </p>
        <p className="muted small">One is made every day and the last 14 are kept, in <code>{backups.folder}</code>.</p>
        <div className="row">
          <button className="btn btn--ghost btn--sm" onClick={backup} disabled={busy}>{busy ? "Backing up…" : "Back up now"}</button>
        </div>
      </section>

      <section className="card report">
        <h2>Home station: {record.station}</h2>
        <p className="small">
          Climate record for the Forecast Lab download: <strong>{record.status}</strong>
          {record.detail && <span className="muted"> ({record.detail})</span>}
        </p>
        <p className="muted small">Change the station with <code>SKYCODE_ZIP</code> or <code>SKYCODE_STATION</code> in <code>.env</code>.</p>
        <p className="muted small">SkyCode {data.version}</p>
      </section>

      <form className="card report" onSubmit={changePassword}>
        <h2>Admin password</h2>
        <label className="field">
          <span>Current password</span>
          <input type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} />
        </label>
        <label className="field">
          <span>New password</span>
          <input type="password" autoComplete="new-password" minLength={10} value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        {message && <p className="small">{message}</p>}
        <div className="row"><button className="btn btn--ghost btn--sm" disabled={!current || !password}>Change password</button></div>
      </form>

      <section className="card report">
        <h2>Try the effects</h2>
        <div className="row row--wrap">
          <button className="btn btn--ghost btn--sm" onClick={() => passShow(0.8)}>Check passed</button>
          {LEVELS.map((l) => <button key={l} className="btn btn--ghost btn--sm" onClick={() => levelUpShow(l)}>{l}</button>)}
        </div>
        <div className="row row--wrap">
          {SCENES.map((s) => <button key={s} className="btn btn--ghost btn--sm" onClick={() => showSky(s)}>{s} sky</button>)}
          <button className="btn btn--ghost btn--sm" onClick={() => showSky("clear&night=1")}>night sky</button>
          <button className="btn btn--ghost btn--sm" onClick={() => showSky("live")}>live sky</button>
        </div>
      </section>
    </>
  );
}

function Dashboard({ tab }: { tab: "learners" | "lessons" | "settings" }) {
  const nav = useNavigate();
  const [data, setData] = useState<Overview | null>(null);
  const reload = useCallback(() => {
    api.admin.overview().then(setData);
  }, []);
  useEffect(reload, [reload]);
  const signOut = async () => {
    await api.logout();
    nav("/");
  };

  return (
    <div className="page admin">
      <header className="topbar">
        <Link to="/" className="iconbtn" aria-label="Profiles">←</Link>
        <h1 className="topbar__title">SkyCode admin</h1>
        <button className="btn btn--ghost btn--sm" onClick={signOut}>Sign out</button>
      </header>
      <nav className="tabs">
        <NavLink end className="btn btn--ghost btn--sm" to="/admin">Learners</NavLink>
        <NavLink className="btn btn--ghost btn--sm" to="/admin/lessons">Lessons</NavLink>
        <NavLink className="btn btn--ghost btn--sm" to="/admin/settings">Settings</NavLink>
      </nav>
      {tab === "lessons" ? <Lessons /> : !data ? <Spinner /> : tab === "learners" ? (
        <Learners data={data} reload={reload} />
      ) : (
        <Settings data={data} reload={reload} />
      )}
    </div>
  );
}

export default function AdminPage({ tab }: { tab: "learners" | "lessons" | "settings" }) {
  return <AdminOnly><Dashboard tab={tab} /></AdminOnly>;
}
