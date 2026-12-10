"""Tests for Layer 2a: app/db.py, the settings/groups/pupils repositories and
database/seed_demo.py.

Fixtures `db` and `demo_db` come from tests/conftest.py. All pupils are
fictional. Score maximums are always read from the database.
"""
import sqlite3

import pytest

from app.db import get_connection, init_db
from app.repositories import groups, pupils, settings
from database.seed_demo import seed_demo

MONDAY = "2026-09-21"
SUNDAY_BEFORE_MOVE = "2026-09-27"
MOVE_DAY = "2026-09-28"          # the next Monday


# ------------------------------------------------------------- app/db.py --

def test_foreign_keys_are_on(db):
    assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_rows_read_by_column_name(db):
    row = db.execute("SELECT name FROM periods ORDER BY display_order").fetchone()
    assert row["name"] == "House Activity"


def test_bad_foreign_key_rejected(db):
    """Proves the PRAGMA actually works: pupil 999 does not exist."""
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO group_memberships (pupil_id, group_id, start_date)"
                   " VALUES (999, 1, ?)", (MONDAY,))


# ---------------------------------------------------------------- settings --

def test_periods_in_timetable_order(db):
    names = [p["name"] for p in settings.list_periods(db)]
    assert names == ["House Activity", "L1", "L2", "DEAR", "L3", "L4", "L5"]


def test_inactive_period_hidden_unless_asked(db):
    db.execute("UPDATE periods SET is_active = 0 WHERE name = 'DEAR'")
    assert "DEAR" not in [p["name"] for p in settings.list_periods(db)]
    assert "DEAR" in [p["name"] for p in settings.list_periods(db, active_only=False)]


def test_criteria_max_score_comes_from_database(db):
    """If SLT switch to 1 point per value, the repository must report it."""
    db.execute("UPDATE behaviour_criteria SET max_score = 1")
    criteria = settings.list_criteria(db)
    assert len(criteria) == 3
    assert all(c["max_score"] == 1 for c in criteria)


def test_all_nine_statuses_listed_in_order(db):
    codes = [s["code"] for s in settings.list_statuses(db)]
    assert codes == ["scored", "dna", "absent", "not_required", "ap",
                     "late", "home", "appointment", "rest_day"]


def test_get_status_flags(db):
    ap = settings.get_status(db, "ap")
    assert (ap["counts_as_possible"], ap["awards_full_marks"], ap["needs_score"]) == (1, 1, 0)


def test_get_unknown_status_is_none(db):
    assert settings.get_status(db, "nope") is None


# ------------------------------------------------------------------ groups --

def test_nine_groups_in_display_order(db):
    names = [g["name"] for g in groups.list_groups(db)]
    assert len(names) == 9
    assert names[0] == "Lianas" and names[-1] == "Nexus"


def test_get_missing_group_is_none(db):
    assert groups.get_group(db, 999) is None


# ------------------------------------------------------------------ pupils --

def test_create_then_get(db):
    pid = pupils.create_pupil(db, "Ava", "Testpupil", "Avi", "2014-05-01")
    row = pupils.get_pupil(db, pid)
    assert (row["first_name"], row["last_name"], row["preferred_name"],
            row["date_of_birth"], row["is_active"]) == ("Ava", "Testpupil", "Avi", "2014-05-01", 1)


def test_get_missing_pupil_is_none(db):
    assert pupils.get_pupil(db, 999) is None


def test_list_sorted_by_last_then_first_name(db):
    pupils.create_pupil(db, "Zed", "Brook")
    pupils.create_pupil(db, "Amy", "Cole")
    pupils.create_pupil(db, "Bea", "Brook")
    names = [(p["first_name"], p["last_name"]) for p in pupils.list_pupils(db)]
    assert names == [("Bea", "Brook"), ("Zed", "Brook"), ("Amy", "Cole")]


