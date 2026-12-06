-- =====================================================================
-- Beacon: behaviour points & heatmaps for an SEMH school   (schema v3)
-- schema.sql  (SQLite 3; notes mark PostgreSQL changes)
--
-- Run:  python -c "import sqlite3;c=sqlite3.connect('beacon.db');c.executescript(open('database/schema.sql').read())"
-- Every connection must run:  PRAGMA foreign_keys = ON;
--
-- What changed from v2 (letters match the review in the design log)
--   A  session_statuses: CHECKs stop impossible flag combinations
--      (full marks without counting as possible gave 200%).
--   B  session_records: record_date must be a real weekday 'YYYY-MM-DD';
--      new updated_by column records who last edited (objective 6).
--   C  group_memberships: a pupil can have only one current group.
--   D  part_time_patterns: end_date cannot be before start_date.
--   E  heatmap_bands: max_percent removed so bands can never have gaps.
--   F  session_statuses: colour_hex for status cells on the heatmap.
--   G  guardians: is_active so parents can be deactivated (objective 16).
--   H  users: username is case-insensitive (emails).
--   I  new view pupil_weekly_totals (objectives 8 and 12).
--   J  new view pupil_monthly_totals (objective 13: top-ten poster).
--
-- Conventions: plural snake_case tables, PK <singular>_id, dates 'YYYY-MM-DD',
-- timestamps ISO-8601 TEXT (PostgreSQL: DATE / TIMESTAMPTZ), booleans 0/1
-- (PostgreSQL: BOOLEAN), soft delete with is_active.
--
-- SQLite gotcha used below: a CHECK only FAILS when its result is false.
-- If the result is NULL the row is accepted. date('21/09/2026') is NULL, so
-- "record_date = date(record_date)" would let bad dates through. "IS" never
-- returns NULL (NULL IS 'x' is false), so the date checks use IS.
-- =====================================================================

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------
-- 1. PEOPLE & ACCOUNTS
-- ---------------------------------------------------------------------

CREATE TABLE users (
    user_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    -- H: NOCASE so 'J.Smith@school.org' and 'j.smith@school.org' are one user.
    username        TEXT    NOT NULL UNIQUE COLLATE NOCASE, -- email for adults, code for pupils
    password_hash   TEXT,                             -- NULL if pupil uses a simpler login
    login_token     TEXT    UNIQUE,                   -- HASH of QR / picture-password token (pupils)
    role            TEXT    NOT NULL CHECK (role IN ('pupil','parent','staff','admin')),
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1)),
    last_login_at   TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE pupils (
    pupil_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER UNIQUE REFERENCES users(user_id),   -- NULL = no login
    first_name      TEXT    NOT NULL,
    last_name       TEXT    NOT NULL,
    preferred_name  TEXT,
    date_of_birth   TEXT,
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1))
);

CREATE TABLE staff (
    staff_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL UNIQUE REFERENCES users(user_id),
    first_name      TEXT    NOT NULL,
    last_name       TEXT    NOT NULL,
    job_title       TEXT,                             -- 'Teacher', 'TA', 'Pastoral Lead'
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1))
);

CREATE TABLE guardians (
    guardian_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER UNIQUE REFERENCES users(user_id),   -- NULL until invited
    first_name      TEXT    NOT NULL,
    last_name       TEXT    NOT NULL,
    email           TEXT,
    phone           TEXT,
    -- G: a parent with no login has no users row, so needs its own flag.
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1))
);

CREATE TABLE pupil_guardians (
    pupil_id        INTEGER NOT NULL REFERENCES pupils(pupil_id),
    guardian_id     INTEGER NOT NULL REFERENCES guardians(guardian_id),
    relationship    TEXT    NOT NULL,                 -- 'Mother', 'Foster carer'
    can_view_portal INTEGER NOT NULL DEFAULT 1 CHECK (can_view_portal IN (0,1)),
    PRIMARY KEY (pupil_id, guardian_id)
);

-- ---------------------------------------------------------------------
-- 2. GROUPS & THE SCHOOL DAY
-- ---------------------------------------------------------------------

-- The named groups from the spreadsheet: Lianas, Trees, Bryo's, Brazil...
CREATE TABLE teaching_groups (
    group_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL UNIQUE,
    display_order   INTEGER NOT NULL DEFAULT 0,
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1))
);

-- Dated membership: a pupil can change group from one week to the next.
-- Current group = the row where end_date IS NULL.
-- end_date is INCLUSIVE: the last day the pupil was in that group.
-- Moving on date D: old row end_date = the day before D, new row start_date = D.
CREATE TABLE group_memberships (
    membership_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    pupil_id        INTEGER NOT NULL REFERENCES pupils(pupil_id),
    group_id        INTEGER NOT NULL REFERENCES teaching_groups(group_id),
    start_date      TEXT    NOT NULL,
    end_date        TEXT,                              -- NULL = still in this group
    CHECK (end_date IS NULL OR end_date >= start_date)
);

