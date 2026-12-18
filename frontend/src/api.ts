export type Profile = {
  id: number;
  name: string;
  avatar: string;
  color: string;
  level?: string;
  created_at?: string;
  has_pin: boolean;
  is_preview: boolean;
};

export type AuthStatus = { setup_needed: boolean; admin: boolean; profile_id: number | null; min_password: number };

/** The server's home weather station. */
export type Site = { station: string; city: string; state: string; lat: number; lon: number; tz: string; tz_abbr: string };

export type Level = {
  id: string;
  emoji: string;
  name: string;
  xp: number;
  index: number;
  next_xp: number | null;
  next_name: string | null;
  next_emoji: string | null;
};

export type Badge = { id: string; name: string; emoji: string; desc: string; earned?: boolean };

export type Summary = {
  profile: Profile;
  xp: number;
  level: Level;
  levels: { id: string; emoji: string; name: string; xp: number }[];
  streak: number;
  badges: Badge[];
  next_lesson: string | null;
  /** The next required lesson, when next_lesson is optional. */
  skip_to: string | null;
  lessons_done: number;
  lessons_total: number;
  progress_pct: number;
  projects_done: number;
  projects_total: number;
  units_done: number;
  units_total: number;
  week: WeekStats;
  best_streak: number;
  active_days: number;
  course_complete: boolean;
  completed_on: string | null;
  started_on: string | null;
  unlock_all: boolean;
};

export type WeekStats = { since: string; xp: number; cards: number; lessons: number; warmups: number; active_days: number };

export type SkyScene = "clear" | "partly" | "cloudy" | "rain" | "snow" | "storm" | "fog";
export type Sky = {
  scene: SkyScene | null;
  night?: boolean;
  windy?: boolean;
  text?: string;
  temp_f?: number | null;
  wind_mph?: number | null;
  observed_at?: string;
  /** Set when the scene was chosen with ?sky= instead of observed. */
  preview?: boolean;
};

export type WarmupQuestion = {
  lesson_id: string;
  card_id: string;
  lesson_title: string;
  title?: string;
  body: string;
  code?: string;
  choices: string[];
  correct: boolean;
  answer: number | null;
  explain: string | null;
};
export type Warmup = { day: string; available: boolean; done: boolean; xp: number; questions: WarmupQuestion[] };
export type WarmupAnswer = {
  correct: boolean;
  message: string | null;
  answer: number | null;
  explain: string | null;
  xp_awarded: number;
  bonus: number;
  done: boolean;
  new_badges: Badge[];
  level: Level;
  level_up: boolean;
};

export type GuideEntry = { title: string; body: string; lesson_id: string; lesson_title: string };
export type GuideUnit = { id: string; title: string; emoji: string; entries: GuideEntry[]; locked: number };

export type StuckCard = {
  lesson_id: string;
  lesson_title: string;
  unit_title: string;
  card_id: string;
  card_title?: string;
  type: string;
  attempts: number;
  hints_used: number;
  hint_count: number;
  saw_solution: boolean;
  passed: boolean;
};
export type LearnerReport = {
  id: number;
  name: string;
  avatar: string;
  color: string;
  unlock_all: boolean;
  has_pin: boolean;
  xp: number;
  level: Level;
  streak: number;
  best_streak: number;
  last_active: string | null;
  active_last_14: boolean[];
  lessons_done: number;
  lessons_total: number;
  current: { id: string; title: string; unit: string } | null;
  week: WeekStats;
  stuck: StuckCard[];
  toughest: StuckCard[];
  solutions_viewed: number;
  hints_used: number;
};
export type BackupStatus = { count: number; latest: string | null; latest_at: string | null; folder: string };
export type Overview = {
  profiles: LearnerReport[];
  backups: BackupStatus;
  station_data: { station: string; status: "waiting" | "downloading" | "ready" | "failed"; detail: string };
  open_signup: boolean;
  version: string;
};
export type AdminLesson = {
  id: string;
  title: string;
  kind: string;
  cards: number;
  edited_at: string | null;
  original_changed: boolean;
};
export type AdminUnit = { id: string; title: string; emoji: string; lessons: AdminLesson[] };
export type LessonSource = {
  id: string;
  source: string;
  original: string;
  edited_at: string | null;
  original_changed: boolean;
};
export type LessonPreview = { title: string; summary: string; kind: string; cards: Card[] };
export type LessonCheck = { ok: boolean; problems: string[]; preview: LessonPreview | null };
export type CardDetail = StuckCard & {
  body: string;
  tests: string[];
  hints: string[];
  solution: string | null;
  starter: string | null;
  last_code: string | null;
};

