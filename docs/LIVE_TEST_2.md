# Live test, round 2 (28 Nov 2026)

**Result: first pass 41 of 48 chat turns. The 7 failures were fixed in three small deploys, and on the final deploy all 7 pass. Across the re-runs, 20 of 21 re-asks passed (the 21 include 6 new questions aimed at the fixes). The one miss, the rain question after the first fix, led to the third fix and then passed twice. Persistence: 5 of 5. App checks: 4 of 4.**

Run against https://campusfest-growth-center-silk.vercel.app from a Vercel Sandbox, through the same HTTP endpoints the page uses (`/api/chat`, `/api/dataset`, `/api/campaigns`, `/api/tasks`). Script: `prototype/live_test_2.py` (questions and expected values) and `prototype/live_test_2_rerun.py`. Every expected value was computed separately with pandas from the original workbook, not taken from the app. A turn passes only if the expected numbers appear, the reply passes the grounding guard (every number traced to a fact), and I read the reply and it is right.

## What was asked

| Group | Turns | First pass | After fixes |
|---|---|---|---|
| Unfamiliar phrasing, Hinglish, typos ("kitne log register hue", "registrashun", "bth days") | 7 | 6 | 7 |
| Calculations (headroom, gap as % of goal, Feb vs Mar spend, referral share, cost-per-visitor gap, average spend, no-show %, ₹20k what-if) | 8 | 7 | 8 |
| Multi-step (worst vs best owner ratio, show-rate spread in points, registrations and gap on 20 Mar 2025) | 3 | 2 | 3 |
| Data can't answer (rain, colleges, sponsor ROI, gender, age, ticket revenue, 2024, names and phone numbers, causation) | 9 | 7 | 9 |
| Follow-up chains: 4 chains of 3 to 4 turns ("who owns that one?", "what if we doubled its spend", "make a task for her", "uska owner kaun hai?", "and two weeks later?", "difference between those two") | 13 | 13 | 13 |
| Changed data uploaded live: budget cut to ₹2,50,000 (S01), Community Groups spend and check-ins zeroed (S10), new Hostel Pop-ups campaign C08 (S03) | 7 | 6 | 7 |
| Bot answer after a campaign edit made in the app | 1 | 1 | 1 |
| **Total** | **48** | **41** | **48** |

Examples of correct answers: the cheapest campaign per visitor is Student Referrals at ₹69.09, and doubling its spend to ₹38,000 gives about 550 visitors (labelled an estimate). After the budget-cut upload, the bot says the campaign is ₹24,000 over a ₹2,50,000 budget, and that on 20 Mar 2025 the budget in force was ₹3,00,000. With C07 zeroed, it says cost per visitor can't be computed (0 visitors) instead of dividing by zero.

## The 7 failures and the fixes

| # | Question | What went wrong | Fix |
|---|---|---|---|
| 1 | "Jan se Apr tak har mahine kitne registrations aaye?" | Used raw SQL and counted internal people: March 1,263 instead of 1,223 | `get_trend` now takes `period` day, week or month, from the same de-duplicated external-only data as every other metric |
| 2 | "Did the rain on day 1 hurt turnout?" | Said it has no weather data, but quoted 1,945 check-in rows for day 1 (the right figure is 1,430 people) and cited the wrong limitation | Per-day visitor counts in `get_trend`; SQL views now carry `person_type` and the tool lists every column; new limitation L13 (weather and other outside factors); the prompt says to state the limitation in the first sentence |
| 3 | "How much ticket revenue did the fest make?" | Correct refusal (L4) but cited a made-up fact id `[F-001]` | The grounding guard now rejects any cited fact id that no tool returned |
| 4 | "On average how much did each campaign spend?" | Right number (₹39,142.86) but marked unverified, and first averaged in the empty "unattributed" bucket | Guard bug: numbers like `39,142.86` were split at the decimal point. Fixed. Prompt: leave out the unattributed bucket when averaging |
| 5 | "...registrations on 20 March 2025, and how far from the goal?" | Right answer (1,778, 1,422 short) but marked unverified | Guard bug: a negative like `-1,422` was read as `422`. Fixed |
| 6 | "By how many registrations did we miss the goal, and what % of the goal is that?" | Gave 87.5% attained, not the 12.5% asked for | Prompt: answer the exact quantity asked (gap ÷ goal) |
| 7 | (after the budget-cut upload) "Why is that different from what the dashboard said yesterday?" | Right explanation, but the old ₹3,00,000 budget had no fact behind it | `describe_data` now returns every target version's goals as citable facts |

The test bank still passes 60 of 60 after the guard change.

## Persistence (fresh session)

A campaign edit (Paid Social C02: owner to Dev Malhotra, status paused) and a task (created, then set to in progress) were made through the app's endpoints. A new client with no shared state then read them back:

- C02 owner persisted as T06: pass
- C02 status persisted as paused: pass
- Analytics moved: Dev Malhotra's spend went to ₹1,12,000: pass
- Task persisted as in progress: pass
- The bot, asked "which owner controls the most spend now?", answered Dev Malhotra with ₹1,12,000: pass

The edit was then undone from the edit log, and the spend went back.

## App checks

- The page shows the Demo workflow chips: pass
- The page says the bot is not trained on the data and reads it through tools: pass
- **Download original** is there, returns 200, and the file is byte-identical to the assignment workbook (SHA-256 `d63f3e013e9a…`): pass
- After every changed-data round the app was switched back to the original: pass

## Deploys

`dpl_49MZAqLe3VvfUcC8BWCF6dLdvAfT` (download, demo workflow, calculate tool), then the fixes in `dpl_HgWEm58pZSD6VRJAqvnzxukZrXJd`, `dpl_FbMQLngVLqg6NwyZqsLHcDi9B2gc` and `dpl_2FqdARKXjqbNH17x7iCz4akiqnA6` (live). Each one's file hashes were checked against the local files.

## Cleanup

All test leftovers were deleted on 28 Nov 2026: tasks T-0001 and T-0006, the inactive test uploads, the undone test edit and 2 old drafts. The app now holds only the original dataset (active), no edits, and tasks T-0002 to T-0005, which someone else made in the app.
