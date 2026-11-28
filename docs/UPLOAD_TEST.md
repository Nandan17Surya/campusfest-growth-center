# Live upload test: does the app work on someone else's data?

**Date:** 28 Nov 2026, 15:30 to 15:32 IST
**App:** https://campusfest-growth-center-silk.vercel.app (deployment `dpl_Hi8WvjPdMBZuf4nLV5Fsc5PL7DXG`)
**Method:** a script (`prototype/live_upload_replay.py`) ran in a Vercel Sandbox, outside the app. It downloaded the original workbook from the app (**Download active file**), changed it the way a grader might, and sent each file to `POST /api/dataset`. That is the same request the **Upload and use** button sends. After each upload it read the dashboard, ran the read-only tools and asked the copilot a question. At the end it switched the app back to the original. The same script first passed a dry run against a local copy of the app.

## How to load your own data

1. Open the app and go to the **Data & changes** tab.
2. Press **Download active file**. This gives you the workbook in the right format.
3. Edit it in Excel or Google Sheets. Keep the 9 sheet names (Event, Targets, Campaigns, Daily Marketing, People, Interest and Engagement, Registrations, Registration History, Check-ins) and the column names. You can change, add or delete rows, add campaigns or target versions, and add extra columns.
4. Save it as **.xlsx** (4 MB at most), choose it under **Upload a changed Attendee_Dataset.xlsx**, and press **Upload and use**.
5. Every tab and the copilot now use your file. A yellow banner tells you that a changed dataset is in use.
6. To go back, press **Reset to the original data** in that banner, or **Use this** next to the original in the dataset list.

## Files that should be rejected

Each of these got a 400 error with a plain reason, and the original data stayed in use.

| File | What was wrong | Message shown |
|---|---|---|
| not_excel.xlsx | a text file renamed to .xlsx | not a readable .xlsx file |
| missing_sheet.xlsx | the Check-ins sheet deleted | missing sheets: Check-ins |
| missing_column.xlsx | the marketing_spend_inr column deleted | Daily Marketing: missing column marketing_spend_inr |
| bad_dates.xlsx | "next tuesday" typed into 21 registration dates | the sheets and columns are right, but some values could not be read ... Check that dates, numbers and ids are in the same format as the original. |

## Changed datasets

Each upload took 7 to 8 seconds. All 11 checks passed, and all 4 copilot replies used the new numbers and passed the grounding guard ("numbers traced").

| # | Change | What the app showed | Copilot (question, then answer) |
|---|---|---|---|
| S02 | ₹80,000 more Paid Social spend on 5 Apr | C02 cost per visitor **₹508.82** (173,000 / 340), now the costliest campaign ✓ | "Which campaign has the highest cost per visitor now?" Paid Social (C02) at **₹508.82**, with the other 6 ranked below it. 7.6 s |
| S03 | New campaign C08 "Hostel Pop-ups": 60 people, 50 registrations, 45 confirmed, 40 attended, ₹10,000 spend | C08 funnel **60 / 50 / 45 / 40** ✓, C08 cost per visitor **₹250** ✓, total verified visitors **2,090** ✓ | "How is the new Hostel Pop-ups campaign doing?" The funnel 60 / 50 / 45 / 40, conversion at each step, and **₹250** per visitor. 5.5 s |
| S09 | Paid Social moved from Arjun Verma to Dev Malhotra | Dev Malhotra's spend **₹1,12,000** ✓, and both C02 flags now go to Dev (T06) ✓ | "Which owner controls the most spend now?" **Dev Malhotra, ₹112,000**, then Nisha, Meera and Arjun (₹14,000). 5.8 s |
| S11 | New target version from 1 Apr: 2,600 visitors | Goal **2,600** now ✓, and still **2,200** when viewed as of 20 Mar ✓ | "Did we hit the visitor target?" No: **2,050** against the Stretch target of **2,600** (78.85%, a gap of 550). 8.6 s |
| S13 | 5 People rows reuse existing ids with different content | Ingest report shows **5 conflicting ids** ✓, and the later rows win (C05 **415**, C01 **595**) ✓ | not asked |

## After the test

- The app is back on the original dataset, with no app edits. The original numbers are unchanged: 3,625 identified, 2,800 registered, 2,050 verified visitors, ₹2,74,000 spent, visitor goal 2,200, and cost per visitor C01 ₹107.69 to C07 ₹96.97.
- The five test files still appear in the dataset list on **Data & changes** (uploaded by "stress-replay"). They are not in use. Anyone can switch to one with **Use this** to see a changed dataset in action.

## Also fixed in this deployment

- **Identified people, 3,625 vs 3,500.** Both numbers are correct, but they count different groups. The card counts everyone identified, including 125 walk-ins first seen at the gate. The funnel starts with the 3,500 reached through campaigns. The card now says this, and the funnel's first row is labelled "Identified via campaigns".
- **Upload errors.** A rejected file now shows a red message under the upload form with the reason and "The data in use has not changed". Earlier it was a toast that disappeared. Files that aren't .xlsx or are over 4 MB are stopped before uploading. A file with the right sheets but unreadable values gets a plain message instead of a server error.
