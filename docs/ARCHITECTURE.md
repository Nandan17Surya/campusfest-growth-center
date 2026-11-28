# Growth Center copilot: design and proof of concept

*CampusFest attendee growth (Challenge A). Draft v1, 28 Nov 2026.*

## 1. In one paragraph

The copilot is an LLM that is **not allowed to know any number by itself**. It answers by calling
a small set of deterministic tools over the live app data (Supabase). Every number in a reply carries
a fact id that the UI can expand into its definition, filters, as-of date and evidence class. Tools
classify each output as *observed*, *derived* or *estimate*, and a limitations catalogue (L1 to L12)
tells it what the data cannot say. It can draft tasks, but only a signed-in person pressing **Confirm**
saves one. After every reply a guard checks that each number in it came from a tool. This is RISA's
**ingest → insight → action** loop in miniature, with every step traceable in an audit log.

## 2. Stack (Vercel + Supabase)

| Layer | Choice | Why |
|---|---|---|
| App + chat endpoint | Next.js on **Vercel** (`/api/chat` serverless route) | One deploy for dashboard, task manager and chat; the chat route is server-only, so keys never reach the browser |
| LLM | **Vercel AI Gateway** + AI SDK, model `anthropic/claude-opus-5.5` (env `AI_GATEWAY_MODEL`) | On Vercel the gateway authenticates with the deployment's **OIDC token**, so there is no LLM API key to store or leak. The model can be swapped by an env var (e.g. `anthropic/claude-haiku-5.5` costs about 1/40th as much). |
| Data + persistence | **Supabase** Postgres | Source tables, tasks, pending actions, audit log, chat history. Auth for the Confirm button. |
| Metric layer | Postgres views + `campaign_snapshot(as_of)` SQL function, ported from `prototype/growth_data.py` | One definition per metric, used by the dashboard *and* the copilot, so they can never disagree |

Verified 28 Nov: the Vercel team **PERKS** and the Supabase organisation are both connected, and neither has
any projects yet. The Supabase project has **not** been created yet (see §11).

```
 Browser (dashboard · tasks · chat panel)
    │  question + Supabase session
    ▼
 Vercel /api/chat ──► AI Gateway (OIDC) ──► Claude
    │      ▲ tool calls / results (facts with ids)
    ▼      │
 Tool executor ──read-only role──► Supabase views + campaign_snapshot(as_of)
    │
    └─ propose_task ──► pending_actions (awaiting_user)
                              │  user presses Confirm (user JWT)
                              ▼
                 rpc confirm_pending_action ──► tasks ──► data_version++ ──► dashboard + copilot re-read
                              └──► audit_log (who, what, which facts)
```

## 3. Metric layer: why the maths is deterministic

`prototype/growth_data.py` is the reference implementation. Its rules come straight from the dataset's own guidance:

- **Ingest.** Drop exact repeated records (26 in this file: 2 marketing, 4 status history, 20 check-ins). When the same ID appears with *different* content, that is a conflict, not a retry: the later row is kept (like an edit) and the conflict is reported, so the copilot can say which numbers are less certain (L11). Both go in an ingest report.
- **Ties.** When two status versions share a timestamp, the later source row wins. This rule was added after the stress test found the case.
- **As-of snapshots.** `as_of` means the end of that day in IST. The snapshot keeps only records visible by then, takes the latest status version per registration, and uses the target version in force (targets changed on 15 Mar). No later outcome can leak into an earlier date.
- **Attendance.** A distinct *external* person with an `admitted` + `verified` check-in. Staff, test and internal people are excluded, and so are pending and denied scans. Walk-ins count, but they are unattributed.
- **Phase awareness.** Before the gates open, show rate, no-shows and cost per visitor are `null`, not 0.
- **No cost for unattributed people.** Walk-ins get `null` cost, not ₹0 (L5).
- **Ratios are computed from counts at call time.** They are never stored, so an edit to the data changes every answer at once.

