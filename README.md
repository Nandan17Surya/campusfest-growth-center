# CampusFest Growth Center

**A growth plan for a college festival, and a working app to run it: a dashboard, a campaign and task manager, and an AI analyst that only answers from the data.**

**Live app:** https://campusfest-growth-center-dvvn6meev-perks5.vercel.app
**Strategy deck (3 slides):** [`strategy/CampusFest_Strategy.pdf`](strategy/CampusFest_Strategy.pdf)

*RISA Labs, Growth APM assignment · Challenge A (attendee growth) · Bengaluru · Nandan Surya Rudrapati, AE23B028*

---

## Contents

1. [The short version](#1-the-short-version)
2. [How I worked: the principles](#2-how-i-worked-the-principles)
3. [Why Challenge A](#3-why-challenge-a)
4. [Why Bengaluru](#4-why-bengaluru)
5. [What the 2025 data says](#5-what-the-2025-data-says)
6. [The model: from first principles to a number](#6-the-model-from-first-principles-to-a-number)
7. [The targets: 2,600 base, 3,200 stretch, 2,360 worst case](#7-the-targets-2600-base-3200-stretch-2360-worst-case)
8. [The five bets, and what I cut](#8-the-five-bets-and-what-i-cut)
9. [How we will know it is working: the weekly loop](#9-how-we-will-know-it-is-working-the-weekly-loop)
10. [Why the plan and the app look like RISA's BOSS console](#10-why-the-plan-and-the-app-look-like-risas-boss-console)
11. [The app: what it does](#11-the-app-what-it-does)
12. [The app: why it is built this way](#12-the-app-why-it-is-built-this-way)
13. [Testing, and what it proved](#13-testing-and-what-it-proved)
14. [Limitations and honest caveats](#14-limitations-and-honest-caveats)
15. [Run, deploy and upload data](#15-run-deploy-and-upload-data)
16. [Repository layout](#16-repository-layout)
17. [Sources](#17-sources)

Throughout, numbers carry a tag, the same as in the deck:
**D** = computed from the 2025 Attendee Dataset · **A** = my assumption · **S** = an outside source (listed in [section 17](#17-sources)).

---

## 1. The short version

- **One goal.** The North Star is *people who actually turn up*: attendees = registrations × share who turn up + walk-ins, kept within a set cost per attendee.
- **Where 2025 ended.** 2,050 attendees against a 2,200 goal, for ₹2.74L, which is ₹134 per attendee **D**.
- **2026 target: 2,600** (+27%) on a ₹3.0L budget (the same as 2025's budget) and the same 4-person team, at ₹115 per attendee. **Stretch: 3,200** with ₹70k from sponsors. **Worst case: 2,360**, which still beats 2025 and its goal.
- **The main insight.** Growth comes from getting registered people to actually come, not from buying more ads. Paid ads and influencers took 56% of the 2025 budget but brought 25% of attendees, and only half of their sign-ups turned up **D**. College tie-ups and referrals brought attendees at ₹69–81 each, against ₹274–337 for paid ads and influencers **D**.
- **The plan.** Five ranked bets, led by an Inter-college Squad League and "Bring 3" referrals, which together bring 71% of the gain.
- **The steering.** A Monday check against pre-agreed go / adjust / stop rules, using early signals that I tested on 2025 data. Replayed on 2025, the rule would have raised the alarm 8 weeks before the fest.
- **The app.** A live console that does the measuring, diagnosing and task tracking, with an AI analyst that cannot make up a number and cannot save anything without a person pressing Confirm.

---

## 2. How I worked: the principles

These are the rules I held myself to. Most of the decisions below follow from them.

1. **Start from the one number that matters.** The festival's value is people in the hall, not impressions or registrations. So every idea is judged by *extra attendees*, and every channel by *cost per attendee*, not cost per click or per sign-up.
2. **Reason from first principles, then check against the data.** Attendance breaks down into a chain: students nearby → share we reach → share who show interest → share who register → share who turn up. I improve the weakest link in that chain, and I check each link against what actually happened in 2025.
3. **Back every claim.** Each number is tagged as data (D), assumption (A) or source (S). Where I guessed, I say so, say why, and show what happens if the guess is wrong.
4. **Build a model that can reproduce the past before trusting it with the future.** Fed 2025's spending, the model gives back 2025's exact result (3,500 interested, 2,800 registered, 2,050 attendees). Only then did I use it for 2026.
5. **Be conservative where it matters.** The cost of growing a channel isn't in the data, so I doubled my first guess (+30% → +60%). I commit to 2,600 even though the model says 2,658. The worst case is computed, not hand-waved.
6. **Decide in advance what would change my mind.** Every bet has an early signal and written "do more / adjust / stop" thresholds, so a Monday meeting is a check, not a debate.
7. **Correlation is not a plan.** When a signal looked strong (brochure downloads), I tested whether it held within a channel. It mostly didn't, so I didn't build the plan on it.
8. **Same team, better system.** The plan doesn't hire. It moves money to where sign-ups turn up, plugs leaks, and makes the weekly decision faster.
9. **AI should be grounded, traceable and supervised.** The assistant reads the data through fixed calculators, shows where each number came from, says when the data can't answer, and only drafts actions for a human to approve.

---

## 3. Why Challenge A

The brief offered more than one challenge. I chose **attendee growth** because:

- **It is the outcome everything else depends on.** Sponsors pay for footfall, and the festival's reputation is the crowd. Growing attendees makes every other goal easier.
- **The dataset is built for it.** It holds the whole funnel, from marketing spend through interest, registration, status history and check-ins, at person level. That means every claim in the plan can be tested, not just asserted.
- **It has a clear, measurable North Star.** Verified attendees can be counted exactly, which makes the weekly loop and the AI analyst honest: there is a right answer to check against.

---

## 4. Why Bengaluru

**The first-principles view:** attendance = students nearby × share we reach × share who sign up and come. The last two depend on our execution. The first depends on the city. So I picked the city with the most students within reach of a venue.

| | Bengaluru | Hyderabad | Chennai |
|---|---|---|---|
| Colleges in the district(s) | **1,106**, #1 in India **S1** | 840 (Hyderabad + Rangareddi) **S2** | under 326 (not in the top 10) **S2** |
| Colleges per lakh people aged 18–23 (state) | **66** **S1** | 53 **S3** | 40 **S3** |

- **About 4.6L students** in Bengaluru Urban: 1,106 colleges × about 413 students each **S1**. I assume about half, **~2.3L, live within 60 minutes** of the venue by Green Line metro **A**.
- **Chennai's strength is state-wide.** Tamil Nadu has more students in total (33.1L vs Karnataka's 24.4L **S4**), but they are spread across the state. For a two-day city fest, students who can reach the venue matter more than students in the state.
- **The venue works.** BIEC (Bangalore International Exhibition Centre) lists standing capacity of 15,000 **S11**, and it sits beside Madavara metro station, on the Green Line since Nov 2024 **S13**. Shuttles cover the rest. We book 2,500 a day **A**; the busiest stretch day is about 2,230 **D/A**, so capacity is not the constraint.
- **Fallback.** If the venue or transport falls through, Hyderabad comes next on both measures. The plan itself doesn't depend on the city: same channels, same maths, only the college list changes.

**Who we target, in order** (sizes are my estimates **A**; results are 2025 **D**):

| Group | Size | 2025 result | Decision |
|---|---|---|---|
| 1 · College clubs | 60–80k | 90% of people reached signed up, 86% came | Lead with them |
| 2 · Friends of sign-ups | ~9k | ₹54 per sign-up, 79% came | Grow through referrals |
| 3 · Student reps and their groups | ~20k | 75–83% came | Keep, pay per attendee |
| 4 · Open-city youth | lakhs | only 50% came | Cut back |

The reasoning: the biggest group is not the best group. Open-city youth are huge in number, but reaching them through paid ads gave the worst turn-up and the highest cost. College clubs are smaller but reachable through one partnership each, and they actually come.

---

## 5. What the 2025 data says

### How I cleaned and counted

The dataset has some traps, so I fixed the counting rules first and used them everywhere (the deck, the model, the app and the tests):

- **Drop exact repeats** (26 repeated rows across marketing, status history and check-ins). When the same id appears with *different* content, it is a conflict, not a retry: the later row wins and the conflict is reported.
- **Count only external people.** 40 of 2,840 registrations belong to internal, staff or test people, which leaves **2,800 external registrations** **D**.
- **An attendee is a distinct external person with a check-in that is both admitted and verified.** Pending and denied scans don't count. Walk-ins count, but have no campaign. That gives **2,050 = 1,925 registered + 125 walk-ins** **D**.
- **As-of means end of day in IST.** Each registration's status is its latest version by then, and the target in force on that date is used (the goal changed on 15 Mar). No later outcome leaks into an earlier date.
- **One campaign gets the credit**: the one recorded on the registration. That stops double counting.

### The findings that shaped the plan

1. **The leak is turn-up, not sign-ups.** Only 69% of registrants came (1,925 of 2,800) **D**. 575 people confirmed and didn't come, and 117 never confirmed (none of them came) **D**. Benchmark: a typical free event loses 28% of sign-ups **S7**; we lost 31%.
2. **Turn-up depends mostly on the channel.**

   | Channel | Turned up in 2025 **D** |
   |---|---|
   | College tie-ups | 85.6% |
   | Community and organic | 80.0% |
   | Referrals | 78.6% |
   | Student reps | 75.0% |
   | Paid ads and influencers | 50% |

3. **Money was in the wrong place.** Paid social and influencers took 56% of the budget and brought 25% of attendees. Cost per attendee was ₹274 (paid social) and ₹337 (influencers), against ₹69–81 for referrals and college tie-ups **D**.
4. **The brochure signal is mostly channel mix.** Among confirmed sign-ups, people who downloaded the brochure or asked a question came at 82%, against 70% for the rest **D**. That looks like a strong signal. But comparing people *within the same channel*, the gap shrinks from 12 points to **1.6** **D**. Most of the gap is simply that engaged people came from better channels. So I made **channel mix** the main weekly number and kept engagement as a second check only.
5. **Follow-up emails didn't work.** People who opened them came no more often (77% vs 77%), and 16% unsubscribed (229 of 1,400) **D**. Cut.
6. **There is a gate bottleneck.** 60 confirmed people were scanned at the gate but never let in: 30 denied and 30 left "pending" **D**. They count among the no-shows. A QR pre-check and a help desk for denied or pending scans can recover some of them directly.
7. **Confirmation was slow.** Only about half of registrations were confirmed within 72 hours **D**. "No sign-up left unconfirmed" became a service target.
8. **The 2025 pace gave an early warning.** Registrations at week 4 were 460 against a 500 checkpoint (92%) **D**. A simple pacing rule would have raised the alarm 8 weeks before the fest.

The analysis scripts are in [`strategy/model/`](strategy/model) (`b.py` for the base numbers, `signals.py` and `signals2.py` for the early signals, `ladder.py` for the within-channel check).

---

## 6. The model: from first principles to a number

The model ([`strategy/model/model.py`](strategy/model/model.py)) works channel by channel, following the funnel:

```
spend  ÷ cost per sign-up        = sign-ups
sign-ups × share who turn up     = registered attendees
sign-ups ÷ share of interested who register = interested people
interested ÷ interested-per-reach           = reach needed
attendees = Σ registered attendees + shuttle riders who'd not have come + walk-ins
```

- **Every rate is 2025's actual rate for that channel** **D**.
- **Growth costs more.** Spend above the 2025 level is charged at +60% per sign-up (the "growth cost") **A**. This number is not in the data. My first guess was +30%; I doubled it to be safe.
- **It reproduces the past.** Run with 2025 spending, it gives 3,500 interested, 2,800 registered and 2,050 attendees, exactly 2025's result.

**The funnel, 2025 → 2026:**

| Stage | 2025 actual **D** | 2026 target | 2026 stretch |
|---|---|---|---|
| Showed interest | 3,500 | 3,600 | 4,075 |
| Share who register | 80% | 85% | 85% |
| Registered | 2,800 | 3,050 | 3,470 |
| Share who turn up | 69% | 82% | 88% |
| Turned up (incl. walk-ins) | 2,050 | 2,658 → promise **2,600** | **3,200** |

Reach needed: 6.1L (target) and 7.0L (stretch), counting repeats, which fits the budget at 2025's 2.43 people reached per ₹1 **D**.

### How turn-up goes from 69% to 82%

This is the core of the plan, so it is worth showing in full.

| Channel | Turn-up **D** | Share of sign-ups, 2025 → 2026 |
|---|---|---|
| College tie-ups | 85.6% | 16.1% → 30.8% |
| Referrals | 78.6% | 12.5% → 19.4% |
| Student reps | 75.0% | 18.6% → 21.6% |
| Community and organic | 80.0% | 16.1% → 16.7% |
| Paid ads and influencers | 2025: 50%, 2026: 54% **A** | 36.8% → 11.5% |

- **The new mix alone gives 77.4%** (each channel's 2025 turn-up weighted by its 2026 share). That is **+8.6 points with no change in anyone's behaviour**, just by moving money. Paid uses 54% because the ₹28k left is retargeting, assumed at 55% **A**; at 50% the mix gives 77.0%.
- **Ideas 3–5 add the last 4.8 points** **A**: reminders win back 10% of no-shows (+2.2), the shuttle and paying reps per check-in (+2.6). That gives **82.2%**.
- **So:** 3,052 sign-ups × 82.2% = 2,508, plus 150 walk-ins **A** (2025: 125) = **2,658**. I promise 2,600 and keep 58 as a buffer.
- **Benchmark check:** we need to lose only 18% of sign-ups; college tie-ups already lost just 14% in 2025 **D**.

### The two boldest guesses, checked

- **Referrals at 19% of sign-ups.** ₹21k extra ÷ ₹87 per sign-up (2025's ₹54 × 1.6) = +240, so 350 → 592. That needs 1 referred friend per 4 registrants, against 1 per 7 in 2025 **D**. It is above the outside benchmark of 8% **S8**, so I flagged it and capped referral spend at ₹40k.
- **The +60% growth cost.** At +30% the model gives about 2,840; at +100% about 2,500 (still +22% on 2025) **A**.

---

## 7. The targets: 2,600 base, 3,200 stretch, 2,360 worst case

| | Attendees | Budget | Per attendee | What it assumes |
|---|---|---|---|---|
| 2025 actual | 2,050 | ₹2.74L | ₹134 | **D** |
| **2026 target** | **2,600** (+27%) | ₹3.0L | ₹115 | The model's 2,658, rounded down |
| **2026 stretch** | **3,200** (+56%) | ₹3.7L (+₹70k sponsors) | ₹116 | Tie-ups ₹85k → ₹125k, referrals +₹5k, 4 buses, 25% of no-shows won back, turn-up slightly above 2025 **A** |
| **Worst case** | **2,360** | ₹3.0L | ₹127 | Growth cost at +100%, no no-shows won back, no shuttle, no rep lift (the 4 key guesses all go wrong) |

**Why these numbers.** The target is what the model says on the realistic assumptions, minus a buffer. The stretch is only an add-on if sponsors pay; if they don't, we stay on the target plan. The worst case matters most: even if all four key guesses fail, we still beat 2025 (2,050) and its goal (2,200). That makes the plan safe to commit to.

The scripts: [`g.py`](strategy/model/g.py) (target, and the mix-only split), [`m5.py`](strategy/model/m5.py) (stretch), [`model_scenarios.py`](strategy/model/model_scenarios.py) and [`model4.py`](strategy/model/model4.py) (each idea's contribution, worst case and sensitivity).

---

## 8. The five bets, and what I cut

### The framework

Each idea is worth **the attendees we would lose without it**: I run the model with and without the idea, all inside one ₹3.0L budget. Then:

**Score = extra attendees × how sure we are ÷ weeks of team effort.**

This is a RICE-style score, adapted: "reach × impact" becomes extra attendees, because that is the North Star, and effort is measured in team weeks, because the team is fixed at 4 people.

### The bridge from 2,050 to 2,658

| Step | Attendees |
|---|---|
| 2025 actual | 2,050 |
| Cut paid ads and influencers | −309 |
| ① Inter-college Squad League | +426 |
| ② "Bring 3" referrals | +195 |
| ③ No registrant left behind | +67 |
| ④ Reps paid per attendee | +126 |
| ⑤ Shuttle pilot | +60 |
| Organic, community, walk-ins | +43 |
| **2026 model** | **2,658** (promise 2,600) |

### The five bets, ranked

| # | Idea, and why it works | Extra people | Extra budget · ₹ per extra person | How sure **A** | Team weeks | Score | Owner · when · measure |
|---|---|---|---|---|---|---|---|
| 1 | **Inter-college Squad League** (new). Campus qualifiers, finals at the fest. College tie-ups were the best channel in 2025, and clubs get stage time, which they want. | +426 | ₹54k · ₹127 | 70% | 4 | **75** | Meera · wks 1–6 · colleges signed, team size |
| 2 | **"Bring 3" referrals.** Reward per friend *who comes*, not per invite. ₹54 per sign-up in 2025 **D**. | +195 | ₹21k · ₹108 | 60% | 3 | **39** | Dev · from wk 3 · A/B two rewards; invites per registrant |
| 3 | **No registrant left behind.** WhatsApp reminders 7 days and 1 day before, to win back some of the 575 no-shows and 117 never-confirmed **D**. ₹2k of messages **S9** + ₹12k perk. | +67 | ₹14k · ₹209 | 80% | 2 | **27** | Arjun · last 3 wks · vs 20% not reminded |
| 4 | **Pay student reps per person who comes.** 25% of their sign-ups never came **D**. Assumes 75% → 78% turn-up **A**. | +126 | ₹18k · ₹143 | 60% | 3 | **25** | Meera · wks 1–3 · 10-rep pilot; % who come |
| 5 | **Shuttle trial.** Distance stops people. 2 buses × 2 days × 100 km × ₹62/km **S10** = ₹25k; ~300 riders, 20% new **A**. | +60 | ₹25k · ₹417 | 50% | 3 | **10** | Nisha · book wk 6 · pre-bookings; seats taken by D-7 |

**How the Squad League's +426 is worked out, two ways that agree:**
- *From the money:* tie-up spend goes ₹31k → ₹85k, so ₹54k extra. At ₹69 per sign-up × 1.6 growth cost = ₹110, that is 490 sign-ups × 85.6% turn-up = 419, plus 7 won back by reminders = **426**.
- *From the ground up:* 20 colleges × 3 teams × 8 students = 480 sign-ups → about 418 attendees. 20 colleges is under 2% of Bengaluru's 1,106.
- *Pilot gate:* spend ₹15k in weeks 1–2 and release the other ₹39k only if at least 8 colleges sign. This caps the loss on the biggest bet. Without the League at all, the plan still gives about 2,230, which beats 2025 and its goal.

**Why idea 3 ranks above idea 4**, though it adds fewer people (+67 vs +126): we are surer of it (80% vs 60%) and it takes less team time (2 vs 3 weeks), so it scores 27 vs 25.

**Where to back first.** Ideas 1 and 2 bring 71% of the gain at ₹108–127 per extra attendee, so they are funded in week 1. ₹20k is kept aside for the week-6 winner.

### What I cut, and why

- **Paid social: ₹93k → ₹28k.** Only 50% of its sign-ups came, at ₹274 per attendee **D**. I didn't cut it to zero: the ₹28k goes to re-showing ads to people who already visited, where turn-up should be better, so we keep a channel we can still tune.
- **Influencers: ₹59k → ₹12k,** kept as a small test. They cost ₹337 per attendee **D**.
- **Follow-up emails: stopped.** Opening them made no difference to turn-up (77% vs 77%), and 16% unsubscribed **D**.
- **A celebrity headliner: not funded.** It would eat the whole budget for one night, and it is the opposite of the plan's logic (pay for people who come, not for reach).

### Dependencies and double counting

- Ideas 2 and 3 grow with idea 1: more sign-ups means more people to invite and remind.
- Shuttle routes are set in week 6, from where sign-ups actually live.
- **No double counting:** each registration has one campaign, and that campaign gets the credit. Referral rewards and rep pay trigger on a verified check-in on that same record, so no attendee is paid for twice.
- **Budget:** channels ₹2.61L + shuttle ₹25k + reminders ₹14k = ₹3.0L. Same 4 people, 15 team weeks: a better process, not more staff.

---

## 9. How we will know it is working: the weekly loop

We only know attendance on festival day. So we steer by **early actions that predicted attendance in 2025**, checked every Monday against rules agreed in advance.

### The early-warning ladder (tested on 2025 **D**)

| What we track | 2025 | How we use it |
|---|---|---|
| 1 · Confirmed | 89%; the rest: 0% came | Chase every unconfirmed sign-up |
| 2 · Share of sign-ups from high turn-up channels | 63% (they came 80% vs 50%) | **Main weekly number** (plan: 88%) |
| 3 · Engaged (among confirmed) | 57%; 82% vs 70% came | Second check only (see the brochure finding) |
| 4 · Replied YES to a reminder | not in the data | New; judged against 20% who get no reminder |
| 5 · Turn-up by channel | 50–86% | Sets next year's mix |

**Why channel mix is the headline, not engagement:** engagement shows up about 5 weeks early and we can act on it, but within a channel the gap is only 1.6 points. So it is a useful nudge list, not proof. Channel mix is what actually moved turn-up in 2025.

### The Monday check

| Week | 4 | 6 | 8 | 10 |
|---|---|---|---|---|
| Share of all sign-ups in by then (2025 pattern) **D** | 16% | 37% | 51% | 75% |
| Sign-ups we need by then | 500 | 1,140 | 1,570 | 2,280 |

- **On or above target:** keep going, and give the ₹20k reserve to the cheapest idea per attendee.
- **90–100%:** move money from the weakest idea to idea 1 or 2, and start reminders early.
- **Below 90%:** stop the shuttle and influencers, put everything into ideas 1 and 2, and redo the forecast.

Replayed on 2025, week 4 came in at 460 vs 500 (92%) **D**, which would have raised the alarm 8 weeks before the fest.

### Rules per bet (starting guesses **A**, re-tuned after week 2)

| Idea | Biggest risk | Early sign (wks 1–2) | Do more if | Adjust if | Stop if |
|---|---|---|---|---|---|
| 1 · Squad League | Teams shrink | Colleges signed, team size | ≥15 colleges by wk 3 → aim for stretch | Teams <5 → allow teams of 5 | <5 colleges by wk 4 → fund idea 2 (plan still ~2,230) |
| 2 · Referrals | Weak rewards, fake invites | Invites each, % who register | ≥1.5 invites, ≥25% join | <0.8 → new reward | >₹120 per sign-up after ₹15k |
| 3 · No registrant left behind | Reminders feel like spam | Engaged share, % replying YES | ≥60% YES → remind all | <40% → reps call | over 5% unsubscribe |
| 4 · Student reps | Fewer join without upfront pay | Sign-ups per rep per week | ≥5 a week → recruit more | Bottom 25% → coach | <2 a week at wk 4 → drop the rep |
| 5 · Shuttle trial | Riders would have come anyway | Seats booked, % new riders | ≥70% full → 4 buses | 40–70% → re-route | <40% → cancel, fund idea 2 |

### Service targets

No sign-up left unconfirmed (2025: 117, none came). Every unengaged sign-up reminded 7 days and 1 day before. Empty spots refilled from the waitlist within a day. No one stuck at the gate (2025: 60 confirmed people scanned but never let in).

---

## 10. Why the plan and the app look like RISA's BOSS console

I read RISA's public material before designing anything ([`docs/RISA_RESEARCH.md`](docs/RISA_RESEARCH.md)). RISA describes its BOSS console as a system that "unifies data ingestion, intelligence, and action", where "every AI action is traceable, auditable", with agents working alongside people. Its job posts talk about a North Star, SLAs, weekly and monthly business reviews, and "no lead left behind".

So I shaped the work as **a small BOSS for a college fest**, without borrowing their oncology vocabulary:

| RISA idea | How it shows up here |
|---|---|
| Ingest → insight → action | Upload data → dashboard and diagnosis → a task with an owner, one click away |
| North Star metric | Verified attendees, with the inputs under it |
| "No lead left behind" | Idea 3, "No registrant left behind", and the 117 never-confirmed as a leak to plug |
| SLAs and operating rhythm | Service targets and the Monday check with pre-agreed rules |
| "1,000-person team works like 2,000" | Same 4-person team, +27% attendees |
| Traceable, auditable AI with a human in the loop | Every number is a clickable fact; every change is logged; the AI only drafts, a person confirms |

The point was to show the same way of thinking (find the leak in the data, plug it with a system, prove it with an audit trail), not to copy their words.

---

## 11. The app: what it does

| Brief | Where it lives in the app |
|---|---|
| **Measure** | **Overview**: funnel (identified → registered → confirmed → visited), KPIs against the target in force, cost per visitor by campaign, budget against plan. A date slider replays the campaign as of any day, with no later outcome leaking into an earlier date. |
| **Diagnose** | Rule flags for expensive campaigns, show-rate leaks, budget overrun, pacing and confirmation backlog. Each flag shows its owner, the rule and the numbers behind it. |
| **Decide** | Projected outcome at event start (two methods), budget what-ifs, the 2026 plan's weekly review and scale/change/stop scorecard. Estimates are labelled as estimates. |
| **Manage campaigns and tasks** | Edit owner, status and budget; log spend; add target versions and campaigns; create, assign and close tasks. Everything is stored in Supabase with an audit trail and **Undo**, and every edit recomputes the analytics. |
| **Grounded AI chatbot** | **Ask the analyst**: answers by calling 20 deterministic tools over the live data, cites every number, says plainly when the data can't answer, and drafts tasks that only you can confirm. |

Every number on screen and in chat is a **fact**. Click it (dotted underline) to see its id, definition, filters, as-of date, source and evidence class (observed, derived, plan or estimate).

### Try it in 2 minutes

1. Open the [live app](https://campusfest-growth-center-dvvn6meev-perks5.vercel.app) and type your name in **You:** (used for the audit trail).
2. Open **Ask the analyst** and click the four **Demo workflow** chips in order:
   1. *"What needs attention right now, and who owns it?"* It runs `diagnose` and lists each flag with its owner and evidence.
   2. *"Of the campaigns flagged for cost, which is the most expensive per visitor, and how much more is that than Student Referrals?"* Creator Partners at ₹337.14 per visitor against ₹69.09; the gap comes from the `calculate` tool, not the model's head.
   3. *"Make that a task for its owner to cut spend, due 15 Dec 2026."* "That" and "its owner" are resolved from earlier turns. A draft card appears; press **Confirm**.
   4. Open **Tasks**: the task is there, and the flag on **Overview** now shows it. Refresh or open another browser: it persists.
3. Ask *"Which colleges did our visitors come from?"* The data doesn't hold that, so the copilot says so first, cites limitation L4, and offers the closest question it can answer.
4. **Tool explorer** runs the same read-only tools the copilot uses, so you can check any answer yourself.

### Monday decisions in the app

The plan from section 9 is stored as data ([`app/core/plan.py`](app/core/plan.py)), so the app runs the same rhythm the deck promises. Ask *"Are we on plan?"* and it calls `weekly_review`; ask *"Which idea is below its stop line?"* and it calls `idea_scorecard`, then offers to draft the money move as a task for a person to confirm. Rules that need data 2025 didn't track (club-pass colleges, referral invites, reminder replies) say "cannot evaluate" and name the field to add, instead of guessing.

---

## 12. The app: why it is built this way

Each design choice answers a specific risk.

### Tools, not training

**Risk:** a chatbot that has "learned" the data will confidently quote numbers that are stale, rounded or invented, and it can't follow a data change.
**Choice:** the model is **not trained or fine-tuned on the dataset**, and it doesn't memorise it. It answers only by calling 20 deterministic tools (18 read-only, 2 that only draft a task) that compute every metric from fixed definitions in [`app/core/growth_data.py`](app/core/growth_data.py) over the data in use *right now*. An upload or an edit changes the very next answer.
**Why it matters:** the dashboard and the copilot run the same code, so they can never disagree. And there is one definition per metric, so "attendee" means the same thing in the deck, the dashboard, the chat and the tests.

### Every number is a fact with an id

**Risk:** a reader can't tell whether a number is measured, calculated or guessed.
**Choice:** each tool returns facts with an id, definition, filters, as-of date and evidence class (observed, derived, plan, estimate). The model must put the id after each number, and the UI turns it into a clickable chip.

### A grounding guard checks every reply

**Risk:** even with tools, a model can slip in "about 180 people".
**Choice:** after each reply, every number in the text is matched against facts returned in that conversation ([`app/core/guard.py`](app/core/guard.py)). It understands Indian digit grouping, %, lakh and k. An unsourced number sends the model back once to fix it; if it is still unsourced the reply is badged **unverified**. Made-up fact ids are rejected. In testing, it caught an invented "about 180".

### No mental arithmetic

**Risk:** LLMs are unreliable at arithmetic, and a wrong gap or share looks just as confident as a right one.
**Choice:** gaps, shares and "what if we doubled it" go through the `calculate` tool, which evaluates the formula over cited fact ids and returns a new derived fact with the formula as its definition.

### "The data can't answer that"

**Risk:** the most damaging answers are confident answers to questions the data can't support (which colleges came, why people didn't come, what caused what).
**Choice:** a catalogue of limitations (L1 to L13) lists what the data doesn't contain: college names, demographics, unique reach, causal attribution, untracked 2026 KPIs, weather and other outside factors. For those questions, the copilot says so in its first sentence, cites the limitation, and offers the closest question it *can* answer.

### Confirm before write

**Risk:** an AI that can act on its own can make an expensive mistake, or be talked into one.
**Choice:** the model has **no tool that saves anything**. `propose_task` validates owner, campaign, due date and fact ids, then stores a draft that expires in 15 minutes. Only a person pressing **Confirm** creates the task, and a draft can be claimed only once. "Just save it, don't ask me" can't bypass this, because the capability doesn't exist on the model's side. Every change is logged with who made it. This is RISA's "agents alongside people" pattern in miniature.

### Privacy and safety

- The copilot never sees `person_name`. It answers about groups, and its SQL tool reads name-free views with a 200-row cap.
- Text inside the data (task titles and so on) is treated as data, not instructions. Even if a prompt injection worked, it could only propose.
- Keys live only in server-side environment variables. Supabase tables sit in a private schema with row-level security on and no policies; the app reaches them only through `gc_*` security-definer functions.

### Replay without leaks

**Risk:** a backtest that accidentally uses later data looks great and proves nothing.
**Choice:** every view can be computed as of any day, using only records visible by the end of that day (IST) and the target version in force. That is what makes the 1 March backtest below honest.

### The stack, and why

| Layer | Choice | Why |
|---|---|---|
| App | FastAPI as one Vercel Python function, plus a single-file UI in `app/public/` | It reuses the tested Python metric and tool layer as is. |
| LLM | **Google Gemini** via `GOOGLE_GENERATIVE_AI_API_KEY` (free AI Studio key), through Gemini's OpenAI-compatible endpoint ([`app/llm.py`](app/llm.py)). Default chain `gemini-3.5-flash-lite` → `gemini-3.1-flash-lite` → `gemini-flash-lite-latest`. | My first design used Vercel AI Gateway (no key to leak), but it required a credit card on file. Gemini's free tier doesn't. On the free tier the larger models were often busy or took 20–40 s, while the lite models answered in about a second. The grounding comes from the tools and the guard, not the model, so a smaller model is enough. AI Gateway still works when no Google key is set. |
| Storage | **Supabase** Postgres | Datasets, the edit log, tasks, drafts, the audit log, conversations and a daily chat counter. Without Supabase env vars the app falls back to local SQLite. |

```
 Browser: dashboard · campaign & task manager · chat panel   (app/public/index.html)
    │
    ▼
 Vercel: one Python (FastAPI) function                       (app/main.py)
    ├─ engine.py ── chat loop ──► llm.py ──► Google Gemini
    │                   ▲  tool calls / results (facts with ids)
    ├─ core/tools.py ◄──┘  20 deterministic tools over an as-of snapshot
    ├─ core/growth_data.py  ingest, de-duplication, metric definitions
    ├─ core/guard.py        checks every number in a reply against cited facts
    └─ backend.py ──► Supabase Postgres (private gc schema, gc_* RPCs)
```

The full design note is [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). It was written before the build, so where it differs (it plans Next.js, AI Gateway and a signed-in Confirm), this README describes what was built. The deck mentions 19 calculators and 12 data gaps; since then the `calculate` tool and limitation L13 (outside factors such as weather) were added, which makes 20 and 13.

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

---

## 13. Testing, and what it proved

The assignment says graders will change the data and the constraints. So I tested not just "does it give the right number" but "does it still give the right number after the data changes".

| Suite | Result | What it proved | Report |
|---|---|---|---|
| Tool layer vs an independent plain-pandas calculation | **60 / 60** pass | The calculators match a separate implementation, including as-of replays, target versions, changed-data cases and the plan rules. | [`docs/TEST_BANK.md`](docs/TEST_BANK.md) |
| Stress test on 33 changed datasets: 13 named (budget cut, spend spike, new campaign, duplicate re-import, junk scans, mass cancellations, day-2 scanner outage, post-event credit, owner change, dead campaign, raised targets, name collisions, reused ids) plus 20 random | **1,848 / 1,848** pass | The numbers stay right when the data changes, duplicates move nothing, and the right flags fire. The first run found 4 real bugs (reused ids silently dropped, same-timestamp status ties, a hard-coded expectation, spend by owner using the old owner), all fixed. | [`docs/STRESS_TEST.md`](docs/STRESS_TEST.md) |
| Projection backtest using only data visible on 1 Mar 2025 | 1,925 to 1,942 projected vs **1,925** actual registered visitors | The forecast method works six weeks out, without peeking at later data. | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| Live copilot on the deployed app | **11 / 11** pass; every reply passed the grounding guard; 2–10 s per reply | Follow-ups, a task confirmed once and refused the second time, a can't-answer question, a request for names declined. | [`docs/LIVE_TEST.md`](docs/LIVE_TEST.md) |
| Live uploads through the real Upload button path | **4 / 4** bad files rejected; **11 / 11** checks pass on 5 changed datasets | A grader's changed file flows through to the dashboard, tools and copilot. | [`docs/UPLOAD_TEST.md`](docs/UPLOAD_TEST.md) |
| Live round 2: 48 questions nobody had asked before (Hinglish, typos, 8 calculations checked against pandas, 9 can't-answer questions, 4 follow-up chains) plus persistence | 41 / 48 first pass; all 7 failures fixed and passing on the final deploy; persistence 5 / 5 | It holds up on unfamiliar questions, and edits and tasks survive a fresh session and move the analytics. | [`docs/LIVE_TEST_2.md`](docs/LIVE_TEST_2.md) |

Being honest about round 2: the first pass was 41 of 48. I kept the failures in the report, fixed each one, and re-ran them, rather than only reporting the final score.

---

## 14. Limitations and honest caveats

**Strategy**
- **The growth cost (+60%) is a guess.** It isn't in the data. The sensitivity is shown: +30% gives about 2,840, +100% about 2,500.
- **Confidence levels and thresholds are judgement calls**, to be re-tuned after week 2 with real data.
- **Referrals at 19% is above the outside benchmark (8%)**, though 2025 already reached 12.5%. Flagged, and spend capped.
- **Attribution is not causation.** Channel turn-up differences could partly reflect who each channel reaches, not just the channel. The within-channel check on engagement is one guard against reading too much into a correlation.
- **Group sizes and the 60-minute share are estimates.** The college counts are sourced; the reachable share is my assumption.

**App**
- **No sign-in.** This is a demo, so anyone with the link can edit, upload and confirm drafts. The name field is for the audit trail, not security. A real deployment would add Supabase Auth and check the user on Confirm.
- **2025 data, 2026 plan.** The plan views replay 2025 against the 2026 plan.
- **Untracked 2026 KPIs** (club-pass colleges, referral invites, WhatsApp replies, rep ids, shuttle bookings) return "cannot evaluate" with the field needed (L12).
- **Cost guard:** a daily question cap (`CHAT_DAILY_LIMIT`, default 400), up to 10 tool steps per turn and 40 user turns per conversation.

---

## 15. Run, deploy and upload data

### Uploading changed data

1. Go to **Data & changes** and press **Download active file** to get the exact format.
2. Edit it, keeping the original nine sheets (Event, Targets, Campaigns, Daily Marketing, People, Interest and Engagement, Registrations, Registration History, Check-ins) and their column names.
3. Upload it. The file is validated and de-duplicated, an ingest report is shown, and the dashboard, tools and copilot all switch to it at once.
4. A file that doesn't fit is rejected with the reason. **Reset to the original data** switches back at any time, and **Download original** returns the byte-identical assignment file (`/api/dataset/original.xlsx`).

### Run locally

```bash
cd app
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt uvicorn
cp ../.env.example .env        # fill in GOOGLE_GENERATIVE_AI_API_KEY at least
set -a && source .env && set +a
uvicorn main:app --port 8765
```

Open http://localhost:8765. Without `SUPABASE_URL` and `SUPABASE_KEY` the app stores everything in a local SQLite file. Without `GC_SEED_XLSX` it downloads the original dataset on first start.

### Deploy (Vercel + Supabase)

1. **Supabase:** create a project and run [`app/supabase/migration.sql`](app/supabase/migration.sql) in the SQL editor. (`fix_01_safeupdate.sql` is only for databases created before that fix; the migration already includes it.)
2. **Vercel:** import this repo and set **Root Directory** to `app`. Vercel detects the Python function from `main.py` (see `vercel.json`) and serves `public/` from its CDN.
3. **Environment variables** (Production): `GOOGLE_GENERATIVE_AI_API_KEY`, `SUPABASE_URL`, `SUPABASE_KEY`, and optionally `GEMINI_MODELS` and `CHAT_DAILY_LIMIT`. See [`.env.example`](.env.example). Redeploy after changing env vars.
4. Open `/api/health`; it should report `storage: supabase`. The first request seeds the original dataset.

No secret is committed to this repo. Keys are read only from environment variables on the server.

### Re-run the tests and the strategy model

```bash
pip install pandas openpyxl
python3 -I prototype/run_tests.py "Attendee Dataset.xlsx" --md docs/TEST_BANK.md
python3 -I prototype/stress_test.py "Attendee Dataset.xlsx" --md docs/STRESS_TEST.md --export stress_data
python3 strategy/model/g.py                          # 2026 target model (2,658)
python3 strategy/model/m5.py                         # stretch (3,200)
python3 strategy/model/ladder.py "Attendee Dataset.xlsx"   # early-signal ladder, within-channel check
```

`--export` writes the 13 named changed datasets as xlsx files you can upload to the app (`stress_data/` is git-ignored). The live scripts (`prototype/live_*.py`) target `BASE` (default: the live URL).

---

## 16. Repository layout

```
strategy/            the 3-slide deck (PDF), sources and the planning model scripts
  model/             model.py (channel funnel model) and the scenario, signal and ladder scripts
app/                 the deployed app (Vercel root directory)
  main.py            API routes and static UI serving
  engine.py          dataset seeding, snapshots, chat loop
  llm.py             Gemini provider (and AI Gateway fallback)
  extensions.py      calculate tool, trend periods, extra limitations
  backend.py         Supabase and SQLite storage
  core/              metric definitions, 20 tools, the 2026 plan as data, grounding guard
  public/            single-file UI (index.html, extra.js)
  supabase/          database migration
  system_prompt.md   the copilot's system prompt
prototype/           reference implementation, test bank, stress test, live test scripts
docs/                architecture note, RISA research and test reports
```

---

## 17. Sources

Full links and notes: [`strategy/sources.md`](strategy/sources.md).

- **S1** AISHE 2021-22, via Deccan Herald: Bengaluru Urban has 1,106 colleges, the most of any district; Karnataka 66 colleges per lakh people aged 18–23; ~413 students per college.
- **S2** AISHE 2021-22 district ranking, via Siasat: Hyderabad 491 + Rangareddi 349; Chennai not in the top 10 (10th is 326).
- **S3** AISHE 2020-21, PIB: college density Telangana 53, Tamil Nadu 40.
- **S4** AISHE 2021-22 state enrolment: Karnataka 24.4L, Tamil Nadu 33.1L, Telangana 16.0L.
- **S7** Pheedloop Event Data Lab #05 (1,070+ events): median no-show 28% for free events, 17% for paid.
- **S8** RunSignup referral analysis of 100 races: 8.1% of registrations from referrals.
- **S9** myOperator: WhatsApp utility messages in India at ₹0.13 each (from Jul 2025).
- **S10** KSRTC bus hire at ₹62/km (The Hans India).
- **S11** Cvent BIEC listing: standing capacity 15,000.
- **S13** Indian Infrastructure: Green Line extension to Madavara opened 7 Nov 2024.
- **RISA Labs:** public press releases and job posts, summarised in [`docs/RISA_RESEARCH.md`](docs/RISA_RESEARCH.md).
