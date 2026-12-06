"""Tests for the data layer: database/schema.sql (v3) + database/seed_reference.sql.

Each test builds a fresh in-memory database, so tests never affect each other.
All pupils are fictional. Score maximums are read from the database, never
hard-coded, so these tests still pass if SLT switch to 1 point per value.
"""
import sqlite3
from pathlib import Path

import pytest

DB_DIR = Path(__file__).resolve().parent.parent / "database"

MONDAY = "2026-09-21"      # the workbook week used in the brief
FRIDAY = "2026-09-25"
NEXT_MONDAY = "2026-09-28"


# ---------------------------------------------------------------- fixtures --

@pytest.fixture
def db():
    """A new database with the schema and reference data loaded."""
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript((DB_DIR / "schema.sql").read_text())
    conn.executescript((DB_DIR / "seed_reference.sql").read_text())
    conn.execute("INSERT INTO users (username, role) VALUES ('teacher@beacon.test', 'staff')")
    return conn


# ----------------------------------------------------------------- helpers --

def session_max(db):
    """Max marks for one session = sum of the criteria maximums (9 today)."""
    return db.execute(
        "SELECT SUM(max_score) FROM behaviour_criteria WHERE is_active = 1"
    ).fetchone()[0]


def period_ids(db):
    """Ids of the scored periods in timetable order."""
    rows = db.execute(
        "SELECT period_id FROM periods WHERE is_scored = 1 ORDER BY display_order"
    ).fetchall()
    return [r[0] for r in rows]


def add_pupil(db, first="Ava", last="Testpupil"):
    """Insert a fictional pupil and return their id."""
    cur = db.execute("INSERT INTO pupils (first_name, last_name) VALUES (?, ?)", (first, last))
    return cur.lastrowid


def add_record(db, pupil_id, date, period_id, status="scored", total=None):
    """Insert one session record (one spreadsheet cell)."""
    db.execute(
        "INSERT INTO session_records (pupil_id, record_date, period_id, status_code,"
        " total, max_possible, recorded_by) VALUES (?, ?, ?, ?, ?, ?, 1)",
        (pupil_id, date, period_id, status, total, session_max(db)),
    )


def band_for(db, percent):
    """Heatmap band rule: the band with the highest min_percent <= percent."""
    row = db.execute(
        "SELECT label FROM heatmap_bands WHERE min_percent <= ?"
        " ORDER BY min_percent DESC LIMIT 1", (percent,)
    ).fetchone()
    return row[0] if row else None


# ------------------------------------------------------- reference data --

def test_seed_has_seven_scored_sessions(db):
    assert len(period_ids(db)) == 7


def test_seed_statuses_match_confirmed_table(db):
    """Flags match the status table confirmed from the sample spreadsheet."""
    expected = {  # code: (counts_as_possible, awards_full_marks)
        "scored": (1, 0), "dna": (1, 0), "absent": (0, 0), "not_required": (0, 0),
        "ap": (1, 1), "late": (1, 0), "home": (1, 0),
        "appointment": (0, 0), "rest_day": (0, 0),
    }
    rows = db.execute(
        "SELECT code, counts_as_possible, awards_full_marks FROM session_statuses"
    ).fetchall()
    assert {c: (p, f) for c, p, f in rows} == expected


def test_only_no_data_statuses_have_fixed_colour(db):
    """F: grey for statuses with no possible marks; others coloured by marks."""
    rows = db.execute(
        "SELECT code FROM session_statuses WHERE (colour_hex IS NULL) = (counts_as_possible = 0)"
    ).fetchall()
    assert rows == []


# ------------------------------------------- worked examples from the brief --

def test_s2_one_dna_day(db):
    """Six sessions of 6 marks + one DNA = 36 out of 7 sessions' marks."""
    pupil = add_pupil(db, "Sam", "Example")
    periods = period_ids(db)
    for p in periods[:-1]:
        add_record(db, pupil, MONDAY, p, total=6)
    add_record(db, pupil, MONDAY, periods[-1], status="dna")
    achieved, possible = db.execute(
        "SELECT achieved, possible FROM pupil_daily_totals WHERE pupil_id = ?", (pupil,)
    ).fetchone()
    assert achieved == 36
    assert possible == len(periods) * session_max(db)       # 63 today


