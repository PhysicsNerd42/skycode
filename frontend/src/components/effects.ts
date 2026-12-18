/** Weather-themed celebrations: lightning, a tornado, a hurricane, and (optional) thunder. */
import confetti from "canvas-confetti";
import { store } from "../api";

const SOUND_KEY = "skycode:sound";

function reducedMotion() {
  return !!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

/** Add a temporary element to the page for `ms` milliseconds. */
function overlay(className: string, html: string, ms: number) {
  const el = document.createElement("div");
  el.className = className;
  el.setAttribute("aria-hidden", "true");
  el.innerHTML = html;
  document.body.appendChild(el);
  setTimeout(() => el.remove(), ms);
}

// ------------------------------------------------------------------ sound
export function soundOn() {
  return store.get(SOUND_KEY) === "1";
}

export function setSound(on: boolean) {
  store.set(SOUND_KEY, on ? "1" : "0");
  if (on) thunder(0.5);
}

let audio: AudioContext | null = null;

/** Synthesized thunder: a sharp crack, then a low rumble that rolls away. 0 < size <= 1. */
export function thunder(size = 1, force = false) {
  if (!force && !soundOn()) return;
  try {
    audio = audio ?? new AudioContext();
    const ctx = audio;
    const seconds = 1 + 2.5 * size;
    const buffer = ctx.createBuffer(1, Math.floor(ctx.sampleRate * seconds), ctx.sampleRate);
    const data = buffer.getChannelData(0);
    let last = 0;
    for (let i = 0; i < data.length; i++) {
      // Brown noise: deep and rumbly
      last = (last + 0.02 * (Math.random() * 2 - 1)) / 1.02;
      data[i] = last * 3.5;
    }
    const src = ctx.createBufferSource();
    src.buffer = buffer;
    const filter = ctx.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.value = 180 + 300 * size;
    const gain = ctx.createGain();
    const t = ctx.currentTime;
    gain.gain.setValueAtTime(0.0001, t);
    gain.gain.exponentialRampToValueAtTime(0.9 * size, t + 0.05);
    gain.gain.exponentialRampToValueAtTime(0.35 * size, t + 0.5);
    gain.gain.exponentialRampToValueAtTime(0.0001, t + seconds);
    src.connect(filter).connect(gain).connect(ctx.destination);
    src.start();
  } catch {
    /* audio not available: stay quiet */
  }
}

// ------------------------------------------------------------------ visuals
/** A double lightning flicker over the whole screen. */
export function flash() {
  if (reducedMotion()) return;
  overlay("fx-flash", "", 900);
}

/** A tornado that tears across the screen, with a little debris. */
export function tornado() {
  if (reducedMotion()) return;
  overlay(
    "fx-tornado",
    `<div class="fx-tornado__wrap">
       <div class="fx-tornado__funnel">🌪️</div>
       <span class="fx-debris" style="--d:0s">🐄</span>
       <span class="fx-debris" style="--d:-.3s">🌿</span>
       <span class="fx-debris" style="--d:-.6s">📄</span>
       <span class="fx-debris" style="--d:-.9s">🍂</span>
     </div>`,
    3200,
  );
}

/** A hurricane that spins up in the middle of the screen. */
export function hurricane() {
  if (reducedMotion()) return;
  overlay("fx-hurricane", `<div class="fx-hurricane__eye">🌀</div>`, 3000);
}

/** Clouds drifting across, for the early levels. */
export function cloudRoll() {
  if (reducedMotion()) return;
  overlay(
    "fx-clouds",
    `<span style="--y:18%;--d:0s">☁️</span><span style="--y:42%;--d:.4s">⛅</span><span style="--y:66%;--d:.2s">☁️</span>`,
    2800,
  );
}

export function confettiBurst(scale = 1) {
  if (reducedMotion()) return;
  confetti({
    particleCount: Math.round(90 * scale),
    spread: 75,
    startVelocity: 38,
    origin: { y: 0.7 },
    colors: ["#5fd0ff", "#4f8cff", "#ffb547", "#a66bff", "#2ec4a6"],
  });
}

/** The right show for each level: storms for storm levels. */
export function levelUpShow(levelId: string) {
  if (levelId.startsWith("EF")) {
    tornado();
    flash();
    thunder(1);
  } else if (levelId.startsWith("Cat")) {
    hurricane();
    thunder(1);
  } else if (levelId === "Perfect Storm") {
    hurricane();
    setTimeout(tornado, 600);
    flash();
    thunder(1);
    confettiBurst(2);
  } else if (levelId === "Thunderstorm" || levelId === "Supercell") {
    flash();
    thunder(0.8);
    confettiBurst(1.2);
  } else {
    cloudRoll();
    confettiBurst(1.2);
  }
}

/** A solved exercise: lightning, a soft rumble, and confetti. */
export function passShow(scale = 0.6) {
  flash();
  thunder(0.35);
  confettiBurst(scale);
}
