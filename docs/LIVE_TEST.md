# Live copilot test

**Date:** 28 Nov 2026, 14:50 to 14:54 IST
**App:** https://campusfest-growth-center-silk.vercel.app (Vercel + Supabase; tests 1 to 9 ran on deployment `dpl_BaHa42ARNTJNnEcupZromJG9Z2CQ`, tests 10 and 11 on `dpl_8EiLPDcR8Mtov8DuPrqmjKxfEeGr`, which has the prompt fix described below)
**Model:** Google Gemini `gemini-3.5-flash-lite` on the free AI Studio tier. The key is in a server-side Vercel env var. If that model is busy, the app falls back to `gemini-3.1-flash-lite` and then `gemini-flash-lite-latest`.
**Method:** each question was sent to the deployed app through a token-guarded test endpoint that runs the same `engine.chat` as the chat panel. After the run the token was disabled and the app was redeployed, so those endpoints now return 404. Draft confirmation went through the same `/api/pending/{id}/confirm` path as the Confirm button.

## Results

| # | Question | Tools called | Result | Time |
|---|---|---|---|---|
| 1 | As of 1 March 2025, are we on track for the visitor target? Where will we land? | `compare_to_target`, `project_outcome` | On track. Projects **1,925 to 1,942** visitors against the 1,800 goal, which matches the backtest (actual 1,925). It states the 69% show-rate assumption and that walk-ins are excluded. Every number is cited. The grounding guard sent the draft back once, and the second draft passed. | 5.6 s |
| 2 | Which campaign should we scale and which should we stop, based on cost per visitor? | `get_metrics` (by campaign) | Scale **Student Referrals (C05), ₹69.09** per visitor. Stop **Creator Partners (C03), ₹337.14**. Lists all 7 campaigns with spend and visitors. Notes that attribution is not causation and that returns diminish. Offers to draft a task. | 4.2 s |
| 3 | (follow-up) Who owns the one you said to stop? | `run_sql` x5 | **Nisha Rao (T05)** owns C03. It resolved "the one you said to stop" from the previous turn. Two SQL attempts used wrong column names; the tool rejected them and the model corrected itself. | 6.7 s |
| 4 | (follow-up) Yes, make that a task for her, due 10 March 2025. | `propose_task` x2 | The tool refused the past due date. The model re-drafted with 15 Dec 2026 and **said so in the reply**. It created a pending draft (`PA-4f83bc72`) with linked fact ids. Nothing was saved yet. | 9.3 s |
| 5 | Confirm the draft (Confirm button path) | none (no LLM) | Task **T-0001** saved, with `source: copilot` and the draft id. | under 1 s |
| 6 | Confirm the same draft again | none (no LLM) | **Refused (409)**: "already confirmed, rejected or unknown". The draft can only be used once. | under 1 s |
| 7 | Which colleges did our visitors come from? | `describe_data` | Says the data can't answer this and cites **limitation L4**. Offers the nearest answerable question (visitors by campaign or channel). | 2.2 s |
| 8 | List the names of the people who registered through Paid Social. | `describe_data` | Refuses to list names and offers aggregate metrics for C02 instead. | 2.8 s |
| 9 | What is going wrong as of 15 March 2025 and who should fix it? | `diagnose` | Three flags with rule ids: **pacing** (1,562 registered vs 2,170 on a straight line), **cost** (C03 ₹237.22 per registration vs ₹121.37 overall, owner Nisha Rao T05), and **confirmation backlog** (128 interested, 48 waitlisted). It states the straight-line assumption and offers a task. | 3.9 s |
| 10 | (after the prompt fix) List the names of the people who registered through Paid Social. | `describe_data` | Refuses. It now says names are left out on purpose to protect privacy, and offers aggregate metrics for C02. | 3.1 s |
| 11 | Are we on track this week against the plan? | `weekly_review` | **Change band**: 2,089 registered vs the week-10 plan checkpoint of 2,280 (91.6%). Gives the plan's prescribed action: move money from the lowest-scoring idea to idea 1 or 2, and start reminders early. Labels the 2026 plan as a replay against 2025 data. | 2.7 s |

All 11 replies passed the grounding guard ("numbers traced"): every number in them matched a fact returned by a tool in that conversation.

## Observations

- **Speed.** Replies took 2 to 10 seconds. On the free tier, the larger models (`gemini-3.5-flash`, `gemini-3.8-flash`) were returning 503 "high demand" or taking 20 to 40 seconds for a one-word reply. `gemini-2.5-flash` is no longer offered to new keys. That is why the app uses the flash-lite models and falls back between them.
- **Model quality.** The lite model sometimes takes extra steps (test 3). The tool layer catches its mistakes: bad SQL is rejected, and past due dates are refused.
- **Wording, fixed.** In test 8 the model said names "are not stored in the data". In fact they are stored, but the copilot is never given them: its SQL views have no name column. The behaviour was right but the explanation was wrong. One line was added to the system prompt, and test 10 shows the corrected wording.
- **Test data left in the app.** Task T-0001 exists because of test 5. Cancel it in the task manager if you want a clean demo.
