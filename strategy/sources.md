# CampusFest strategy deck: sources and assumptions (draft v1)

## Sourced facts (S tags on slide 1)
1. **AISHE 2021-22, via Deccan Herald.** Bengaluru Urban has the most colleges of any district in India (1,106). Karnataka has 66 colleges per lakh people aged 18-23. The article gives average enrolment per college as 413; it is not clear whether that figure is for Karnataka or national. https://www.deccanherald.com/india/karnataka/state-s-gross-enrolment-ratio-up-by-0-2-in-2021-22-2867728
2. **AISHE 2021-22 district ranking, via Siasat.** Bengaluru Urban 1,106, Jaipur 703, Hyderabad 491, Pune 475, Prayagraj 398, Rangareddi 349 ... Nagpur 326 (10th). Chennai is not in the top 10. https://www.siasat.com/no-of-colleges-in-each-district-in-india-know-where-hyderabad-stands-2965076
3. **AISHE 2020-21, PIB, 29 Jan 2023.** College density: Karnataka 62, Telangana 53, Tamil Nadu 40, national 31. https://pib.gov.in/PressReleasePage.aspx?PRID=1894517
4. **AISHE 2021-22 state enrolment.** Karnataka 24,36,540, Tamil Nadu 33,09,327, Telangana 15,96,680. https://educationforallinindia.com/all-india-survey-of-higher-education-aishe-2021-22-summary-of-major-findings/ (headline figures checked against PIB: https://pib.gov.in/PressReleasePage.aspx?PRID=1999713)
5. **Saarang 2026** (IIT Madras, 8-12 Jan): expected footfall of over 80,000. This is a forecast, not an actual count. https://news.careers360.com/iit-madras-to-hold-saarang-cultural-festival-from-january-8-12-footfall-over-80-thousand-social-campaign-pro-shows-world-music-fest
6. **Mood Indigo, Dec 2025.** IIT Bombay cancelled pre-registrations and stopped outsider entry after overcrowding. https://news.careers360.com/iit-bombay-cancels-mood-indigo-pre-registrations-stops-entry-outsiders-crowd-chaos-seedhe-maut-concert-sonu-nigam-vicky-kaushal

## From the dataset (D tags)
These come from Attendee_Dataset.xlsx. Records are deduplicated by source ID, only external people are counted, and attendance means a check-in that is both admitted and verified. Each registration is credited to the campaign recorded on it. The script is `b.py`.

## Assumptions to check (A tags)
- **Share within a 60-minute commute:** 50% of Bengaluru Urban students.
- **Partner college size:** about 1,500 students per college. The colleges we target are larger than the 413 average.
- **Venue capacity:** 2,500 people a day. No sourced capacity was found for a campus venue. A 2019 plan for an Embassy/BLR Airport dome mentions about 9,000.
- **April average highs:** about 33°C in Bengaluru, 38°C in Hyderabad and 35°C in Chennai. These are approximate and should be checked against IMD climate normals.
- **Stretch budget:** the extra ₹60k is assumed to be funded by sponsors.
- **Ranking inputs:** every RICE input, threshold and per-idea lift is a judgment call, to be tuned after week 2.

## Gaps
- No sourced 2025 metro populations; macrotrends blocked automated fetches.
- No district-level enrolment for Bengaluru, Hyderabad or Chennai. Layer 1 of the funnel is estimated as college count × average enrolment.

## v2 additions: model and signal checks
- **`model.py`:** channel-level funnel model. Each channel is modelled as spend ÷ its 2025 cost per registration, then × its 2025 show rate. Identified people are registrations ÷ the channel's 2025 registration rate. Reach is identified people ÷ the channel's 2025 identified-per-reach rate. Run with 2025 spend, it reproduces 2025 exactly: 3,500 identified, 2,800 registrations, 2,050 attendees.
- **`model_scenarios.py`:** base and stretch allocations, each idea's contribution (the model run with that idea removed), the sensitivity grid and the downside case.
  - **Assumptions:** spend above the 2025 level costs 60% more per registration. No-show recovery is 10% in the base and 20% in the stretch. Paid social retargeting costs ₹100 per registration at a 55% show rate. Ambassador show rate rises from 75% to 78% in the base and 80% in the stretch. The shuttle adds +60 attendees (base) or +100 (stretch).
- **`signals.py`, `signals2.py`:** checks which early behaviours predicted attendance in 2025, plus the registration pacing curve.
  - **Brochure download or event question:** among confirmed registrants, 82% of the engaged showed up against 70% of the rest; 57% were engaged.
  - **Not predictive:** opening an email (77% vs 77%) and how quickly people confirmed.

## v3 and v4 additions: benchmarks and costs
7. **No-shows:** Pheedloop Event Data Lab #05, Apr 2026, covering 1,070+ events. Median no-show is 28% for free events and 17% for paid events. https://pheedloop.com/blog/event-data-lab-report-5
   - Ticket Fairy's estimator puts free-RSVP festivals at 30-50%, but it names no dataset.
8. **Referrals:** RunSignup referral-rewards analysis of 100 races (2025). 8.1% of registrations came from referrals. https://info.runsignup.com/2026/06/02/do-referral-rewards-programs-work/
   - In our 2025 data, the referral campaign already brought 12.5% of registrations. The v3 plan assumes 19%, which is above the benchmark, so it is flagged.
