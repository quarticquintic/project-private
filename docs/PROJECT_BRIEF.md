# Beacon – Project Brief

Read this file at the start of every chat. It is the single source of truth for
what Beacon does. `database/schema.sql` is the source of truth for the data.

## What Beacon is
A website for an independent day school for pupils with social, emotional and
mental health (SEMH) needs. It replaces a weekly Excel workbook used to record
behaviour points. Client: the Pastoral Lead and education staff.

Out of scope: incident reports (another system handles them), statutory
attendance registers, SEN/medical records.

## Scoring model (current)
- Every school day has 7 scored sessions (confirmed): House Activity, L1, L2,
  DEAR, L3, L4, L5.
- In each session each pupil is scored 0-3 on each of the school's three values:
  Stay Safe, Show Respect, Be Responsible. Session total = 0-9. Day max = 63.
- SLT may change to 1 point per value (total out of 3). This must only need a
  data change: `behaviour_criteria.max_score`. Never hard-code 3 or 9.
- Instead of a score, a session can have a status from `session_statuses`.

## Session statuses (confirmed from a sample spreadsheet)
| Status | Counts as possible? | Marks given |
|---|---|---|
| Scored | Yes | Sum of the three values |
| DNA (in school, didn't attend session) | Yes | 0 |
| Absent | No | – |
| Not required | No | – |
| AP (alternative provision) | Yes | Full marks |
| Late | Yes | 0 |
| Sent home | Yes | 0 |
| Appointment | No | – |
| Rest day | No | – |

## Percentage rules (in the views session_marks / pupil_daily_totals /
## pupil_weekly_totals / pupil_monthly_totals)
- achieved = total if scored; max_possible if status awards full marks (AP); else 0
- possible = max_possible if status counts as possible; else 0
- percent = sum(achieved) / sum(possible) * 100; if possible = 0, show "no data"
- Weekly and monthly % are sums of marks over the period, never an average of
  daily percentages.
- A week starts on Monday; a month is a calendar month.
- Checked against the 21.09.2026 workbook: S2 Monday = 36/63 (one DNA);
  S3 absent all day = no possible marks; S19 AP day = 63/63.

## Roles
| Role   | Can do |
|--------|--------|
| staff  | Enter/edit scores for any group; view all pupils, totals, heatmaps |
| admin  | Everything staff can + manage pupils, staff, parents, groups, settings, poster |
| parent | View own children's scores, weekly %, heatmap, reward tier (read-only) |
| pupil  | View own scores, weekly %, simplified heatmap, reward tier (read-only) |

## Objectives (★ = version 1)
1. ★ Store each pupil's result for every session on every school day in one database.
2. ★ Require login; show each user only the pages for their role.
3. ★ Admin can move a pupil to another group from a chosen date, keeping earlier records.
4. ★ Staff can enter 0-3 for each value for every pupil in a group for a chosen session.
5. ★ Staff can record a status instead of a score, from a fixed list.
6. ★ Staff can edit a saved session record.
7. ★ Marks possible are calculated from statuses, with no manual entry.
8. ★ Daily and weekly totals and % achieved are calculated and displayed.
9. Heatmap for one pupil between two chosen dates.
10. Heatmap colours come from heatmap_bands in the database.
11. "Not required" is pre-filled from a pupil's part-time pattern.
12. Show each pupil's reward tier for a chosen week.
13. Printable poster of the ten pupils with the highest % achieved in a chosen month.
14. Parents see only their own child's data.
15. Pupils see only their own data.
16. Admin can add, edit and deactivate pupils, staff, parents and groups.
17. ★ Show a pupil's % achieved on one chosen day of the week (e.g. every
    Tuesday) between two chosen dates.

Objectives 2, 14, 15 and 16 are not in the first client notes. They stay in
because the client is unavailable; confirm them in the second round of dialogue.

## Architecture: four layers (each layer only calls the one below)
1. Data:          database/schema.sql, seed_reference.sql, seed_demo.py
2. Repositories:  app/repositories/*.py  – ALL SQL lives here, nothing else
3. Services:      app/services/*.py      – rules and calculations, no SQL, no HTML
4. Web:           app/routes/*.py + app/templates/ – requests, forms, role checks

Stack: Python 3, Flask, sqlite3 (raw, parameterised SQL), Jinja templates,
plain CSS/JS, pytest. No ORM, no front-end framework, no build step.

## Rules the database cannot enforce (service layer must)
- Each criterion score <= behaviour_criteria.max_score.
- A status with needs_score = 1 must have a total and criterion scores; other
  statuses must have total NULL. total = sum of its criterion scores.
- max_possible = sum of max_score of the active criteria when the record is saved.
- Group memberships for one pupil must not overlap in dates.
- A session with no record for a pupil on a school day is "not entered", not 0.

## Still unknown (second client) – use provisional data, never hard-code
- Heatmap thresholds (provisional: red < 50%, amber 50-84.9%, green >= 85%)
- Reward tiers (placeholders in reward_tiers)
- Meaning/rules for: LBtC, JR, "with Lucy", Skillsbuilder, English
- Poster: how to break a tie for 10th place; whether a pupil needs a minimum
  number of possible marks in the month to appear
- Whether parents and pupils can see staff comments
