# RISA Labs: what they build, how they talk, and what it means for the CampusFest assignment

Researched 28 Nov 2026 from public press, job posts and listings. Section 1 is sourced fact (numbers are the company's own claims unless noted). Sections 2 and 3 are my inference and are marked as such.

## 1. Facts

### What they build
- **BOSS**, "Business Operating System as a Service", now presented as the **BOSS Console**: "an AI operating system that unifies data ingestion, intelligence, and action" [J1][J2]. The Series A release calls it "RISA's command center for institutional operations" and the company "AI operating system for mission-critical institutions" [P1].
- How it works: BOSS "decomposes complex workflows into micro-tasks" and "delegates them to a network of intelligent agents" (LLMs, digital twins, reinforcement learners), a "parallel digital workforce, operating on behalf of teams and alongside them" [P2][P3]. "Not another automation bot or AI assistant" [P2].
- Agents connect into the cancer center's EMR, payer and benefits systems; "a coordinated team of AI agents reads, reasons, and acts" and adapts when payer forms change [P1].
- Trust: "Every AI action is traceable, auditable, and compliance-ready." Teams configure "routing logic, documentation standards, and practice-specific rules" [P1].
- Workflows: patient access, benefits verification, prior authorization first; also eligibility checks, claims status, denial management and appeals [P1][G2]. Specialty pharmacy is next [P1]. "Oncology-first, but not oncology-only" [S1].
- Research: "Digital Twin Ecosystem in Oncology Clinical Operations" paper, plus a 2025 multi-agent medical-necessity paper [P2][AIE]. AI Engineer World's Fair 2026 talk: "Can Oncology Workflows Run Without Human Touch?" [AIE].

### Results they claim (company-reported, not independently verified)
- Seed era, one US cancer center: prior auth time from 30 min to under 5 ("10x"), $1M+ of medication processed in months, 80% of admin staff time freed, admin cost down 66% [P2][P3].
- Series A, early partner sites: first-pass approval rate 97.8%, denials down up to 40%, authorizations filed within 24 h "trending toward sub-2-hour turnaround from an average eight-day backlog", 20+ FTEs redeployed, $400M+ of therapies orchestrated in nine months [P1]. Partners added a 2nd and 3rd workflow within nine months [AIE].
- Positioning line: "A 1,000-person institution can function like a 2,000-person one overnight" [P2].
- Problem they cite (Oncology Ventures): 70% of cancer patients see delays from prior auth [P2][P3].

### Company
- Founded 2024 by **Kshitij Jaggi** (CEO) and **Kumar Shivang** (CTO), IIT Kanpur alumni and repeat founders (Urban Health) [P2][P3][E1].
- Seed $3.5M, Apr 2025, led by Binny Bansal, with Oncology Ventures, General Catalyst, z21, ODD BIRD [P3]. Series A $11.1M, Jan 2026, co-led by Cencora Ventures and Optum Ventures [P1][E1].
- Palo Alto / Silicon Valley HQ; Bengaluru team (job posts) [P2][J1]. Named customer: New York Cancer and Blood Specialists (CEO Dr. Jeffrey Vacirca quoted; also listed as advisor) [P2][S1].
- Founder quotes: Jaggi, "work is no longer about learning tools, but expressing intent"; Shivang, "BOSS is low-entropy system design to bring flow state in system-2 thinking for LLMs" [N1].

### How they describe the work (job posts)
- Product Ops Manager, Bangalore [J1]: "translate operational insights into product improvements"; own SLAs "including Turnaround Time, Approval Rates, and Throughput"; daily "huddles, reviews, retros, and goal tracking"; "Monthly Business Reviews (MBRs)"; "a data-driven operating model where every team member's performance ... is visible and measurable"; "coaching frameworks that turn data into action"; "Reduce tribal knowledge by building repeatable, auditable processes"; "Don't wait for playbooks - write them"; bonus for moving "the organization's North Star Metric in a measurable way"; bridging "today's human-in-the-loop workflows and tomorrow's AI-driven automation".
- Associate Product Manager, Bengaluru (closed) [J2]: build "LLM apps, agentic AI infrastructure, autonomous AI apps"; "own your work from day one"; "partner dashboards" listed as a product area.
- Growth & GTM Generalist (expired) [J3]: "Automation first"; "A scrappy growth thinker"; "Experiment with email, LinkedIn, events, content, communities"; "Leak-proof follow-up engine"; "No lead left behind"; "Build systems so that pipeline never dries up".
- Customer Success Lead [J4]: "Identify early churn signals and intervene before risk becomes reality"; "Outcome-driven, not ticket-driven".
- Head of BD [J5]: conferences as "pipeline engines, not line items".

### Gaps
- No A/B testing or experimentation-method language found in any post. No G2 reviews exist yet. Founder LinkedIn posts and any company blog were not read. Headcount: the Product Ops post mentions scaling an ops team "from ~45 to 100+".

## 2. Inference: their operating model in one picture
RISA sells **workflow throughput with a human in the loop**: ingest the messy data, turn it into a decision, then act on it (an agent or a person does the micro-task), and prove it with an audit trail and a handful of SLA metrics (turnaround, first-pass approval, denials, throughput). Internally they run on an operating rhythm (huddles, retros, MBRs) and a North Star. An assignment that reads like "a small BOSS for a college fest" will feel native to them. One that reads like a marketing plan with a chatbot bolted on will not.

What they likely value in a Growth APM (inference): leaks found in the data and plugged with a system rather than more spend; every metric tied to an action and an owner; AI that is grounded, cites its source and hands off to a human; and ambition shown in numbers.

## 3. Inference: how to use this in the assignment

### Deck
1. **Name a North Star explicitly.** "North Star: verified attendees (2,600 base)". Put inputs under it: registrations, show rate, ₹/attendee. This mirrors their own wording [J1].
2. **Use the leak language.** The 23% confirmed no-shows and the 117 never-confirmed are the fest's "denials". Idea 3 can be titled "No registrant left behind" (echo of [J3]). The paid-social point (56% of spend, 25% of attendees) is the "admin cost" story: same team, more output.
3. **Frame results as throughput with the same team.** "Same 4-person team, 15 person-weeks, +27% verified attendees": their "1,000-person institution works like a 2,000-person one" pitch [P2].
4. **Slide 3 as an operating rhythm.** Call the Monday pacing review a "weekly business review" with owner, KPI, and scale/change/stop rules. Add SLA-style targets: e.g. confirmation within 48 h of registration, reminder sent D-7 and D-1 to 100% of unengaged confirmed, waitlist backfill within 24 h of a cancellation.
5. **One line on the system.** e.g. "The dashboard ingests sign-ups and check-ins, flags the leak, and turns each flag into a task with an owner" (ingestion → intelligence → action [J1]).
6. **Do not** use oncology/prior-auth analogies on the slides, or heavy jargon ("digital twin", "system-2"). Show the pattern, don't cosplay the vocabulary. Keep any experimentation claim modest (they never mention A/B tests, so the A/B on no-show recovery is a plus, but don't over-sell statistics).