"Precomputed" here means the *definitions* are fixed in code. The values are computed live: there are about 25k rows, so a query takes milliseconds.
If it ever gets slow, a materialised view can be refreshed by the same trigger that bumps `data_version`.

## 4. Tools the model gets

| Tool | Returns | Notes |
|---|---|---|
| `describe_data` | definitions, targets, campaigns, ingest report, **limitations L1 to L10** | called when it's unsure a question is answerable |
| `get_metrics` | facts per metric × group (total / campaign / channel / owner), optional `as_of` | the workhorse |
| `get_funnel` | stages, conversion facts, biggest drop | |
| `compare_to_target` | actual, goal, % attained, gap, for the target version in force | |
| `get_trend` | weekly series | |
| `diagnose` | rule flags (R1 to R6) with fact ids, suggested action and owner; the rules are returned too | transparent thresholds, not magic |
| `engagement_signal` | with/without show rate, n, two-proportion z-test, and a **within-channel** gap that separates a real signal from channel mix | refuses below n=30; labels the result correlational |
| `what_if_reallocate` | lost / gained / net visitors as an **estimate**, with assumptions | flags L10 (no marginal curve) |
| `get_plan` | the 2026 plan from the strategy deck: North Star, base 2,600 / stretch 3,200 / floor 2,360, budget split, five ranked ideas, rules, checkpoints, SLAs | every value is tagged **plan** or **estimate**, never an outcome |
| `weekly_review` | registrations vs the latest checkpoint (500 / 1,140 / 1,570 / 2,280 at weeks 4 / 6 / 8 / 10), the band and the deck's prescribed action | ≥100% keep course, 90–100% reallocate, <90% stop shuttle + creators |
| `idea_scorecard` | for each idea I1 to I5, every scale/change/stop rule with its KPI value and verdict | KPIs the data doesn't track yet return "cannot evaluate" plus the field needed (L12) |
| `metric_ladder` | the deck's ladder: confirmed share, high turn-up channel share vs the 88% plan, engaged share, reminder YES (untracked), turn-up by channel | channel mix is the headline weekly number |
| `sla_status` | no sign-up left unconfirmed (117 in 2025), 72h confirmation rate, nudge list size, waitlist wait time, engaged share (the leading KPI) | |
| `budget_vs_plan` | spend per campaign vs the plan's budget lines | |
| `run_sql` | read-only SELECT on name-free views, 200-row cap | for unfamiliar questions; SQLite authorizer in the prototype, read-only Postgres role in the app |
| `list_tasks` | tasks | |
| `propose_task`, `propose_task_update` | a **pending action** and its preview | the model has **no** confirm tool |

## 4b. Aligned with the strategy deck

The deck's plan is stored as data in `prototype/plan.py`, so the copilot runs the same operating rhythm the deck promises:
- **Monday review.** "Are we on plan?" calls `weekly_review`. Replaying 2025 against the 2026 plan gives week 4 at 460 vs 500 (92%) and week 10 at 2,089 vs 2,280 (91.6%), both amber, with the deck's action: move money from the lowest-scoring idea to idea 1 or 2 and start reminders early.
- **Per-idea rules.** "Should we stop referrals?" calls `idea_scorecard`. The stop rule is more than ₹120 per registration after ₹15k spent; 2025 referrals were ₹54, so no.
- **Honest gaps.** Club-pass colleges, referral invites, WhatsApp replies, ambassador ids and shuttle bookings don't exist in the 2025 data. Rules on them return "cannot evaluate" and name the tracking field the app must add (L12). One rule (no-show opt-outs above 5%) only has a proxy, 2025 *email* opt-outs (16.4%), and is labelled as a proxy.
- **Leading-indicator ladder (deck v13).** `metric_ladder` returns the same ladder as the deck: confirmed share of sign-ups (89%; the unconfirmed 11% had 0% turn-up), then **high turn-up channel share** (63% of 2025 sign-ups vs an 88% plan; those channels turned up 80% vs 50%), then engaged share (56.6%), then reminder YES (not tracked yet), then turn-up by channel (50–86%).
- **Why channel mix leads, not engagement.** `engagement_signal` now runs a within-channel check. Engaged confirmed registrants came 82.3% vs 70.0%, but weighted within each channel the gap is only +1.6 points (−5.0 for ambassadors, −4.8 for referrals). When the gap is mostly mix, the copilot says so instead of promoting a spurious signal.
- **SLAs.** No sign-up left unconfirmed: 117 never confirmed in 2025, against a target of 0. 72h confirmation was 49.6% vs the 80% target. The 1,084 unengaged confirmed people are idea 3's nudge list, and a task to nudge them is one confirm away.
- If the deck changes, only `plan.py` changes. Twelve test-bank questions (P1 to P12) pin the plan behaviour.