def test_update_pupil(db):
    pid = pupils.create_pupil(db, "Ava", "Testpupil")
    assert pupils.update_pupil(db, pid, "Ava", "Newname", "A", None) is True
    assert pupils.get_pupil(db, pid)["last_name"] == "Newname"


def test_update_missing_pupil_returns_false(db):
    assert pupils.update_pupil(db, 999, "No", "One", None, None) is False


def test_deactivated_pupil_hidden_but_kept(db):
    pid = pupils.create_pupil(db, "Ava", "Testpupil")
    assert pupils.set_pupil_active(db, pid, False) is True
    assert pid not in [p["pupil_id"] for p in pupils.list_pupils(db)]
    assert pid in [p["pupil_id"] for p in pupils.list_pupils(db, active_only=False)]
    assert pupils.get_pupil(db, pid)["is_active"] == 0


def test_injection_attempt_stored_as_plain_text(db):
    """Parameterised queries: the 'name' is data, never run as SQL."""
    nasty = "O'Brien'); DROP TABLE pupils;--"
    pid = pupils.create_pupil(db, "Ava", nasty)
    assert pupils.get_pupil(db, pid)["last_name"] == nasty
    assert len(pupils.list_pupils(db)) == 1          # table still exists


def test_changes_are_committed(tmp_path):
    """A second connection sees the pupil, so create_pupil really committed."""
    path = str(tmp_path / "commit.db")
    first = get_connection(path)
    init_db(first)
    pupils.create_pupil(first, "Ava", "Testpupil")
    second = get_connection(path)
    assert len(pupils.list_pupils(second)) == 1
    first.close()
    second.close()


# ------------------------------------------------------------- memberships --

@pytest.fixture
def pupil(db):
    """One fictional pupil with no group yet."""
    return pupils.create_pupil(db, "Rio", "Testpupil")


def test_no_group_before_first_move(db, pupil):
    assert groups.current_group(db, pupil) is None


def test_first_move_sets_current_group(db, pupil):
    groups.move_pupil(db, pupil, 1, MONDAY)
    current = groups.current_group(db, pupil)
    assert (current["group_id"], current["start_date"]) == (1, MONDAY)


def test_move_closes_old_group_on_day_before(db, pupil):
    """Objective 3: history kept, end_date inclusive."""
    groups.move_pupil(db, pupil, 1, MONDAY)
    groups.move_pupil(db, pupil, 2, MOVE_DAY)
    history = [(m["group_id"], m["start_date"], m["end_date"])
               for m in groups.list_memberships(db, pupil)]
    assert history == [(1, MONDAY, SUNDAY_BEFORE_MOVE), (2, MOVE_DAY, None)]
    assert groups.current_group(db, pupil)["group_id"] == 2


@pytest.mark.parametrize("on_date, old_group_has_pupil, new_group_has_pupil", [
    ("2026-09-25", True, False),    # Friday before the move
    (SUNDAY_BEFORE_MOVE, True, False),   # last day in old group (inclusive end)
    (MOVE_DAY, False, True),        # first day in new group
    ("2026-10-05", False, True),    # later, open membership
])
def test_pupils_in_group_on_boundaries(db, pupil, on_date, old_group_has_pupil, new_group_has_pupil):
    groups.move_pupil(db, pupil, 1, MONDAY)
    groups.move_pupil(db, pupil, 2, MOVE_DAY)
    in_old = pupil in [p["pupil_id"] for p in groups.pupils_in_group_on(db, 1, on_date)]
    in_new = pupil in [p["pupil_id"] for p in groups.pupils_in_group_on(db, 2, on_date)]
    assert (in_old, in_new) == (old_group_has_pupil, new_group_has_pupil)


def test_not_in_group_before_start_date(db, pupil):
    groups.move_pupil(db, pupil, 1, MOVE_DAY)
    assert groups.pupils_in_group_on(db, 1, MONDAY) == []


def test_inactive_pupil_still_in_past_group(db, pupil):
    groups.move_pupil(db, pupil, 1, MONDAY)
    pupils.set_pupil_active(db, pupil, False)
    rows = groups.pupils_in_group_on(db, 1, MONDAY)
    assert [(r["pupil_id"], r["is_active"]) for r in rows] == [(pupil, 0)]


