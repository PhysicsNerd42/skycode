# SkyCode

A self-hosted course that teaches Python through real weather. Learners start with `print()` and work up
to decoding airport reports, charting wind shear, analyzing 75 years of tornado records, and building
a daily rain forecast that runs on their own computer.

There are 60 short lessons and projects in 13 units. Learners write code in the browser, and each run
happens in its own locked-down container on your server. Set your ZIP code and the lessons use your
nearest airport's weather station, city and time zone.

![A learner's home page with the current weather, level, course progress and weekly recap](docs/images/home.png)

The screenshots use made-up learners.

## What learners get

| Feature | What it does |
|---|---|
| Lessons | Short explanations with runnable examples, then predict, fix and write-it-yourself exercises. Checks explain what went wrong in plain English. |
| Hints | Three per exercise, from a nudge to nearly the answer, then the solution. Using them costs a little XP. |
| Optional trig | The Trig & Wind unit and the hodograph lesson can be skipped. Later lessons supply the code they need from them. |
| Projects | One closes out almost every unit. The two biggest download as programs that run anywhere. |
| Playground | A free editor with saved files and NumPy, pandas, Matplotlib, SciPy, xarray and MetPy. |
| Field Guide | A searchable reference that fills in as lessons are finished. |
| Motivation | Levels that grow from a sunny day to a hurricane, streaks, badges, a daily warm-up and a certificate. |
| Live sky | The home page background follows the current weather at your station. |

It works on phones too, with an extra key row for the symbols that are hard to reach.

<img src="docs/images/lesson.png" width="560" alt="An exercise with its code, the chart it draws and passing checks">

## The admin area

Whoever sets up the server is the admin. At `/admin` you can:

- see each learner's progress and the exercises they're stuck on, with their latest code
- add a PIN to a profile, unlock every lesson, rename or delete it
- preview the whole course with every lesson open, without affecting anyone's progress
- edit any lesson in the browser

![The admin area showing a learner's progress and stuck exercises](docs/images/admin.png)

Lessons are YAML files, described in [lessons/README.md](lessons/README.md). Before an edit is published,
SkyCode runs the lesson: every solution has to pass its own tests and every starter has to fail them.
Edits are stored in your database, separately from the originals, so updates don't overwrite them and
you can go back to the original at any time.

![The lesson editor with YAML on the left and a live preview on the right](docs/images/editor.png)

## Install

You need a Linux server with [Docker Engine](https://docs.docker.com/engine/install/) and the compose plugin.

```bash
mkdir -p skycode/data && cd skycode
curl -fLO https://raw.githubusercontent.com/PhysicsNerd42/skycode/main/docker-compose.yml
curl -fL -o .env https://raw.githubusercontent.com/PhysicsNerd42/skycode/main/.env.example
```

Edit `.env`:

| Setting | Value |
|---|---|
| `RUNNER_TOKEN` | The output of `openssl rand -hex 24`. Required. |
| `SKYCODE_ZIP` | Your ZIP code. Without one, lessons use Oklahoma City. |
| `SKYCODE_STATION`, `SKYCODE_TZ` | Optional: choose the airport or time zone yourself. |
| `SKYCODE_ADMIN_USER` | The admin's username. The default is `admin`. |
| `SKYCODE_VERSION` | `latest`, or a release such as `0.1.0` to stay on it. |
| `SKYCODE_PORT` | The port to listen on. The default is 8080. |
| `PUID`, `PGID` | The user and group that own `./data`, if yours aren't 1000. |
| `SANDBOX_RUNTIME` | `runsc` if you install gVisor (see [Security](#security)). |

Then download the images and start it:

```bash
docker compose pull
docker compose up -d
docker compose logs web
```

The log shows a one-time setup code. Open `http://<server>:8080/admin`, enter the code and choose the
admin password. Learners start at `http://<server>:8080`.

After the first start, SkyCode spends a few minutes downloading your station's 30-year climate record in
the background. It's only needed when a learner downloads the final project.

SkyCode covers the 50 U.S. states, because it relies on National Weather Service data.

## Update, back up, restore

```bash
docker compose pull
docker compose up -d
```

Everything worth keeping is in `./data`. SkyCode backs up its database there every day and keeps the last
14 copies in `data/backups/`. Copy that folder somewhere else as part of your normal backups. To restore one:

```bash
docker compose stop web
cp data/backups/skycode-YYYY-MM-DD.db data/skycode.db
docker compose start web
```

If you forget the admin password:

```bash
docker compose exec web python -m app.reset_admin
docker compose restart web
docker compose logs web      # shows a new setup code
```

The `sandbox` service exits right after it starts. That's normal: it only downloads the image that learners'
code runs in. If you remove stopped containers and then prune images, run `docker compose up -d` to get it back.

## Security

SkyCode is made for a home or classroom network. It doesn't provide HTTPS, so put it behind a reverse
proxy or a VPN before using it over the internet.

- Each run gets a new container with no direct internet access, a read-only file system, no
  privileges, and limits on time, memory and processes. A proxy lets it reach a short list of weather APIs.
- The runner service controls Docker, which amounts to root on the host. It has no published ports, needs a
  token, and can't be reached from the sandbox.
- [gVisor](https://gvisor.dev/docs/user_guide/install/) adds a second layer between learners' code and your
  kernel. It's recommended if you don't know everyone using the server. Install it, then set `SANDBOX_RUNTIME=runsc`.
- The admin password and PINs are stored only as scrypt hashes, and repeated wrong guesses are locked out
  for a minute. A profile without a PIN can be opened by anyone who can reach the site.

## How it works

```
browser ──► web (FastAPI + React) ──► runner ──► one container per run
                                                    │
                        mockapi (practice API) ◄────┤
                        proxy (weather APIs) ◄──────┘
```

| Folder | Contents |
|---|---|
| `frontend/` | The React interface |
| `backend/` | Lessons, progress, sign-in and the admin area (FastAPI and SQLite) |
| `runner/` | Starts the sandboxes |
| `sandbox/` | The sandbox image, its test harness and the course datasets |
| `mockapi/` | A practice weather API with fixed answers |
| `proxy/` | The sandbox's internet allowlist |
| `lessons/` | The course |

## Development

You need Python 3.11 to 3.13 and Node.js 22 or newer.

```bash
scripts/dev-setup.sh
scripts/dev.sh               # http://localhost:5173
```

In development, code from lessons runs directly on your machine instead of in a container, so keep this server to yourself.

```bash
.venv/bin/python -m pytest backend/tests
.venv/bin/python scripts/validate_lessons.py                  # run every lesson's code
SKYCODE_ZIP=96813 .venv/bin/python scripts/validate_lessons.py   # as another location
```

To build and run the images from your own copy of the code:

```bash
docker compose -f docker-compose.yml -f docker-compose.build.yml up -d --build
```

To try the admin area with made-up learners, create a separate database with `scripts/demo_data.py`.

## Data sources

Tornado records are from the NOAA Storm Prediction Center and hurricane tracks from the National Hurricane
Center's HURDAT2. Airport history and station details are from the Iowa Environmental Mesonet, and ZIP code
locations from the U.S. Census Bureau. Live conditions come from the National Weather Service and
[Open-Meteo](https://open-meteo.com), which is free for non-commercial use.

The forecasts and storm checklists in the lessons are teaching tools. For safety decisions, follow the
National Weather Service.

## License

[MIT](LICENSE)
