# Beacon – STATUS

Last updated: 2026-12-10

## Current layer
2 Repositories – IN PROGRESS. Layer 2a done (connection, demo data, settings,
groups/memberships, pupils). Next: Layer 2b.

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
- tests/test_schema.py: 33 tests, all passing
- Layer 2a (2026-12-10):
  - app/db.py: get_connection(path) (foreign keys ON, sqlite3.Row), init_db(conn)
  - app/repositories/settings.py: list_periods, list_criteria, list_statuses, get_status
  - app/repositories/groups.py: list_groups, get_group, pupils_in_group_on,
    current_group, list_memberships, move_pupil (one transaction)
  - app/repositories/pupils.py: create_pupil, get_pupil, list_pupils,
    update_pupil, set_pupil_active (soft delete, no DELETE)
  - database/seed_demo.py: 27 fictional pupils, 10 days from 2026-09-21, all
    statuses, one group move, one part-timer, one leaver; fixed random seed;
    `python -m database.seed_demo beacon.db [--reset]`
  - tests/conftest.py (db, demo_db fixtures); tests/test_repositories.py: 37 tests
  - pytest.ini (pythonpath = .); requirements.txt (pytest)
  - Full suite: 70 passed

## Next (Layer 2b: Repositories – SQL only)
- session_records: save record + criterion_scores in one transaction; get/edit
  (updated_by, updated_at); records for a group on a date + period
- totals views: daily / weekly / monthly / chosen weekday between two dates
- heatmap_bands, reward_tiers (add to settings.py)
- users (login lookup), staff, guardians, pupil_guardians
- groups: create/edit/deactivate (objective 16)

## TODOs already left for Layer 3 (services)
- move_pupil: from_date after current start; no overlap with earlier rows;
  not the same group; group active; records already saved on/after from_date
- pupils: names not blank; date_of_birth valid and in the past
- deactivating a pupil: close current membership? disable login?
- pupils_in_group_on returns inactive pupils: service decides whether to show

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
- All connections via app/db.get_connection (foreign keys are per connection)
- Every repository write is one transaction ("with conn:")
- Pupils are never deleted, only deactivated
- seed_demo uses plain SQL (Layer 1 may not call Layer 2); fixed random seed
