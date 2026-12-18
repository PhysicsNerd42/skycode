import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, store, type Profile } from "../api";

export default function ProfilePicker() {
  const nav = useNavigate();
  const [profiles, setProfiles] = useState<Profile[] | null>(null);
  const [params, setParams] = useSearchParams();
  const [opts, setOpts] = useState<{ avatars: string[]; colors: string[]; open_signup: boolean }>({
    avatars: [], colors: [], open_signup: false,
  });
  const [admin, setAdmin] = useState(false);
  const [creating, setCreating] = useState(false);
  const [signingIn, setSigningIn] = useState<Profile | null>(null);
  const [pin, setPin] = useState("");
  const [name, setName] = useState("");
  const [avatar, setAvatar] = useState("");
  const [color, setColor] = useState("");
  const [error, setError] = useState("");

  const canAdd = opts.open_signup || admin;

  useEffect(() => {
    api.profiles().then((list) => {
      setProfiles(list);
      const wanted = list.find((p) => String(p.id) === params.get("signin"));
      if (wanted) setSigningIn(wanted);
    }).catch((e) => setError(String(e.message || e)));
    api.authStatus().then((status) => {
      setAdmin(status.admin);
      // Returning to this page ends a learner's session, so the next person needs their own PIN.
      if (status.profile_id !== null) api.logout();
    });
    api.options().then((o) => {
      setOpts(o);
      setAvatar(o.avatars[0]);
      setColor(o.colors[0]);
    });
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (profiles?.length === 0 && canAdd) setCreating(true);
  }, [profiles, canAdd]);

  const enter = (p: Profile) => {
    store.set("skycode:last-profile", String(p.id));
    nav(`/p/${p.id}`);
  };

  const pick = (p: Profile) => {
    if (!p.has_pin || admin) return enter(p);
    setPin("");
    setError("");
    setSigningIn(p);
  };

  const signIn = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.openProfile(signingIn!.id, pin);
      enter(signingIn!);
    } catch (err) {
      setPin("");
      setError(String((err as Error).message));
    }
  };

  const cancelSignIn = () => {
    setSigningIn(null);
    setError("");
    setParams({});
  };

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    try {
      const p = await api.createProfile({ name: name.trim(), avatar, color, ...(pin ? { pin } : {}) });
      if (pin && !admin) await api.openProfile(p.id, pin);
      enter(p);
    } catch (err) {
      setError(String((err as Error).message));
    }
  };

  return (
    <div className="picker">
      <div className="picker__brand">
        <div className="logo" aria-hidden>
          <svg viewBox="0 0 64 64" width="56" height="56">
            <g fill="none" stroke="currentColor" strokeWidth="5" strokeLinecap="round">
              <path d="M14 16h36" />
              <path d="M19 26h26" />
              <path d="M24 36h16" />
              <path d="M28 46h8" />
            </g>
            <circle cx="33" cy="54" r="3" fill="var(--warm)" />
          </svg>
        </div>
        <h1>SkyCode</h1>
        <p className="muted">Learn Python through the atmosphere</p>
      </div>

      {error && <div className="errbox">{error}</div>}

      {signingIn && (
        <form className="card create" onSubmit={signIn}>
          <h2>{signingIn.avatar} Hi, {signingIn.name}!</h2>
          <label className="field">
            <span>Your PIN</span>
            <input type="password" inputMode="numeric" autoComplete="off" value={pin} autoFocus
              onChange={(e) => setPin(e.target.value)} maxLength={12} />
          </label>
          <div className="row">
            <button type="button" className="btn btn--ghost" onClick={cancelSignIn}>Back</button>
            <button className="btn btn--primary" disabled={pin.length < 4}>Continue</button>
          </div>
        </form>
      )}

      {!creating && !signingIn && (
        <>
          <h2 className="picker__q">Who's coding today?</h2>
          <div className="picker__grid">
            {profiles?.map((p) => (
              <div key={p.id} className="picker__item">
                <button
                  className="avatar-tile"
                  style={{ "--c": p.color } as React.CSSProperties}
                  onClick={() => pick(p)}
                >
                  <span className="avatar-tile__emoji">{p.avatar}</span>
                </button>
                <div className="picker__name">{p.has_pin && "🔒 "}{p.name}</div>
                {p.level && <div className="picker__lvl">{p.level}</div>}
              </div>
            ))}
            {canAdd && (
              <div className="picker__item">
                <button className="avatar-tile avatar-tile--add" onClick={() => setCreating(true)} aria-label="Add profile">
                  +
                </button>
                <div className="picker__name muted">Add</div>
              </div>
            )}
          </div>
          {profiles?.length === 0 && !canAdd && <p className="muted">There are no profiles yet. Ask the admin to add one.</p>}
          <p className="picker__manage">
            <Link className="link muted" to="/admin">{admin ? "Admin area" : "Admin sign-in"}</Link>
          </p>
        </>
      )}

      {creating && (
        <form className="card create" onSubmit={create}>
          <h2>Create your profile</h2>
          <label className="field">
            <span>Name</span>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={24}
              placeholder="Your first name"
              autoFocus
            />
          </label>
          <div className="field">
            <span>Pick an icon</span>
            <div className="choose-grid">
              {opts.avatars.map((a) => (
                <button
                  type="button"
                  key={a}
                  className={`choose ${a === avatar ? "choose--on" : ""}`}
                  onClick={() => setAvatar(a)}
                  aria-pressed={a === avatar}
                >
                  {a}
                </button>
              ))}
            </div>
          </div>
          <div className="field">
            <span>Pick a color</span>
            <div className="choose-grid">
              {opts.colors.map((c) => (
                <button
                  type="button"
                  key={c}
                  className={`swatch ${c === color ? "swatch--on" : ""}`}
                  style={{ background: c }}
                  onClick={() => setColor(c)}
                  aria-label={`Color ${c}`}
                  aria-pressed={c === color}
                />
              ))}
            </div>
          </div>
          <label className="field">
            <span>PIN <span className="muted small">(optional, 4 or more digits)</span></span>
            <input type="password" inputMode="numeric" autoComplete="new-password" pattern="\d{4,12}" maxLength={12}
              value={pin} onChange={(e) => setPin(e.target.value)} />
          </label>
          <div className="row">
            {profiles && profiles.length > 0 && (
              <button type="button" className="btn btn--ghost" onClick={() => setCreating(false)}>
                Cancel
              </button>
            )}
            <button className="btn btn--primary" disabled={!name.trim()}>
              Start learning
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