export type LessonMeta = {
  id: string;
  title: string;
  summary: string;
  minutes: number;
  kind: "lesson" | "project" | "capstone";
  optional: boolean;
  state: "done" | "current" | "locked";
};
export type Unit = {
  id: string;
  title: string;
  emoji: string;
  blurb: string;
  coming_soon: boolean;
  lessons: LessonMeta[];
};

export type CardType = "hook" | "concept" | "predict" | "fix" | "write" | "challenge" | "project";
export type Card = {
  id: string;
  index: number;
  type: CardType;
  title?: string;
  body: string;
  emoji?: string;
  code?: string;
  starter?: string;
  choices?: string[];
  xp?: number;
  hint_count: number;
  tests: string[];
  runnable?: boolean;
  /** Start from the previous exercise card's code. */
  continues?: boolean;
  /** The lesson whose finished program this card offers as a download. */
  download?: string;
  milestone?: number;
};

export type CardProgress = {
  passed: boolean;
  attempts: number;
  hints: string[];
  solution: string | null;
  last_code: string | null;
  explain: string | null;
  answer: number | null;
};

export type Lesson = {
  id: string;
  unit: string;
  kind: "lesson" | "project" | "capstone";
  title: string;
  summary: string;
  minutes: number;
  exportable: boolean;
  optional: boolean;
  /** The next required lesson, when this one is optional and unfinished. */
  skip_to: string | null;
  cards: Card[];
  state: string;
  preview: boolean;
  progress: Record<string, CardProgress>;
  next_lesson: string | null;
};

export type FriendlyError = {
  type: string;
  message: string;
  line: number | null;
  code_line?: string | null;
  title: string;
  explanation: string;
  where: string;
  traceback?: string;
};

export type TestResult = { name: string; passed: boolean; message: string | null; error?: FriendlyError };

export type RunResult = {
  stdout: string;
  error: FriendlyError | null;
  images: string[];
  tests: TestResult[];
  truncated?: boolean;
  elapsed_ms?: number;
  new_badges?: Badge[];
};

export type CheckResult = {
  correct: boolean;
  message?: string;
  explain?: string;
  answer?: number;
  result?: RunResult;
  xp_awarded: number;
  lesson_complete: boolean;
  lesson_bonus: number;
  new_badges: Badge[];
  total_xp: number;
  level: Level;
  level_up: boolean;
};

export type CodeFile = { id: number; name: string; content: string; updated_at: string };