-- C: at most ONE open (current) membership per pupil. A "partial" index only
-- covers rows matching its WHERE, so closed rows can repeat freely.
-- Overlapping past date ranges are checked in the service layer.
CREATE UNIQUE INDEX one_current_group
    ON group_memberships(pupil_id) WHERE end_date IS NULL;

CREATE TABLE group_staff (
    group_id        INTEGER NOT NULL REFERENCES teaching_groups(group_id),
    staff_id        INTEGER NOT NULL REFERENCES staff(staff_id),
    PRIMARY KEY (group_id, staff_id)
);

-- The 7 scored sessions of the day (confirmed): House Activity, L1, L2, DEAR,
-- L3, L4, L5.
CREATE TABLE periods (
    period_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL UNIQUE,
    start_time      TEXT,                              -- '09:00' (optional for now)
    end_time        TEXT,
    display_order   INTEGER NOT NULL,
    is_scored       INTEGER NOT NULL DEFAULT 1 CHECK (is_scored IN (0,1)),
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1))
);

-- ---------------------------------------------------------------------
-- 3. SCORING
-- ---------------------------------------------------------------------

-- Stay Safe, Show Respect, Be Responsible. max_score = 3 today.
-- If SLT switch to "1 point per value", set max_score = 1: totals become /3.
CREATE TABLE behaviour_criteria (
    criterion_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL UNIQUE,
    max_score       INTEGER NOT NULL DEFAULT 3 CHECK (max_score BETWEEN 1 AND 3),
    display_order   INTEGER NOT NULL,
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1))
);

-- Replaces the free text typed into the spreadsheet (Absent / abs / ab / DNA...).
-- The flags decide how each status affects a pupil's percentage.
CREATE TABLE session_statuses (
    code               TEXT    PRIMARY KEY,           -- 'scored', 'absent', 'dna'...
    label              TEXT    NOT NULL,
    counts_as_possible INTEGER NOT NULL CHECK (counts_as_possible IN (0,1)),
    awards_full_marks  INTEGER NOT NULL DEFAULT 0 CHECK (awards_full_marks IN (0,1)),
    needs_score        INTEGER NOT NULL DEFAULT 0 CHECK (needs_score IN (0,1)),
    -- F: heatmap colour for this status. NULL = colour the cell by its marks
    -- using heatmap_bands; a value = always this colour (e.g. grey for absent).
    colour_hex         TEXT,
    display_order      INTEGER NOT NULL,
    is_active          INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1)),
    -- A: full marks out of nothing would give over 100%.
    CHECK (awards_full_marks = 0 OR counts_as_possible = 1),
    -- A: a status cannot both need a typed score and award full marks.
    CHECK (NOT (awards_full_marks = 1 AND needs_score = 1))
);

-- One row per pupil, per date, per session: one cell of the old spreadsheet.
CREATE TABLE session_records (
    record_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    pupil_id        INTEGER NOT NULL REFERENCES pupils(pupil_id),
    record_date     TEXT    NOT NULL,
    period_id       INTEGER NOT NULL REFERENCES periods(period_id),
    group_id        INTEGER REFERENCES teaching_groups(group_id),  -- group at the time
    status_code     TEXT    NOT NULL DEFAULT 'scored' REFERENCES session_statuses(code),
    total           INTEGER CHECK (total IS NULL OR total >= 0),    -- sum of criterion scores
    max_possible    INTEGER NOT NULL,                  -- snapshot, e.g. 9 (survives a model change)
    comment         TEXT,
    recorded_by     INTEGER NOT NULL REFERENCES users(user_id),
    recorded_at     TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_by      INTEGER REFERENCES users(user_id),  -- B: who last edited (NULL = never)
    updated_at      TEXT,
    UNIQUE (pupil_id, record_date, period_id),
    CHECK (total IS NULL OR total <= max_possible),
    -- B: must be a real date written 'YYYY-MM-DD' (see the IS note at the top).
    CHECK (date(record_date) IS record_date),
    -- B: school days only. %w gives '0' = Sunday ... '6' = Saturday.
    CHECK (strftime('%w', record_date) BETWEEN '1' AND '5')
);

-- The 0-3 CHECK is only an outer safety limit (max_score can never exceed 3).
-- The real limit is behaviour_criteria.max_score; a CHECK cannot look up
-- another table, so the service layer validates each score against it.
CREATE TABLE criterion_scores (
    record_id       INTEGER NOT NULL REFERENCES session_records(record_id) ON DELETE CASCADE,
    criterion_id    INTEGER NOT NULL REFERENCES behaviour_criteria(criterion_id),
    score           INTEGER NOT NULL CHECK (score BETWEEN 0 AND 3),
    PRIMARY KEY (record_id, criterion_id)
);