### Dashboard (call it a console, not a report)
- Three layers, matching BOSS: **Ingest** (data freshness, rows loaded, dedupe count), **Insight** (North Star vs pacing plan, funnel, ₹/attendee by channel, engaged-vs-unengaged show rate), **Action** (each flag creates or links a task).
- **Insight-to-action rule:** every alert carries a recommended action, an owner and a due date, and one click turns it into a task (e.g. "Week 6 at 88% of plan → move ₹ to referrals; owner Dev; due Mon"). Tasks link back to the metric that triggered them.
- SLA tiles: time from registration to confirmation, % unengaged confirmed reminded, waitlist backfill time, "first-pass show rate" (show rate of confirmed).
- Audit trail: a log of who changed which task/campaign and when (it fits "traceable, auditable" [P1] and doubles as the persistence demo).

### Chatbot (grounded, auditable, human-in-the-loop)
- Answers only from the loaded datasets and the plan; each answer shows the **numbers, the definition used, and the filter/rows** behind it (e.g. "attendance = admitted + verified check-ins, deduped by ID"). Says "not in the data" instead of guessing.
- **Acts, with confirmation:** "Create a task to remind the 412 unengaged confirmed registrants" → proposes the task, the person approves. That is their "agents alongside teams" model in miniature.
- Pre-built prompts tied to decisions: "Which channel should get the next ₹10k?", "Are we on pace this week?", "Who are the likely no-shows?"
- Log each question and the data it touched (audit).

## Sources
- [P1] HIT Consultant, 12 Jan 2026, Series A: https://hitconsultant.net/2026/01/12/risa-labs-closes-11-1m-series-a-to-scale-ai-operating-system-for-oncology-nationwide/
- [P2] Healthcare IT Today, 15 May 2025: https://www.healthcareittoday.com/2025/05/15/risa-labs-raises-3-5m-to-eliminate-treatment-delays-with-ai-powered-workflow-automation-in-oncology/
- [P3] HIT Consultant, 17 Apr 2025, seed: https://hitconsultant.net/2025/04/17/risa-labs-raises-3-5m-for-ai-powered-oncology-prior-authorizations-platform
- [E1] Entrepreneur India, Jan 2026: https://india.entrepreneur.com/news-and-trends/healthtech-startup-risa-labs-secures-usd-111-mn-in-funding/501916
- [N1] Indian Startup News, 19 Apr 2025: https://indianstartupnews.com/funding/iit-kanpur-alumni-founded-risa-labs-raises-35-million-to-eliminate-delays-in-cancer-care-8978624
- [S1] Jesse Landry, Substack, 19 Apr 2025: https://devcuration.substack.com/p/risa-seed-round
- [AIE] AI Engineer org page: https://ai.engineer/orgs/risa-labs
- [G2] G2 listing: https://www.g2.com/products/risa-labs/reviews
- [J1] Product Operations Manager, Bangalore: https://job-boards.eu.greenhouse.io/risalabs/jobs/4751810101
- [J2] Associate Product Manager, Bengaluru (closed): https://joinsaarthi.com/jobs/risa-labs/associate-product-manager-bengaluru/606b4712-fb7e-41bf-b051-44d99f5668af
- [J3] Growth & GTM Generalist (expired): https://app.qureos.com/jobs/growth-gtm-generalist-1765268340988
- [J4] Customer Success Lead, Bangalore: https://job-boards.eu.greenhouse.io/risalabs/jobs/4751812101
- [J5] Head of Business Development, Palo Alto: https://job-boards.eu.greenhouse.io/risalabs/jobs/4751828101
