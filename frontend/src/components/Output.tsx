import type { RunResult, TestResult, FriendlyError } from "../api";
import Markdown from "./Markdown";

export function ErrorBox({ error }: { error: FriendlyError }) {
  return (
    <div className="errbox" role="alert">
      <div className="errbox__head">
        <span aria-hidden>⚠️</span> {error.title}
        {error.line ? <span className="errbox__line">line {error.line}</span> : null}
      </div>
      <Markdown text={error.explanation} />
      {error.code_line ? <pre className="errbox__code">{error.code_line}</pre> : null}
      <details>
        <summary>Python's exact message</summary>
        <pre>{error.traceback || `${error.type}: ${error.message}`}</pre>
      </details>
    </div>
  );
}

export function TestList({ names, results }: { names: string[]; results?: TestResult[] }) {
  if (!names.length) return null;
  return (
    <ul className="tests">
      {names.map((name, i) => {
        const r = results?.[i];
        const state = r ? (r.passed ? "pass" : "fail") : "pending";
        return (
          <li key={i} className={`tests__item tests__item--${state}`}>
            <span className="tests__icon" aria-hidden>
              {state === "pass" ? "✓" : state === "fail" ? "✗" : "○"}
            </span>
            <span>
              {name}
              {r && !r.passed && r.message ? <span className="tests__msg">{r.message}</span> : null}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

export default function Output({ result, running }: { result: RunResult | null; running?: boolean }) {
  if (running) {
    return (
      <div className="output output--running">
        <span className="spinner" aria-hidden /> Running…
      </div>
    );
  }
  if (!result) return null;
  const empty = !result.stdout && !result.error && !result.images.length;
  return (
    <div className="output">
      {result.stdout ? (
        <pre className="output__stdout">
          {result.stdout}
          {result.truncated ? "\n… (output cut off, too long)" : ""}
        </pre>
      ) : null}
      {result.images.map((img, i) => (
        <img key={i} className="output__img" src={`data:image/png;base64,${img}`} alt={`Plot ${i + 1}`} />
      ))}
      {result.error ? <ErrorBox error={result.error} /> : null}
      {empty ? <div className="output__empty">Your code ran, but didn't print anything.</div> : null}
    </div>
  );
}
