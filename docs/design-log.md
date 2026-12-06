# Beacon – Design & Development Log

One entry per build chat, newest at the bottom. Claude drafts each entry at the
end of a chat; I check it, correct it, and add screenshots/test output.
These entries become the Design and Development sections of the write-up.

---

## Entry 0 – Database design (date: 06/12/2026)
**Layer:** 1 (Data)  **Objectives:** 1, 3, 5, 7
**What was designed:** 17-table schema + 2 views; reference seed data.
**Key decisions and why:**
- Dated group memberships so pupils can move groups without losing history (client problem 2).
- Statuses as a lookup table with counts_as_possible / awards_full_marks flags,
  replacing ~20 free-text spellings found in the workbook.
- max_score per value and max_possible per record, so a switch from /9 to /3 is a data change.
**Validation:** CHECK constraints (scores 0-3, total <= max), UNIQUE pupil/date/session, FKs.
**Testing:** Loaded schema + seed; reproduced S2 Monday = 36/63, S3 absent = no marks possible, S19 AP = 63/63.
**Evidence to add:** ERD screenshot, test output.
**Problems found:** AP first counted as not possible, giving no % – fixed by setting counts_as_possible = 1.

---

<!-- TEMPLATE – copy for each new entry
## Entry N – <feature / layer> (date: ____)
**Layer:**   **Objectives:**
**What was built:** files created/changed and what each does
**Key decisions and why:**
**Algorithm (pseudocode):**
**Data structures / validation:**
**Testing:** test | input | expected | actual | pass?
**Evidence to add:** screenshots to take, test output to paste
**Problems found and how they were fixed:**
**Client feedback (if shown):**
-->

## Entry 1 – Database review and schema v3 (date: 06/12/2026)
**Layer:** 1 (Data)  **Objectives:** 1, 3, 5, 6, 7, 8, 10, 11, 12, 13, 16, 17
**What was built:**
- database/schema.sql v3 – changes A–J (below) to the v2 schema.
- database/seed_reference.sql – 7 sessions confirmed; status meanings confirmed
  from a sample spreadsheet; heatmap bands as lower limits (0 / 50 / 85).
- docs/PROJECT_BRIEF.md – objective 17 (every chosen weekday) added; objective 13
  now "top ten pupils in a month"; status table; rules the database can't enforce.
- tests/test_schema.py – 33 pytest tests for every constraint and view.
**Key decisions and why:**
- A: CHECKs on session_statuses – testing found a status could give 200%.
- B: record_date must be a real weekday 'YYYY-MM-DD'; updated_by added so an
  edit (objective 6) records who made it.
- C: partial unique index – only one current group per pupil (objective 3).
- D: part-time pattern end_date cannot be before start_date.
- E: heatmap bands store only a lower limit – min/max bands left gaps (50% had no colour).
- F: colour_hex on statuses – absent/not required show grey, not red.
- G: guardians.is_active – parents with no login could not be deactivated.
- H: usernames ignore case – emails are typed inconsistently.
- I: weekly view sums marks rather than averaging daily %, which is wrong for part-time pupils.
- J: monthly view for the top-ten poster.
- Membership end_date is inclusive (last day in the old group).
- Weekly/monthly % = total achieved ÷ total possible, never an average of daily %.
**Algorithm (pseudocode):**
    week_start(d) = the first Monday on or after (d − 6 days)
    band(p)       = the band with the largest min_percent where min_percent <= p
    percent       = NULL if sum(possible) = 0 else 100 × sum(achieved) ÷ sum(possible)
**Data structures / validation:**
- Date CHECKs use IS, because SQLite accepts a CHECK whose result is NULL,
  and date('21/09/2026') is NULL.
- Score <= max_score, overlapping memberships, and total = sum of scores span
  two tables, so the service layer must check them.
**Testing:** test | input | expected | actual | pass?
- S2 DNA day | 6 sessions of 6 + 1 DNA | 36 / 63 | 36 / 63 | ✓
- S3 absent day | 7 × absent | possible 0, % none | 0, none | ✓
- S19 AP day | 7 × AP | 100% | 100% | ✓
- Late + sent home | 1 of each | 0 out of 18 | 0 out of 18 | ✓
- Bad date | '21/09/2026' | rejected | rejected | ✓
- Weekend | Sat 26/09/2026 | rejected | rejected | ✓
- 200% status | full marks, not possible | rejected | rejected | ✓
- Two current groups | 2 open memberships | rejected | rejected | ✓
- Move group on 28/09 | close + open | old ends 27/09, new open | same | ✓
- Band at old gap | 50% | Amber | Amber | ✓
- Weekly % part-time | 1 full + 7 zero sessions | 12.5% (not 50%) | 12.5% | ✓
- Month boundary | 30/09 and 01/10 | separate months | separate | ✓
- Same 33 tests on schema v2 | – | 17 fail | 17 fail | ✓ (shows the fixes matter)
**Evidence to add:** pytest -v output (33 passed); same tests on v2 (17 failed);
a constraint error from the sqlite3 shell; the daily/weekly totals query result.
**Problems found and how they were fixed:**
- 200% possible → CHECKs on status flags (A).
- 50% had no heatmap colour → lower-limit bands (E).
- '21/09/2026' accepted → date CHECK with IS (B).
- Pupil could be in two groups → partial unique index (C).
- Notes said 6 sessions, workbook had 7 → confirmed 7.
**Client feedback (if shown):** none yet – client unavailable.