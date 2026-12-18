# Writing lessons

`units.yaml` lists units in order. Each lesson is `lessons/<unit>/<lesson-id>.yaml`.
`optional: true`, on a unit or a lesson, lets learners skip it: it doesn't lock anything after it and isn't
needed for the certificate. Later lessons must supply any code they need from it.
A unit with `coming_soon: true` shows on the storm track but has no lessons yet.

## Lesson file

```yaml
title: Wind Chill
summary: One line shown on the home screen.
minutes: 7
cards:
  - id: c1
    type: hook        # story / motivation. Optional `emoji`
  - id: c2
    type: concept     # explanation; `code` makes a runnable example
  - id: c3
    type: predict     # multiple choice about what code prints
  - id: c4
    type: fix         # broken `starter` code to repair
  - id: c5
    type: write       # write code from a `starter`
  - id: c6
    type: challenge   # optional bonus (doesn't block finishing)
  - id: c7
    type: project     # big "putting it together" exercise (see Projects below)
```

Every card has a `title`, a `body` (Markdown) and an `id` that's unique within the lesson. Learners'
progress is stored under the ID, so cards can be moved, added and removed freely, but never change an
existing ID or reuse an old one.

## Location placeholders

Lessons follow the server's home weather station. Use these anywhere in a lesson, including code and tests:

| Placeholder | Example (KOKC) |
|---|---|
| `{{station}}`, `{{iem_id}}` | KOKC, OKC |
| `{{city}}`, `{{state}}`, `{{airport}}` | Oklahoma City, OK, the airport's full name |
| `{{lat}}`, `{{lon}}`, `{{lon_text}}` | 35.39, -97.6, and the longitude with a typographic minus sign |
| `{{tz}}`, `{{tz_name}}`, `{{tz_abbr}}`, `{{utc_offset}}` | America/Chicago, Central, CST, 6 (hours behind UTC) |
| `{{local:17}}`, `{{clock:17}}` | 17Z in local standard time: 11, and 11 AM |
| `{{minus:2}}`, `{{minus_text:2}}`, `{{behind:2}}` | 2 − offset without wrapping: -4 for code, −4 for text, and 4 |
| `{{near_station}}`, `{{far_station}}` | two comparison stations, always in other states (also `_state`, `_city`, `_area`) |
| `{{far_counties}}`, `{{quiet_state}}` | the counties in the practice Tornado Warning, and a state with no practice alerts |

Put quotes around a YAML value that starts with a placeholder.

**predict**: `code`, `choices` (list), `answer` (0-based index), `explain` (shown when correct).

**fix / write / challenge**: `starter`, `solution`, exactly 3 `hints` (nudge → pointer → near-solution),
and `tests`:

```yaml
tests:
  - name: wind_chill(20, 15) ≈ 6.2          # shown to the learner as a checklist item
    check: |
      assert approx(wind_chill(20, 15), 6.22), "Message shown when it fails"
```

Test code runs after the learner's code, with access to all of their variables and functions plus:

| Name | Meaning |
|---|---|
| `output` | everything the learner printed |
| `lines` | printed lines, stripped, without blank lines |
| `code` | the learner's source text |
| `calls` | set of function names their code calls |
| `approx(a, b, tol=0.05)` | float comparison |
| `plots` | one dict per matplotlib figure: `{"suptitle", "axes": [{"title", "xlabel", "ylabel", "lines": [{"x", "y", "label", "color", "marker", "linestyle"}], "bars": [{"heights", "widths", "label"}], "scatters": [{"x", "y", "label"}], "legend", "xlim", "ylim", "aspect", "grid"}]}` |

## Projects

A project is a lesson file with `kind: project`, listed last in its unit's `lessons`. It usually has a
`hook` (the mission brief) and one `project` card, plus an optional `challenge` stretch goal. A
`project` card works like `write`, but the editor is large, the test names show above it as
"Mission objectives", and the starter should be mostly `#` comments that describe each section.
Projects give 60 XP plus a 25 XP completion bonus, and they gate the next unit like any lesson.

Default XP: predict 5, fix 10, write 15, challenge 20, project 60 (override with `xp:`). Each hint costs 30%
(floor 25%). Looking at the solution gives 0 XP.

Run `python scripts/validate_lessons.py` after editing; set `SKYCODE_ZIP` to check another location. The
admin area's editor runs the same checks before it publishes. Quote any YAML value that contains `: `.

## Data files

Files in `sandbox/data/` are linked into the folder learner code runs in, so `pd.read_csv("ok_tornadoes.csv")`
works as it would on a learner's own computer. Rebuild them from NOAA's newest releases with
`scripts/build_data.py` (tornadoes, hurricanes), `scripts/build_station_days.py` (Unit 12's 30 years of
New York LaGuardia days, from the Iowa Environmental Mesonet), and `scripts/make_samples.py` (the practice
files for the capstone and the Forecast Lab project). They're also downloadable at `/api/data/<name>`.

## Capstones and multi-step programs

`kind: capstone` works like a project (but gives a 100 XP bonus and the "Shipped It" badge). Extra
card fields:

| Field | Effect |
|---|---|
| `milestone: 3` | label the card "Milestone 3" |
| `continues: true` | the editor starts with the previous exercise card's code, with this card's `starter` appended |
| `as_module: true` | ✓ Check runs the code with `__name__ == "student_code"`, so `if __name__ == "__main__":` blocks don't run. Tests call functions directly. |
| `download: <lesson id>` | show a "Download the program" button for that lesson's export |

A lesson-level `export:` block (`card` is a card ID, plus `folder`, `filename`, `requirements`, `data`, `readme`) lets
learners download their last checked code from that card as a zip with `requirements.txt`, a README,
and data files (`/api/p/<pid>/export/<lesson id>`).

## Field Guide

`lessons/guide.yaml` is the cheat sheet behind the 📖 Field Guide. Each block names a `lesson` and its
`entries` (`title`, Markdown `body`); entries appear once that lesson is finished. Add an entry when a
new lesson teaches a new tool or formula, and write formulas exactly as the lesson does.

