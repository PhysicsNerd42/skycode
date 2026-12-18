import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, store, type CodeFile, type RunResult, type Site } from "../api";
import CodeEditor from "../components/CodeEditor";
import Output from "../components/Output";
import { celebrateBadges, toast } from "../components/Toaster";
import { useSite } from "../site";
import { GuideModal } from "./Guide";

const examplesFor = (site: Site): { name: string; code: string }[] => [
  {
    name: `Hello, ${site.station}`,
    code: `# Playground: try anything here!
station = "${site.station}"
temp_f = 41
print(f"{station} is reporting {temp_f}°F")
`,
  },
  {
    name: "Temperature graph",
    code: `import matplotlib.pyplot as plt

hours = [6, 9, 12, 15, 18, 21]
temps = [34, 39, 46, 50, 45, 40]

plt.plot(hours, temps, marker="o")
plt.title("${site.station} temperature today")
plt.xlabel("Hour (${site.tz_abbr})")
plt.ylabel("Temperature (°F)")
plt.grid(True)
plt.show()
`,
  },
  {
    name: "Mock weather API",
    code: `import requests

# SkyCode's built-in practice API: always the same data
response = requests.get("http://mockapi:8001/current/${site.station}")
data = response.json()

print(data)        # the whole JSON response
print()
obs = data["observation"]
print("Temperature:", obs["temperature_f"], "°F")
print("Wind:", obs["wind_speed_kt"], "kt, gusting", obs["wind_gust_kt"])
`,
  },
  {
    name: `Live: ${site.station} now (Open-Meteo)`,
    code: `import requests

# Real, live data from Open-Meteo (free, no key needed)
url = "https://api.open-meteo.com/v1/forecast"
params = {
    "latitude": ${site.lat},
    "longitude": ${site.lon},
    "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m",
    "temperature_unit": "fahrenheit",
    "wind_speed_unit": "kn",
    "timezone": "${site.tz}",
}
data = requests.get(url, params=params, timeout=10).json()
now = data["current"]

print("${site.station} right now:")
print(f"  Temperature: {now['temperature_2m']}°F")
print(f"  Humidity:    {now['relative_humidity_2m']}%")
print(f"  Wind:        {now['wind_direction_10m']}° at {now['wind_speed_10m']} kt")
`,
  },
  {
    name: "MetPy dew point",
    code: `# MetPy is the meteorology library used in college courses
from metpy.calc import dewpoint_from_relative_humidity
from metpy.units import units

temp = 86 * units.degF
rh = 50 * units.percent

td = dewpoint_from_relative_humidity(temp, rh)
print("Dew point:", td.to(units.degF))
`,
  },
];

export default function PlaygroundPage() {
  const site = useSite();
  if (!site) return <div className="page center"><span className="spinner" /></div>;
  return <Playground examples={examplesFor(site)} />;
}

