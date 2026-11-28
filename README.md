# CampusFest Growth Center

**A growth console for a college festival's attendee campaign, with an AI analyst that only answers from the data.**

**Live app:** https://campusfest-growth-center-silk.vercel.app

*RISA Labs, Growth APM assignment · Challenge A (attendee growth), Bengaluru · Nandan Surya Rudrapati, AE23B028*

---

## What it does

The brief asks for a working dashboard, a campaign and task manager that persists, and an embedded AI chatbot grounded in the data. The app covers that as one loop, **measure → diagnose → decide → act**, which mirrors RISA's *ingest → insight → action* idea.

| Brief | Where it lives in the app |
|---|---|
| **Measure** | **Overview**: funnel (identified → registered → confirmed → visited), KPIs against the target in force, cost per visitor by campaign, budget against plan. A date slider replays the campaign as of any day, with no later outcome leaking into an earlier date. |
| **Diagnose** | Rule flags for expensive campaigns, show-rate leaks, budget overrun, pacing and confirmation backlog. Each flag shows its owner, the rule and the numbers behind it. |
| **Decide** | Projected outcome at event start (two methods), budget what-ifs, the 2026 plan's weekly review and scale/change/stop scorecard. Estimates are labelled as estimates. |
| **Manage campaigns and tasks** | Edit owner, status and budget; log spend; add target versions and campaigns; create, assign and close tasks. Everything is stored in Supabase with an audit trail and **Undo**, and every edit recomputes the analytics. |
| **Grounded AI chatbot** | **Ask the analyst**: answers by calling 20 deterministic tools over the live data, cites every number, says plainly when the data can't answer, and drafts tasks that only you can confirm. |

Every number on screen and in chat is a **fact**. Click it (dotted underline) to see its id, definition, filters, as-of date, source and evidence class (observed, derived, plan or estimate).

## Try it in 2 minutes