-- Part-time timetables: pre-fill "not required" so % is automatic.
CREATE TABLE part_time_patterns (
    pattern_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    pupil_id        INTEGER NOT NULL REFERENCES pupils(pupil_id),
    day_of_week     INTEGER NOT NULL CHECK (day_of_week BETWEEN 1 AND 5),   -- 1 = Monday
    period_id       INTEGER NOT NULL REFERENCES periods(period_id),
    status_code     TEXT    NOT NULL DEFAULT 'not_required' REFERENCES session_statuses(code),
    start_date      TEXT    NOT NULL,
    end_date        TEXT,
    UNIQUE (pupil_id, day_of_week, period_id, start_date),
    CHECK (end_date IS NULL OR end_date >= start_date)          -- D
);

-- ---------------------------------------------------------------------
-- 4. HEATMAP & REWARDS SETTINGS (thresholds still to confirm with client)
-- ---------------------------------------------------------------------

-- E: each band has only a lower limit. A value gets the band with the highest
-- min_percent that is <= the value, so every value from 0 to 100 always has
-- exactly one band (no gaps, no overlaps). Same rule as reward_tiers.
-- Bands work on a percentage, so they still apply if scores become /3.
CREATE TABLE heatmap_bands (
    band_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    label           TEXT    NOT NULL,                  -- 'Red', 'Amber', 'Green'
    min_percent     REAL    NOT NULL UNIQUE CHECK (min_percent BETWEEN 0 AND 100),
    colour_hex      TEXT    NOT NULL                   -- '#E5484D'
);

-- % of marks achieved -> value of reward (problem 4 / reward system).
CREATE TABLE reward_tiers (
    tier_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL,                  -- 'Gold', 'Silver'...
    min_percent     REAL    NOT NULL CHECK (min_percent BETWEEN 0 AND 100),
    description     TEXT                               -- what the reward is worth
);

-- ---------------------------------------------------------------------
-- 5. AUDIT
-- ---------------------------------------------------------------------

CREATE TABLE audit_log (
    log_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER REFERENCES users(user_id),
    action          TEXT    NOT NULL CHECK (action IN ('create','update','delete','login')),
    table_name      TEXT    NOT NULL,
    record_id       INTEGER,
    old_values      TEXT,   -- JSON
    new_values      TEXT,   -- JSON
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ---------------------------------------------------------------------
-- 6. VIEWS: the percentage rules live in one place
-- ---------------------------------------------------------------------

-- Marks achieved and achievable for every recorded session.
CREATE VIEW session_marks AS
SELECT r.record_id, r.pupil_id, r.record_date, r.period_id, r.group_id, r.status_code,
       CASE WHEN s.awards_full_marks = 1 THEN r.max_possible
            WHEN s.counts_as_possible = 1 THEN COALESCE(r.total, 0)
            ELSE 0 END                                         AS achieved,
       CASE WHEN s.counts_as_possible = 1 THEN r.max_possible
            ELSE 0 END                                         AS possible
FROM session_records r
JOIN session_statuses s ON s.code = r.status_code;

-- Daily totals (the old "Total" column) for any date range query.
CREATE VIEW pupil_daily_totals AS
SELECT pupil_id, record_date,
       SUM(achieved) AS achieved,
       SUM(possible) AS possible,
       CASE WHEN SUM(possible) = 0 THEN NULL
            ELSE ROUND(100.0 * SUM(achieved) / SUM(possible), 1) END AS percent
FROM session_marks
GROUP BY pupil_id, record_date;

-- I: weekly totals (the old summary sheet). Built from session_marks, NOT by
-- averaging daily percents, so a half day counts half as much as a full day.
-- week_start = that week's Monday: step back 6 days, then forward to the next
-- Monday ('weekday 1'), which always lands on the Monday of the same week.
CREATE VIEW pupil_weekly_totals AS
SELECT pupil_id,
       date(record_date, '-6 days', 'weekday 1') AS week_start,
       SUM(achieved) AS achieved,
       SUM(possible) AS possible,
       CASE WHEN SUM(possible) = 0 THEN NULL
            ELSE ROUND(100.0 * SUM(achieved) / SUM(possible), 1) END AS percent
FROM session_marks
GROUP BY pupil_id, week_start;

-- J: monthly totals for the poster (top ten pupils in a month). month = 'YYYY-MM'.
-- Choosing and ordering the top ten is a rule, so it lives in the service layer.
CREATE VIEW pupil_monthly_totals AS
SELECT pupil_id,
       strftime('%Y-%m', record_date) AS month,
       SUM(achieved) AS achieved,
       SUM(possible) AS possible,
       CASE WHEN SUM(possible) = 0 THEN NULL
            ELSE ROUND(100.0 * SUM(achieved) / SUM(possible), 1) END AS percent
FROM session_marks
GROUP BY pupil_id, month;

-- ---------------------------------------------------------------------
-- 7. INDEXES
-- ---------------------------------------------------------------------
CREATE INDEX idx_records_date          ON session_records(record_date);
CREATE INDEX idx_records_pupil_date    ON session_records(pupil_id, record_date);
CREATE INDEX idx_memberships_pupil     ON group_memberships(pupil_id, start_date);
CREATE INDEX idx_audit_table_record    ON audit_log(table_name, record_id);