async function req<T>(method: string, url: string, body?: unknown): Promise<T> {
  const res = await fetch(url, {
    method,
    headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    const problem = await res.json().catch(() => ({}));
    if (problem.need) {
      const pid = url.match(/^\/api\/p\/(\d+)/)?.[1];
      window.location.assign(problem.need === "admin" ? "/admin" : `/?signin=${pid}`);
    }
    const detail = problem.detail ?? res.statusText;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return res.json() as Promise<T>;
}

export const api = {
  options: () => req<{ avatars: string[]; colors: string[]; open_signup: boolean }>("GET", "/api/options"),
  profiles: () => req<Profile[]>("GET", "/api/profiles"),
  site: () => req<Site>("GET", "/api/site"),
  createProfile: (p: { name: string; avatar: string; color: string; pin?: string }) => req<Profile>("POST", "/api/profiles", p),
  authStatus: () => req<AuthStatus>("GET", "/api/auth/status"),
  setup: (code: string, password: string) => req("POST", "/api/auth/setup", { code, password }),
  login: (username: string, password: string) => req("POST", "/api/auth/login", { username, password }),
  logout: () => req("POST", "/api/auth/logout"),
  openProfile: (pid: number, pin: string) => req("POST", `/api/auth/profile/${pid}`, { pin }),
  summary: (pid: number) => req<Summary>("GET", `/api/p/${pid}/summary`),
  curriculum: (pid: number) => req<{ units: Unit[]; current: string | null }>("GET", `/api/p/${pid}/curriculum`),
  lesson: (pid: number, lid: string) => req<Lesson>("GET", `/api/p/${pid}/lessons/${lid}`),
  run: (pid: number, code: string) => req<RunResult>("POST", `/api/p/${pid}/run`, { code }),
  check: (pid: number, lid: string, card: string, body: { code?: string; choice?: number }) =>
    req<CheckResult>("POST", `/api/p/${pid}/lessons/${lid}/cards/${card}/check`, body),
  hint: (pid: number, lid: string, card: string) =>
    req<{ hints: string[]; remaining: number }>("POST", `/api/p/${pid}/lessons/${lid}/cards/${card}/hint`),
  solution: (pid: number, lid: string, card: string) =>
    req<{ solution: string }>("POST", `/api/p/${pid}/lessons/${lid}/cards/${card}/solution`),
  files: (pid: number) => req<CodeFile[]>("GET", `/api/p/${pid}/files`),
  createFile: (pid: number, name: string, content: string) =>
    req<CodeFile & { new_badges: Badge[] }>("POST", `/api/p/${pid}/files`, { name, content }),
  updateFile: (pid: number, fid: number, data: { name?: string; content?: string }) =>
    req<CodeFile>("PUT", `/api/p/${pid}/files/${fid}`, data),
  deleteFile: (pid: number, fid: number) => req("DELETE", `/api/p/${pid}/files/${fid}`),
  sky: () => req<Sky>("GET", "/api/sky"),
  warmup: (pid: number) => req<Warmup>("GET", `/api/p/${pid}/warmup`),
  warmupAnswer: (pid: number, lesson_id: string, card_id: string, choice: number) =>
    req<WarmupAnswer>("POST", `/api/p/${pid}/warmup/answer`, { lesson_id, card_id, choice }),
  guide: (pid: number) => req<{ units: GuideUnit[] }>("GET", `/api/p/${pid}/guide`),
  admin: {
    overview: () => req<Overview>("GET", "/api/admin/overview"),
    card: (pid: number, lid: string, card: string) => req<CardDetail>("GET", `/api/admin/card/${pid}/${lid}/${card}`),
    updateProfile: (pid: number, patch: { name?: string; unlock_all?: boolean; pin?: string; clear_pin?: boolean }) =>
      req("PATCH", `/api/admin/profiles/${pid}`, patch),
    deleteProfile: (pid: number) => req("DELETE", `/api/admin/profiles/${pid}`),
    saveSettings: (settings: { open_signup: boolean }) => req("POST", "/api/admin/settings", settings),
    changePassword: (current: string, password: string) => req("POST", "/api/admin/password", { current, password }),
    backup: () => req<BackupStatus & { ok: boolean }>("POST", "/api/admin/backup"),
    preview: (reset = false) => req<{ id: number }>("POST", `/api/admin/preview?reset=${reset}`),
    lessons: () => req<{ units: AdminUnit[] }>("GET", "/api/admin/lessons"),
    lesson: (lid: string) => req<LessonSource>("GET", `/api/admin/lessons/${lid}`),
    checkLesson: (lid: string, source: string, run: boolean) =>
      req<LessonCheck>("POST", `/api/admin/lessons/${lid}/check?run=${run}`, { source }),
    publishLesson: (lid: string, source: string) => req<LessonCheck>("PUT", `/api/admin/lessons/${lid}`, { source }),
    resetLesson: (lid: string) => req("DELETE", `/api/admin/lessons/${lid}`),
  },
};

// Browser storage can be unavailable, for example in private windows, so these never throw.
export const store = {
  get(key: string): string | null {
    try {
      return localStorage.getItem(key);
    } catch {
      return null;
    }
  },
  set(key: string, value: string) {
    try {
      localStorage.setItem(key, value);
    } catch {
      /* ignore */
    }
  },
  remove(key: string) {
    try {
      localStorage.removeItem(key);
    } catch {
      /* ignore */
    }
  },
};