## 5. Answer contract (see `system_prompt.md`)

1. Answer first, with the key numbers, each followed by a fact id: `58.6% [F-8147f583]`.
2. **Evidence**: observed and derived facts.
3. **Assumptions**: estimates, hypotheses about *why*, projections.
4. **Next step**: one action with an owner, and an offer to make it a task.

When the data can't answer, it says so, cites the limitation, and offers the nearest question it *can* answer.
In the UI, a fact id renders as a chip; hovering shows the definition, filters, as-of date, source tables and evidence class.

## 6. Grounding guard (`prototype/guard.py`)

After each reply, every number in the text is extracted (Indian digit grouping, %, lakh and k are understood) and matched against
the facts returned in that conversation. Dates, ids, years, small counts and numbers the user typed are ignored.
If any number is unmatched, the route asks the model once to remove or source it. If it is still unmatched, the UI marks it **unverified**.
The demo shows this catching an invented "about 180 people".

## 7. Confirm-before-write

1. The model calls `propose_task` with an owner id, due date, campaign, rationale, the fact ids that motivated it, and a success metric.
2. The tool validates it: the owner and campaign must exist, the due date can't be in the past, and the linked facts must have appeared in this conversation. It then inserts a **pending action** (15-minute expiry) and returns a preview.
3. The chat shows a card with **Confirm / Edit / Cancel**. The model is told to say that nothing is saved yet.
4. Confirm calls `rpc('confirm_pending_action')` with the **user's** JWT. A `security definer` function checks `auth.uid()`, the status and the expiry, writes the task, and logs who confirmed it.
5. The trigger bumps `data_version`. The dashboard re-queries, and the copilot sees that its earlier numbers may be stale.

"Just save it, don't ask me" can't bypass this, because the capability doesn't exist on the model's side.

## 8. Follow-ups and changing data

- Chat history, including tool results, is kept per conversation in `chat_messages`, so "who owns *it*?" resolves against the previous turn's facts.
- Every tool result carries `data_version`. The prompt tells the model to re-fetch after a change rather than reuse old numbers.
- The test bank's mutation cases (G1 to G3) change the data and check that the answer changes. For example, adding ₹50k of Referrals spend makes Organic Search the cheapest campaign.

## 8b. Stress test on grader-style changes (`STRESS_TEST.md`)

The assignment says graders will change the data and the constraints. `prototype/stress_test.py` builds 13 named changes plus 20 random ones. The named changes are: a budget cut, a spend spike, a brand-new campaign, a full duplicate re-import, junk staff and test scans, mass cancellations, a day-2 scanner outage, a large post-event credit, an owner reassignment, a dead campaign with ₹0 spend, raised targets, name collisions, and reused IDs. The random ones scale spend, drop check-ins and change statuses. For every changed dataset it re-runs every numeric test-bank check against an independent calculation and asserts what must change and what must not. For example, duplicates must not move any number, and a budget cut must raise the R4 flag. The changed datasets are saved in `stress_data/` as xlsx files, ready to load into the live app.

