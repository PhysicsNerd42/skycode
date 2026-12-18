import { useEffect, useMemo, useState } from "react";
import { api, type Sky, type SkyScene } from "../api";

const SCENES: SkyScene[] = ["clear", "partly", "cloudy", "rain", "snow", "storm", "fog"];

/**
 * Try a scene without waiting for the weather: add ?sky=storm (or snow, rain, fog, cloudy, partly,
 * clear) to the address, plus &night=1 for night. It sticks for this browser tab; ?sky=live goes back.
 */
function override(): Partial<Sky> | null {
  try {
    const q = new URLSearchParams(window.location.search);
    const sky = q.get("sky");
    if (sky === "live") sessionStorage.removeItem("skycode:sky");
    else if (sky && SCENES.includes(sky as SkyScene))
      sessionStorage.setItem("skycode:sky", JSON.stringify({ scene: sky, night: q.get("night") === "1", windy: q.get("windy") === "1", preview: true }));
    const saved = sessionStorage.getItem("skycode:sky");
    return saved ? JSON.parse(saved) : null;
  } catch {
    return null;
  }
}

export function useSky(): Sky | null {
  const [sky, setSky] = useState<Sky | null>(null);
  useEffect(() => {
    let alive = true;
    const load = () =>
      api
        .sky()
        .then((s) => alive && setSky({ ...s, ...(override() || {}) }))
        .catch(() => alive && setSky(override() as Sky | null));
    load();
    const t = setInterval(load, 10 * 60 * 1000);
    return () => {
      alive = false;
      clearInterval(t);
    };
  }, []);
  return sky;
}

export function skyEmoji(sky: Sky) {
  const night = sky.night;
  switch (sky.scene) {
    case "clear":
      return night ? "🌙" : "☀️";
    case "partly":
      return night ? "☁️" : "⛅";
    case "cloudy":
      return "☁️";
    case "rain":
      return "🌧️";
    case "snow":
      return "🌨️";
    case "storm":
      return "⛈️";
    case "fog":
      return "🌫️";
    default:
      return "🛰️";
  }
}

function rand(seed: number) {
  // Small deterministic generator, so the drops don't jump around on every render.
  let s = seed;
  return () => {
    s = (s * 9301 + 49297) % 233280;
    return s / 233280;
  };
}

export default function SkyBackdrop({ sky }: { sky: Sky | null }) {
  const scene = sky?.scene;
  const night = !!sky?.night;
  const windy = !!sky?.windy;

  const drops = useMemo(() => {
    const r = rand(7);
    return Array.from({ length: 70 }, () => ({ x: r() * 100, d: r() * 2, s: 0.55 + r() * 0.5, o: 0.25 + r() * 0.5 }));
  }, []);
  const flakes = useMemo(() => {
    const r = rand(11);
    return Array.from({ length: 55 }, () => ({ x: r() * 100, d: r() * 10, s: 6 + r() * 8, z: 3 + r() * 5 }));
  }, []);
  const stars = useMemo(() => {
    const r = rand(3);
    return Array.from({ length: 60 }, () => ({ x: r() * 100, y: r() * 70, d: r() * 4, z: 1 + r() * 2 }));
  }, []);

  if (!scene) return null;
  const rainy = scene === "rain" || scene === "storm";
  const cloudCount = scene === "partly" ? 3 : scene === "clear" ? 0 : 5;

  return (
    <div className={`sky sky--${scene} ${night ? "sky--night" : "sky--day"} ${windy ? "sky--windy" : ""}`} aria-hidden>
      {night && (scene === "clear" || scene === "partly") &&
        stars.map((s, i) => (
          <span key={i} className="sky__star" style={{ left: `${s.x}%`, top: `${s.y}%`, width: s.z, height: s.z, animationDelay: `${s.d}s` }} />
        ))}
      {scene === "clear" && <span className={night ? "sky__moon" : "sky__sun"} />}
      {Array.from({ length: cloudCount }, (_, i) => (
        <span key={i} className="sky__cloud" style={{ top: `${6 + i * 11}%`, animationDelay: `${-i * 13}s`, animationDuration: `${(windy ? 40 : 80) + i * 9}s` }} />
      ))}
      {rainy &&
        drops.map((d, i) => (
          <span key={i} className="sky__drop" style={{ left: `${d.x}%`, animationDelay: `${d.d}s`, animationDuration: `${d.s}s`, opacity: d.o }} />
        ))}
      {scene === "snow" &&
        flakes.map((f, i) => (
          <span key={i} className="sky__flake" style={{ left: `${f.x}%`, width: f.z, height: f.z, animationDelay: `${-f.d}s`, animationDuration: `${f.s}s` }} />
        ))}
      {scene === "fog" && (
        <>
          <span className="sky__fog" style={{ top: "20%" }} />
          <span className="sky__fog sky__fog--2" style={{ top: "50%" }} />
        </>
      )}
      {scene === "storm" && <span className="sky__lightning" />}
    </div>
  );
}