function Playground({ examples }: { examples: ReturnType<typeof examplesFor> }) {
  const [guideOpen, setGuideOpen] = useState(false);
  const pid = Number(useParams().pid);
  const [files, setFiles] = useState<CodeFile[]>([]);
  const [current, setCurrent] = useState<CodeFile | null>(null);
  const [code, setCode] = useState(examples[0].code);
  const [result, setResult] = useState<RunResult | null>(null);
  const [running, setRunning] = useState(false);
  const [dirty, setDirty] = useState(false);
  const scratchKey = `skycode:scratch:${pid}`;
  const loaded = useRef(false);

  useEffect(() => {
    api.files(pid).then(setFiles);
    const scratch = store.get(scratchKey);
    if (scratch) setCode(scratch);
    loaded.current = true;
  }, [pid]); // eslint-disable-line react-hooks/exhaustive-deps

  const edit = (c: string) => {
    setCode(c);
    if (current) setDirty(c !== current.content);
    else store.set(scratchKey, c);
  };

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

  const save = async () => {
    if (current) {
      const f = await api.updateFile(pid, current.id, { content: code });
      setCurrent(f);
      setFiles((fs) => [f, ...fs.filter((x) => x.id !== f.id)]);
      setDirty(false);
      toast({ emoji: "💾", title: "Saved", text: f.name });
      return;
    }
    const name = window.prompt("Name your program:", "my_program.py");
    if (!name) return;
    try {
      const f = await api.createFile(pid, name, code);
      celebrateBadges(f.new_badges);
      setFiles((fs) => [f, ...fs]);
      setCurrent(f);
      setDirty(false);
      store.remove(scratchKey);
    } catch (e) {
      window.alert((e as Error).message);
    }
  };

  const open = (id: string) => {
    if (dirty && !window.confirm("You have unsaved changes. Switch anyway?")) return;
    setResult(null);
    setDirty(false);
    if (id === "") {
      setCurrent(null);
      setCode(store.get(scratchKey) ?? examples[0].code);
      return;
    }
    if (id.startsWith("ex:")) {
      const ex = examples[Number(id.slice(3))];
      setCurrent(null);
      setCode(ex.code);
      store.set(scratchKey, ex.code);
      return;
    }
    const f = files.find((x) => x.id === Number(id));
    if (f) {
      setCurrent(f);
      setCode(f.content);
    }
  };

  const rename = async () => {
    if (!current) return;
    const name = window.prompt("New name:", current.name);
    if (!name || name === current.name) return;
    try {
      const f = await api.updateFile(pid, current.id, { name });
      setCurrent(f);
      setFiles((fs) => fs.map((x) => (x.id === f.id ? f : x)));
    } catch (e) {
      window.alert((e as Error).message);
    }
  };

  const remove = async () => {
    if (!current || !window.confirm(`Delete ${current.name}?`)) return;
    await api.deleteFile(pid, current.id);
    setFiles((fs) => fs.filter((x) => x.id !== current.id));
    setCurrent(null);
    setCode(store.get(scratchKey) ?? examples[0].code);
    setDirty(false);
  };

  return (
    <div className="page playground">
      <header className="topbar">
        <Link to={`/p/${pid}`} className="btn btn--ghost btn--sm">
          ← Home
        </Link>
        <h1 className="topbar__title">🧪 Playground</h1>
        <button className="iconbtn" onClick={() => setGuideOpen(true)} aria-label="Open the Field Guide" title="Field Guide">
          📖
        </button>
      </header>
      {guideOpen && <GuideModal pid={pid} onClose={() => setGuideOpen(false)} />}

      <div className="pg-bar">
        <select
          className="select"
          value={current ? String(current.id) : ""}
          onChange={(e) => open(e.target.value)}
          aria-label="Open a program"
        >
          <option value="">Scratch pad (unsaved)</option>
          {files.length > 0 && (
            <optgroup label="My programs">
              {files.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name}
                </option>
              ))}
            </optgroup>
          )}
          <optgroup label="Examples">
            {examples.map((ex, i) => (
              <option key={i} value={`ex:${i}`}>
                {ex.name}
              </option>
            ))}
          </optgroup>
        </select>
        {current && (
          <>
            <button className="btn btn--ghost btn--sm" onClick={rename}>
              Rename
            </button>
            <button className="btn btn--ghost btn--sm danger" onClick={remove}>
              Delete
            </button>
          </>
        )}
      </div>

      <CodeEditor value={code} onChange={edit} onRun={run} minLines={10} />
      <div className="row">
        <button className="btn btn--run" onClick={run} disabled={running}>
          ▶ Run
        </button>
        <button className="btn btn--ghost" onClick={save} disabled={!!current && !dirty}>
          💾 {current ? (dirty ? "Save" : "Saved") : "Save as…"}
        </button>
        <button className="btn btn--ghost" onClick={() => downloadText(current?.name || "my_program.py", code)} title="Download as a .py file">
          ⬇️<span className="hide-mobile"> .py</span>
        </button>
        <span className="spacer" />
        <span className="muted small hide-mobile">Ctrl+Enter to run</span>
      </div>
      <Output result={result} running={running} />
    </div>
  );
}

export function downloadText(name: string, text: string) {
  const file = name.endsWith(".py") ? name : `${name}.py`;
  const url = URL.createObjectURL(new Blob([text], { type: "text/x-python" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = file;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
