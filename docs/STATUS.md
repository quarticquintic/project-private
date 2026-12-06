# Beacon – STATUS

Last updated: 2026-12-06

## Current layer
1 Data – COMPLETE (schema v3). Next: 2 Repositories.

## Done
- database/schema.sql v3: changes A–J
  - A status flag CHECKs (no >100%)
  - B real weekday dates only; updated_by on session_records
  - C one current group per pupil (partial unique index)
  - D part-time pattern end_date >= start_date
  - E heatmap_bands use min_percent only (no gaps)
  - F session_statuses.colour_hex for "no data" cells
  - G guardians.is_active
  - H case-insensitive usernames
  - I view pupil_weekly_totals (week starts Monday)
  - J view pupil_monthly_totals (for the top-ten poster)
- database/seed_reference.sql: 7 sessions confirmed; status meanings confirmed;
  provisional bands 0 / 50 / 85; placeholder reward tiers
- docs/PROJECT_BRIEF.md: objective 17 (every chosen weekday), objective 13
  redefined (top ten pupils in a month), status table, service-layer rules
- tests/test_schema.py: 33 tests, all passing (17 of them fail on schema v2)

## Next (Layer 2: Repositories – SQL only)
- app/db.py: get_connection() that always runs PRAGMA foreign_keys = ON
- Repositories for: pupils, groups/memberships, periods, criteria, statuses,
  session_records (+ criterion_scores in one transaction), totals views,
  heatmap_bands, reward_tiers, users
- database/seed_demo.py: fictional pupils for demos and screenshots

## Rules for the service layer (database cannot enforce)
- criterion score <= behaviour_criteria.max_score
- needs_score statuses must have total + criterion scores; others total NULL;
  total = sum of criterion scores
- max_possible = sum of active criteria max_score at save time
- no overlapping group memberships for a pupil
- missing record on a school day = "not entered", not 0
- poster: top ten by monthly percent (tie-break and minimum marks unknown)

## Still unknown (client unavailable)
- Heatmap thresholds, reward tiers
- LBtC, JR, "with Lucy", Skillsbuilder, English
- Poster tie-break / minimum possible marks
- Whether parents and pupils see staff comments
- Confirm objectives 2, 14, 15, 16 (not in first client notes)

## Decisions log (short)
- Percent-based heatmap bands (survive a switch to /3 scoring)
- Weekly/monthly % = sum of marks, never average of daily %
- Membership end_date is inclusive (last day in old group)
- Date CHECKs use IS, because a NULL CHECK result is accepted by SQLite
