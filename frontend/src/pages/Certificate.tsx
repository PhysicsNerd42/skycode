import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api, type Summary } from "../api";
import { useSite } from "../site";
import { confettiBurst } from "../components/effects";

function niceDate(text: string | null) {
  if (!text) return "";
  // Accepts a date, a SQLite UTC timestamp, or a full ISO timestamp.
  const d = new Date(text.length === 10 ? `${text}T12:00:00` : text.includes("T") ? text : text.replace(" ", "T") + "Z");
  return d.toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });
}

export default function CertificatePage() {
  const pid = Number(useParams().pid);
  const [params] = useSearchParams();
  const preview = params.get("preview") === "1";
  const [s, setS] = useState<Summary | null>(null);
  const site = useSite();

  useEffect(() => {
    api.summary(pid).then((sum) => {
      setS(sum);
      if (sum.course_complete) setTimeout(() => confettiBurst(1.6), 300);
    });
  }, [pid]);

  if (!s) return <div className="page center"><span className="spinner" /></div>;

  if (!s.course_complete && !preview) {
    return (
      <div className="page center">
        <div className="finish__emoji">🎓</div>
        <h1>Your certificate is waiting</h1>
        <p className="muted">
          Finish every lesson to earn the <strong>Certified SkyCode Forecaster</strong> certificate. You're{" "}
          {s.progress_pct}% of the way there ({s.lessons_done} of {s.lessons_total} lessons).
        </p>
        <Link className="btn btn--primary" to={`/p/${pid}`}>Back to the storm track</Link>
      </div>
    );
  }

  const earned = s.badges.filter((b) => b.earned).length;
  return (
    <div className="page cert-page">
      <header className="topbar no-print">
        <Link to={preview ? "/admin" : `/p/${pid}`} className="iconbtn" aria-label="Back">
          ←
        </Link>
        <span className="muted small">{preview && !s.course_complete ? "Preview (not earned yet)" : ""}</span>
        <button className="btn btn--primary btn--sm" onClick={() => window.print()}>
          🖨️ Print / Save PDF
        </button>
      </header>

      <div className={`cert ${preview && !s.course_complete ? "cert--preview" : ""}`}>
        <div className="cert__border">
          <div className="cert__brand">☁️ SkyCode</div>
          <div className="cert__kicker">Certificate of Completion</div>
          <h1 className="cert__title">Certified SkyCode Forecaster</h1>
          <p className="cert__line">This certifies that</p>
          <div className="cert__name">{s.profile.name}</div>
          <p className="cert__line">
            completed {s.lessons_total} lessons and {s.projects_total} projects of SkyCode, learning Python
            through real weather at <strong>{site?.station}</strong> in {site?.city}: from <code>print()</code> to
            dew points, wind shear, 75 years of tornado records, live weather APIs, and a homemade daily rain forecast.
          </p>
          <div className="cert__stats">
            <div><strong>{s.xp}</strong><span>XP</span></div>
            <div><strong>{s.level.emoji} {s.level.id}</strong><span>final level</span></div>
            <div><strong>{earned}</strong><span>badges</span></div>
            <div><strong>{s.active_days}</strong><span>days coding</span></div>
            <div><strong>{s.best_streak}</strong><span>best streak</span></div>
          </div>
          <div className="cert__seal" aria-hidden>🌪️</div>
          <div className="cert__dates">
            {s.started_on ? `${niceDate(s.started_on)} – ` : ""}
            {niceDate(s.completed_on) || niceDate(new Date().toISOString())}
          </div>
          <div className="cert__sign">
            <div><span />Chief Meteorologist</div>
            <div><span />Course Director</div>
          </div>
        </div>
      </div>
    </div>
  );
}