def test_failed_move_is_rolled_back(db, pupil):
    """Group 999 makes the INSERT fail AFTER the UPDATE closed the old row.
    The transaction must undo the UPDATE, so the pupil keeps their group."""
    groups.move_pupil(db, pupil, 1, MONDAY)
    with pytest.raises(sqlite3.IntegrityError):
        groups.move_pupil(db, pupil, 999, MOVE_DAY)
    current = groups.current_group(db, pupil)
    assert current is not None and current["group_id"] == 1
    assert len(groups.list_memberships(db, pupil)) == 1


# --------------------------------------------------------------- demo seed --

def test_demo_uses_every_status(demo_db):
    used = {r[0] for r in demo_db.execute("SELECT DISTINCT status_code FROM session_records")}
    assert used == {s["code"] for s in settings.list_statuses(demo_db)}


def test_demo_every_group_has_pupils(demo_db):
    for g in groups.list_groups(demo_db):
        assert len(groups.pupils_in_group_on(demo_db, g["group_id"], MONDAY)) > 0


def test_demo_has_ten_school_days(demo_db):
    days = demo_db.execute("SELECT COUNT(DISTINCT record_date) FROM session_records").fetchone()[0]
    assert days == 10


def test_demo_scores_obey_service_rules(demo_db):
    """Scored: criterion scores add up to total, each <= its max_score.
    Every other status: total NULL and no criterion scores."""
    bad_totals = demo_db.execute(
        "SELECT r.record_id FROM session_records r"
        " LEFT JOIN criterion_scores c ON c.record_id = r.record_id"
        " WHERE r.status_code = 'scored'"
        " GROUP BY r.record_id HAVING r.total IS NOT SUM(c.score)").fetchall()
    over_max = demo_db.execute(
        "SELECT * FROM criterion_scores s JOIN behaviour_criteria b USING (criterion_id)"
        " WHERE s.score > b.max_score").fetchall()
    status_only = demo_db.execute(
        "SELECT r.record_id FROM session_records r"
        " LEFT JOIN criterion_scores c ON c.record_id = r.record_id"
        " WHERE r.status_code <> 'scored'"
        "   AND (r.total IS NOT NULL OR c.record_id IS NOT NULL)").fetchall()
    assert (bad_totals, over_max, status_only) == ([], [], [])


def test_demo_max_possible_matches_criteria(demo_db):
    expected = sum(c["max_score"] for c in settings.list_criteria(demo_db))
    values = {r[0] for r in demo_db.execute("SELECT DISTINCT max_possible FROM session_records")}
    assert values == {expected}


def test_demo_record_group_matches_membership(demo_db):
    """Each record's group_id is the group the pupil was in on that date."""
    mismatches = demo_db.execute(
        "SELECT r.record_id FROM session_records r"
        " WHERE NOT EXISTS (SELECT 1 FROM group_memberships m"
        "   WHERE m.pupil_id = r.pupil_id AND m.group_id = r.group_id"
        "     AND m.start_date <= r.record_date"
        "     AND (m.end_date IS NULL OR m.end_date >= r.record_date))").fetchall()
    assert mismatches == []


def test_demo_has_a_group_move(demo_db):
    moved = demo_db.execute("SELECT pupil_id FROM group_memberships"
                            " GROUP BY pupil_id HAVING COUNT(*) > 1").fetchall()
    assert len(moved) == 1


def test_demo_is_repeatable():
    """Same fixed random seed -> identical data on every run."""
    def build():
        conn = get_connection(":memory:")
        init_db(conn)
        seed_demo(conn)
        rows = conn.execute("SELECT pupil_id, record_date, period_id, status_code, total"
                            " FROM session_records ORDER BY record_id").fetchall()
        conn.close()
        return [tuple(r) for r in rows]
    assert build() == build()