1. Open the [live app](https://campusfest-growth-center-silk.vercel.app) and type your name in **You:** (used for the audit trail).
2. Open **Ask the analyst** and click the four **Demo workflow** chips in order:
   1. *"What needs attention right now, and who owns it?"* It runs `diagnose` and lists each flag with its owner and evidence.
   2. *"Of the campaigns flagged for cost, which is the most expensive per visitor, and how much more is that than Student Referrals?"* Creator Partners at ₹337.14 per visitor against ₹69.09; the gap comes from the `calculate` tool, not the model's head.
   3. *"Make that a task for its owner to cut spend, due 15 Dec 2026."* "That" and "its owner" are resolved from earlier turns. A draft card appears; press **Confirm**.
   4. Open **Tasks**: the task is there, and the flag on **Overview** now shows it. Refresh or open another browser: it persists.
3. Ask *"Which colleges did our visitors come from?"* The data doesn't hold that, so the copilot says so first, cites limitation L4, and offers the closest question it can answer.
4. **Tool explorer** runs the same read-only tools the copilot uses, so you can check any answer yourself.

## How the copilot stays grounded

The model is **not trained or fine-tuned on the dataset**. It cannot know a number by itself.

- **Tools, not memory.** 18 read-only tools and 2 draft-only tools compute every metric from fixed definitions in [`app/core/growth_data.py`](app/core/growth_data.py) and return facts with ids. The model must put the id after each number.
- **Grounding guard.** After each reply, every number in the text is matched against facts returned in that conversation ([`app/core/guard.py`](app/core/guard.py)). An unsourced number sends the model back once to fetch or remove it; if it is still unsourced the reply is badged **unverified**. Made-up fact ids are rejected.
- **No mental arithmetic.** Gaps, shares and what-ifs go through `calculate`, which evaluates a formula over cited fact ids and returns a new derived fact.
- **Honest about gaps.** A limitations catalogue (L1 to L13) lists what the data lacks: college names, demographics, unique reach, causal attribution, untracked 2026 KPIs, weather and other outside factors.
- **Confirm before write.** The model has no tool that saves anything. `propose_task` validates owner, campaign, due date and fact ids, then stores a draft that expires in 15 minutes. Only a person pressing **Confirm** creates the task, and a draft can be claimed only once.
- **Live data.** Every tool result carries the data version, so an upload or an edit changes the very next answer.
- **Privacy.** The copilot never sees `person_name`; it answers about groups, and its SQL tool reads name-free views.

<details>
<summary><b>The 20 tools</b></summary>

| Tool | Returns |
|---|---|
| `describe_data` | definitions, campaigns, targets, ingest report, limitations, app changes, active dataset |
| `get_metrics` | any metric by total, campaign, channel or owner, as of any date |
| `get_funnel` | identified → registered → confirmed → visited, with conversion and the biggest drop |
| `compare_to_target` | actuals vs the target version in force on that date |
| `get_trend` | registrations, identified people, spend or verified visitors by day, week or month |
| `diagnose` | rule flags with owners and the rules used |
| `engagement_signal` | show rate with vs without an engagement event, sample sizes, z-test and a within-channel check |
| `what_if_reallocate` | estimated effect of moving budget between campaigns, with assumptions |
| `project_outcome` | estimated visitors at event start (flat 14-day pace and 2025 curve), or the actual after the event |
| `get_plan`, `weekly_review`, `idea_scorecard`, `metric_ladder`, `sla_status`, `budget_vs_plan` | the 2026 plan from the strategy deck and how the data tracks against it |
| `run_sql` | read-only SELECT over name-free views, 200-row cap |
| `calculate` | exact arithmetic over cited facts, returned as a derived fact with its formula |
| `list_tasks` | tasks, filtered |
| `propose_task`, `propose_task_update` | a draft the user must confirm |

</details>

## Architecture

```
 Browser: dashboard · campaign & task manager · chat panel   (app/public/index.html)
    │
    ▼
 Vercel: one Python (FastAPI) function                       (app/main.py)
    ├─ engine.py ── chat loop ──► llm.py ──► Google Gemini (OpenAI-compatible endpoint)
    │                   ▲  tool calls / results (facts with ids)
    ├─ core/tools.py ◄──┘  20 deterministic tools over an as-of snapshot
    ├─ core/growth_data.py  ingest, de-duplication, metric definitions
    ├─ core/guard.py        checks every number in a reply against cited facts
    └─ backend.py ──► Supabase Postgres (private gc schema, gc_* security-definer RPCs)
                      datasets · edit log · tasks · drafts · audit log · conversations
```

| Layer | Choice | Why |
|---|---|---|
| App | FastAPI as a single Vercel Python function, plus a single-file UI in `app/public/` | The dashboard and the copilot use the same tested Python tool layer, so they can never disagree. |
| LLM | **Google Gemini** via `GOOGLE_GENERATIVE_AI_API_KEY` (free AI Studio key). Default chain `gemini-3.5-flash-lite` → `gemini-3.1-flash-lite` → `gemini-flash-lite-latest`, falling back when a model is busy. Vercel AI Gateway (Claude) works as an alternative when no Google key is set. | Free tier with no card. The key lives only in a server-side env var. The lite models answered in about a second on the free tier. |
| Storage | **Supabase** Postgres | Tables sit in a private `gc` schema with row-level security on and no policies; the app reaches them only through `gc_*` functions with a server-side key. Without Supabase env vars the app falls back to local SQLite. |

Data flow: the active xlsx (the original, fetched from the assignment's Drive link and SHA-256 checked, or an uploaded changed copy) plus the edit log is de-duplicated, read as an as-of snapshot, and passed to the tools, which feed both the dashboard JSON and the copilot. The full design note is [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md); where it differs (it plans Next.js and a signed-in Confirm), this README describes what was built.

## Uploading changed data

1. Go to **Data & changes** and press **Download active file** to get the exact format.
2. Edit it, keeping the original nine sheets (Event, Targets, Campaigns, Daily Marketing, People, Interest and Engagement, Registrations, Registration History, Check-ins) and their column names.
3. Upload it. The file is validated and de-duplicated, an ingest report is shown, and the dashboard, tools and copilot all switch to it at once.
4. A file that doesn't fit is rejected with the reason. **Reset to the original data** switches back at any time, and **Download original** returns the byte-identical assignment file (`/api/dataset/original.xlsx`).

## Run locally

```bash
cd app
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt uvicorn
cp ../.env.example .env        # fill in GOOGLE_GENERATIVE_AI_API_KEY at least
set -a && source .env && set +a
uvicorn main:app --port 8765
```

Open http://localhost:8765. Without `SUPABASE_URL` and `SUPABASE_KEY` the app stores everything in a local SQLite file. Without `GC_SEED_XLSX` it downloads the original dataset on first start.

## Deploy (Vercel + Supabase)

1. **Supabase:** create a project and run [`app/supabase/migration.sql`](app/supabase/migration.sql) in the SQL editor. (`fix_01_safeupdate.sql` is only for databases created before that fix; the migration already includes it.)
2. **Vercel:** import this repo and set **Root Directory** to `app`. Vercel detects the Python function from `main.py` (see `vercel.json`) and serves `public/` from its CDN.
3. **Environment variables** (Production): `GOOGLE_GENERATIVE_AI_API_KEY`, `SUPABASE_URL`, `SUPABASE_KEY`, and optionally `GEMINI_MODELS` and `CHAT_DAILY_LIMIT`. See [`.env.example`](.env.example). Redeploy after changing env vars.
4. Open `/api/health`; it should report `storage: supabase`. The first request seeds the original dataset.

No secret is committed to this repo. Keys are read only from environment variables on the server.

## Test results

| Suite | Result | Report |
|---|---|---|
| Tool layer vs independent pandas calculations | **60 / 60** pass | [`docs/TEST_BANK.md`](docs/TEST_BANK.md) |
| Stress test on 33 changed datasets (budget cut, spend spike, new campaign, duplicate re-import, junk scans, mass cancellations, reused ids…) | **1,848 / 1,848** pass | [`docs/STRESS_TEST.md`](docs/STRESS_TEST.md) |
| Projection backtest using only data visible on 1 Mar 2025 | 1,925 to 1,942 projected vs **1,925** actual registered visitors | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| Live copilot on the deployed app | **11 / 11** pass, every reply passed the grounding guard, 2 to 10 s per reply | [`docs/LIVE_TEST.md`](docs/LIVE_TEST.md) |
| Live uploads through the real Upload path | **4 / 4** bad files rejected, **11 / 11** checks pass on 5 changed datasets | [`docs/UPLOAD_TEST.md`](docs/UPLOAD_TEST.md) |
| Live round 2: 48 unseen questions (Hinglish, typos, calculations, can't-answer questions, follow-up chains) plus persistence | 41 / 48 first pass; all 7 failures fixed and passing on the final deploy; persistence 5 / 5 | [`docs/LIVE_TEST_2.md`](docs/LIVE_TEST_2.md) |

Re-run the offline suites. `--export` writes the 13 named changed datasets as xlsx files you can upload to the app (`stress_data/` is git-ignored):

```bash
pip install pandas openpyxl
python3 -I prototype/run_tests.py "Attendee Dataset.xlsx" --md docs/TEST_BANK.md
python3 -I prototype/stress_test.py "Attendee Dataset.xlsx" --md docs/STRESS_TEST.md --export stress_data
```

The live scripts (`prototype/live_*.py`) target `BASE` (default: the live URL).

## Repository layout

```
app/                 the deployed app (Vercel root directory)
  main.py            API routes and static UI serving
  engine.py          dataset seeding, snapshots, chat loop
  llm.py             Gemini provider (and AI Gateway fallback)
  extensions.py      calculate tool, trend periods, extra limitations
  backend.py         Supabase and SQLite storage
  core/              metric definitions, 20 tools, plan rules, grounding guard
  public/            single-file UI (index.html, extra.js)
  supabase/          database migration
  system_prompt.md   the copilot's system prompt
prototype/           reference implementation, test bank, stress test, live test scripts
docs/                architecture note and test reports
```

## Limitations

- **No sign-in.** This is a demo, so anyone with the link can edit, upload and confirm drafts. The name field is for the audit trail, not security. A real deployment would add Supabase Auth and check the user on Confirm.
- **2025 data, 2026 plan.** The dataset is the 2025 festival; plan checkpoints and budget lines come from the 2026 strategy deck, so plan views replay 2025 against the 2026 plan.
- **Untracked 2026 KPIs** (club-pass colleges, referral invites, WhatsApp replies, ambassador ids, shuttle bookings) return "cannot evaluate" with the field needed (L12).
- **Attribution is not causation** (L3). Projections and what-ifs are labelled estimates with their assumptions.
- **Cost guard:** a daily question cap (`CHAT_DAILY_LIMIT`, default 400), up to 10 tool steps per turn and 40 user turns per conversation.