9. **WhatsApp:** utility messages in India cost ₹0.13 each, effective Jul 2025 (myOperator, a reseller; not Meta's own rate card). https://support.myoperator.com/portal/en/kb/articles/whatsapp-has-shifted-to-per-message-pricing-effective-july-1-2025-based-on-message-categories-and-your-recipient-s-country-in-india-there-are-three-paid-categories
10. **Bus hire:** a KSRTC ordinary bus costs ₹62/km within the state (The Hans India, 13 Nov 2026). https://www.thehansindia.com/news/cities/bengaluru/ksrtc-revises-bus-hire-charges-1141495

## v3 model changes (model4.py, m5.py)
- **Referrals:** spend capped at ₹40k, down from ₹60k, so the referral share stays near the benchmark.
- **Reserve:** the ₹20k week-6 reserve is modelled as going to partnerships. Base result: 2,658, committed as 2,600. Floor: 2,359.
- **Stretch:** partnerships ₹125k, referrals ₹45k, 4 buses (₹50k), 25% no-show recovery. Total ₹3.70L gives 3,201.
- **New 2025 operating-target baseline:** 50% of registrations were confirmed within 72 hours (signals.py).

## v4: RISA Labs framing (from research/risa-labs.md)
- **North Star:** verified attendees.
- **Leak framing:** "No registrant left behind".
- **Team framing:** the same team delivers +27% more attendees.
- **Review rhythm:** a weekly business review.
- **Operating targets:** SLA-style targets.
- **Dashboard flow:** ingest → insight → action.
- **Deliberately left out:** oncology analogies.

## v6 additions
11. **Venue:** Cvent's BIEC (Bangalore International Exhibition Centre) listing gives "Standing capacity 15,000" and 1,400 seated. Hire Space lists individual BIEC spaces at up to 1,000, so the two listings disagree; the official BIEC brochure could not be fetched. https://www.cvent.com/venues/bengaluru/exposition-center/bangalore-international-exhibition-centre/venue-8de016c1-bf9f-4fef-b33f-e7cb45b99274
12. **Bengaluru fest crowds:** Citizen Matters, 1 Aug 2011, gives figures reported by students, not audited. Mount Carmel College's Esplendida draws "about 15,000"; Jain College's fests draw "10,000–15,000". https://citizenmatters.in/3208-money-and-technology-jazz-up-college-fests

**Show-rate split (g.py):** with the base channel mix alone, the show rate is 77.4%, against 68.8% in 2025. Adding ideas 3–5 takes it to 82.2%.

## v7 additions
13. **Metro access:** the Green Line extension from Nagasandra to Madavara opened for commercial operation on 7 Nov 2024 (Indian Infrastructure, 8 Nov 2024), and Madavara station is beside BIEC. https://indianinfrastructure.com/2024/11/08/bengaluru-metros-green-line-extension-opens-for-commercial-operation/

**Other v7 changes:**
- The floor tile now reads "if the 4 main levers slip". Those levers are scaling cost, no-show recovery, the shuttle and the ambassador show lift.
- The Squad League's +426 is labelled as partnership spend only.

## v13 derivations (2026-11-28)
- Run: `python3 ladder.py <Attendee_Dataset.xlsx>` (metric ladder, within-channel check); `python3 g.py` (base model, PEN=1.6).
- Turn-up 69% → 82%: 2026 base model sign-ups by channel (ambassadors 659, paid 280, creators 71, partners 940, referrals 592, organic 295, community 216 = 3,052) × 2025 per-channel turn-up (paid assumed 55% for retargeting) = 77.4% ("mix alone", 2,361). + no-show recovery 10% (+2.2 pts), + ambassadors 75→78% (+0.6), + shuttle 60 (+2.0) = 82.2%.
- Referral 19%: 2025 ₹19k → 350 sign-ups (₹54/sign-up). Extra ₹21k at ₹54 × 1.6 = ₹87 → +242 → 592 = 19.4% of 3,052. 592 / 2,460 other sign-ups = 0.24 (1 in 4); 2025: 350 / 2,450 = 0.14 (1 in 7).
- +60% marginal cost (PEN 1.6): not measured in the data. First model used 1.3; doubled the premium to be conservative. Sensitivity: 1.3 → 2,840; 2.0 → 2,500 (at 10% recovery).
- Squad League +426: partners ₹31k → ₹85k; extra ₹54k at ₹69 × 1.6 = ₹110 → +490 sign-ups × 85.6% = 419, + 7 recovered by reminders (10% of 71 no-shows) = 426. Bottom-up cross-check: 20 colleges × 3 teams × 8 = 480 × 86% ≈ 410. Without the League the base is 2,658 − 426 = 2,232.
- Engagement within channel: confirmed registrants, engaged 82.3% vs not 70.0% came (+12.3); size-weighted within-channel gap only +1.6 pts (ambassadors and referrals negative). Engagement events median 9 Mar 2025, fest 12 Apr (~5 weeks earlier).
- High turn-up channels (all except paid social + creators): 63% of 2025 sign-ups, came 80% vs 50%; plan 88% of sign-ups.
- Confirmation: 2,500 / 2,800 = 89% confirmed; cancelled 183, waitlisted 88, interested 29: none came. Reminder replies are not in the 2025 data.
- Walk-ins: 150 assumed (2025: 125). 3,052 × 82.2% = 2,508 + 150 = 2,658. Slide 1 shares shown to 1 decimal (rounded); paid+influencers turn-up 54% = retargeting 55% + creators 50% (77.0% if 50% used).