def test_s3_absent_all_day_is_no_data(db):
    pupil = add_pupil(db, "Rio", "Example")
    for p in period_ids(db):
        add_record(db, pupil, MONDAY, p, status="absent")
    possible, percent = db.execute(
        "SELECT possible, percent FROM pupil_daily_totals WHERE pupil_id = ?", (pupil,)
    ).fetchone()
    assert possible == 0
    assert percent is None


def test_s19_ap_day_is_full_marks(db):
    pupil = add_pupil(db, "Kit", "Example")
    for p in period_ids(db):
        add_record(db, pupil, MONDAY, p, status="ap")
    achieved, possible, percent = db.execute(
        "SELECT achieved, possible, percent FROM pupil_daily_totals WHERE pupil_id = ?", (pupil,)
    ).fetchone()
    assert achieved == possible
    assert percent == 100.0


def test_late_and_sent_home_count_as_zero(db):
    pupil = add_pupil(db)
    p1, p2 = period_ids(db)[:2]
    add_record(db, pupil, MONDAY, p1, status="late")
    add_record(db, pupil, MONDAY, p2, status="home")
    achieved, possible = db.execute(
        "SELECT achieved, possible FROM pupil_daily_totals WHERE pupil_id = ?", (pupil,)
    ).fetchone()
    assert achieved == 0
    assert possible == 2 * session_max(db)


# -------------------------------------------------- A: impossible statuses --