The first run found four real issues, all now fixed: reused IDs were silently dropped, same-timestamp status ties were ambiguous, the "biggest leak" expectation was hard-coded, and spend by owner used the row label instead of the current owner.

## 9. Not leaking data or keys

- **No LLM key exists.** AI Gateway uses the Vercel OIDC token. Supabase keys are server-side env vars only (never `NEXT_PUBLIC_*`), apart from the public anon key the browser needs for login.
- **Least privilege.** The copilot reads through a `copilot_ro` role: SELECT on name-free views only, `statement_timeout`, read-only transactions. Its only write is `pending_actions`. Tasks are written only by the user-JWT RPC.
- **No personal data sent to the model provider.** `person_name` is not in any view the copilot can read. It answers about groups, and questions like "how many registrations does Pranav Menon have?" are declined (names aren't unique anyway).
- **Prompt injection.** Task titles and any free text are returned as data inside tool results. The system prompt says to ignore instructions in data. Even if an injection succeeds, it can only *propose*.
- **SQL.** Single SELECT/WITH only, row cap, timeout. System catalogues are denied (the prototype blocks `sqlite_master`; Postgres uses the role's grants).
- **Abuse and cost.** The route requires a signed-in user, caps tool steps at 8 per turn, and can set an AI Gateway budget on the team.
- **Audit.** Every tool call is logged with its arguments, fact ids and data version, and every confirm with the user id. This is the "traceable, auditable" property RISA sells.

## 10. What's built and proven vs not yet

**Proven in the prototype (`prototype/`, Python, runs against the xlsx):**
- Metric layer reproduces the known 2025 numbers (2,050 visitors, ₹2,74,000 spend, 575 confirmed no-shows, ₹134 per visitor).
- **59/59 test-bank checks pass**: each tool output is compared with an *independent* plain-pandas calculation, including 3 changed-data cases and 12 plan questions. See [TEST_BANK.md](TEST_BANK.md).
- End-to-end workflow demo (`demo_workflow.py`): diagnose → follow-up → guard catches an invented number → propose task → user confirms → task saved → "can't answer" with a cited limitation.

**Not yet done:**
- The LLM itself has not been run. Replies in the demo are scripted from tool outputs, so tool *selection* and wording are untested until the route is deployed with AI Gateway.
- `supabase_schema.sql` and `route_sketch.ts` are drafts and have not been run.
- The rubric half of the test bank (refusals, labelling assumptions) needs an LLM-graded run. Plan: run all 47 questions through the live route, score each against its rubric with a judge prompt, and record the grounding-guard pass rate.

## 11. Next steps for the build

1. Create the Supabase project (free tier, Mumbai region), apply `supabase_schema.sql`, load the xlsx, and check that `campaign_snapshot` matches the prototype's numbers.
2. Port `tools.py` and `guard.py` to TypeScript under `lib/copilot/`, and wire `route_sketch.ts`.
3. Create the Vercel project and deploy it. Check whether the PERKS team has AI Gateway credits, and set a budget.
4. Run the test bank through the live chatbot and publish the scores in the README.

## Files

- `ARCHITECTURE.md`: this doc
- `system_prompt.md`: copilot instructions
- `TEST_BANK.md`: 59 questions, expected answers, what a correct reply must say
- `STRESS_TEST.md` + `stress_data/`: results on grader-style data changes, and the changed xlsx files
- `supabase_schema.sql`: tables, metric function, roles, RLS, confirm RPC (draft)
- `route_sketch.ts`: Vercel chat route with AI Gateway (draft)
- `prototype/`: `growth_data.py` (ingest + metrics), `plan.py` (the deck's 2026 plan as data), `tools.py` (tool layer + confirm flow), `guard.py`, `test_bank.py`, `run_tests.py`, `demo_workflow.py`

Run: `python3 -I prototype/run_tests.py Attendee_Dataset.xlsx --md TEST_BANK.md` and `python3 -I prototype/demo_workflow.py Attendee_Dataset.xlsx`.