def test_full_marks_without_possible_rejected(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO session_statuses (code, label, counts_as_possible,"
            " awards_full_marks, display_order) VALUES ('bad', 'Bad', 0, 1, 99)"
        )


def test_full_marks_and_needs_score_rejected(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO session_statuses (code, label, counts_as_possible,"
            " awards_full_marks, needs_score, display_order) VALUES ('bad', 'Bad', 1, 1, 1, 99)"
        )


# ------------------------------------------------- B: dates and updated_by --

@pytest.mark.parametrize("bad_date", ["21/09/2026", "2026-9-21", "2026-02-30", "not a date"])
def test_badly_formatted_date_rejected(db, bad_date):
    pupil = add_pupil(db)
    with pytest.raises(sqlite3.IntegrityError):
        add_record(db, pupil, bad_date, period_ids(db)[0], total=5)


@pytest.mark.parametrize("weekend", ["2026-09-26", "2026-09-27"])   # Sat, Sun
def test_weekend_date_rejected(db, weekend):
    pupil = add_pupil(db)
    with pytest.raises(sqlite3.IntegrityError):
        add_record(db, pupil, weekend, period_ids(db)[0], total=5)


def test_updated_by_records_editor(db):
    pupil = add_pupil(db)
    add_record(db, pupil, MONDAY, period_ids(db)[0], total=5)
    db.execute("UPDATE session_records SET total = 7, updated_by = 1,"
               " updated_at = datetime('now') WHERE pupil_id = ?", (pupil,))
    assert db.execute("SELECT updated_by FROM session_records").fetchone()[0] == 1


# ------------------------------------------------------ C: one current group --

def test_two_current_groups_rejected(db):
    pupil = add_pupil(db)
    db.execute("INSERT INTO group_memberships (pupil_id, group_id, start_date) VALUES (?, 1, ?)",
               (pupil, MONDAY))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO group_memberships (pupil_id, group_id, start_date)"
                   " VALUES (?, 2, ?)", (pupil, NEXT_MONDAY))


def test_move_group_keeps_history(db):
    """Objective 3: close the old row (inclusive end), open a new one."""
    pupil = add_pupil(db)
    db.execute("INSERT INTO group_memberships (pupil_id, group_id, start_date) VALUES (?, 1, ?)",
               (pupil, MONDAY))
    db.execute("UPDATE group_memberships SET end_date = date(?, '-1 day')"
               " WHERE pupil_id = ? AND end_date IS NULL", (NEXT_MONDAY, pupil))
    db.execute("INSERT INTO group_memberships (pupil_id, group_id, start_date) VALUES (?, 2, ?)",
               (pupil, NEXT_MONDAY))
    rows = db.execute("SELECT group_id, end_date FROM group_memberships WHERE pupil_id = ?"
                      " ORDER BY start_date", (pupil,)).fetchall()
    assert rows == [(1, "2026-09-27"), (2, None)]


# ------------------------------------------------------ D: part-time dates --

def test_part_time_end_before_start_rejected(db):
    pupil = add_pupil(db)
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO part_time_patterns (pupil_id, day_of_week, period_id,"
                   " start_date, end_date) VALUES (?, 1, ?, ?, ?)",
                   (pupil, period_ids(db)[0], NEXT_MONDAY, MONDAY))


# ---------------------------------------------------- E: heatmap bands --

@pytest.mark.parametrize("percent, label", [
    (0, "Red"), (44.4, "Red"), (49.9, "Red"), (50, "Amber"),
    (77.8, "Amber"), (84.99, "Amber"), (85, "Green"), (100, "Green"),
])
def test_every_percent_has_a_band(db, percent, label):
    assert band_for(db, percent) == label


def test_duplicate_band_start_rejected(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO heatmap_bands (label, min_percent, colour_hex)"
                   " VALUES ('Dup', 50, '#000000')")


# ------------------------------------------------------ G: guardians --

def test_guardian_active_by_default_and_deactivatable(db):
    cur = db.execute("INSERT INTO guardians (first_name, last_name) VALUES ('Pat', 'Carer')")
    gid = cur.lastrowid
    assert db.execute("SELECT is_active FROM guardians WHERE guardian_id = ?", (gid,)).fetchone()[0] == 1
    db.execute("UPDATE guardians SET is_active = 0 WHERE guardian_id = ?", (gid,))
    assert db.execute("SELECT is_active FROM guardians WHERE guardian_id = ?", (gid,)).fetchone()[0] == 0


# ------------------------------------------------ H: usernames ignore case --

def test_username_unique_ignoring_case(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO users (username, role) VALUES ('TEACHER@beacon.test', 'staff')")


# ----------------------------------------------------- I: weekly totals --

def test_week_groups_monday_to_friday(db):
    pupil = add_pupil(db)
    p = period_ids(db)[0]
    for day in (MONDAY, FRIDAY, NEXT_MONDAY):
        add_record(db, pupil, day, p, total=5)
    weeks = db.execute("SELECT week_start, achieved FROM pupil_weekly_totals"
                       " WHERE pupil_id = ? ORDER BY week_start", (pupil,)).fetchall()
    assert weeks == [(MONDAY, 10), (NEXT_MONDAY, 5)]


def test_weekly_percent_is_not_average_of_daily(db):
    """Part-time pupil: 1 full-marks session Monday, 7 zero sessions Friday.
    Correct: max / (8 * max) = 12.5%. Averaging daily % would give 50%."""
    pupil = add_pupil(db)
    periods = period_ids(db)
    add_record(db, pupil, MONDAY, periods[0], total=session_max(db))
    for p in periods:
        add_record(db, pupil, FRIDAY, p, total=0)
    percent = db.execute("SELECT percent FROM pupil_weekly_totals WHERE pupil_id = ?",
                         (pupil,)).fetchone()[0]
    assert percent == 12.5


# ---------------------------------------------------- J: monthly totals --

def test_month_groups_by_calendar_month(db):
    pupil = add_pupil(db)
    p = period_ids(db)[0]
    add_record(db, pupil, "2026-09-30", p, total=4)   # Wednesday, September
    add_record(db, pupil, "2026-10-01", p, total=6)   # Thursday, October (same week)
    months = db.execute("SELECT month, achieved FROM pupil_monthly_totals"
                        " WHERE pupil_id = ? ORDER BY month", (pupil,)).fetchall()
    assert months == [("2026-09", 4), ("2026-10", 6)]
