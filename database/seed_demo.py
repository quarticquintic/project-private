"""Fictional demo data for Beacon: for demos, screenshots and tests.

Run from the project folder:
    python -m database.seed_demo beacon.db            # refuses if beacon.db exists
    python -m database.seed_demo beacon.db --reset    # deletes it and starts again

Layer 1 (Data): this file writes plain SQL and does NOT call the repositories,
because a layer may only call the layer below it. It still obeys the rules the
service layer will enforce: scores <= max_score, total = sum of the scores,
status-only records have total NULL, max_possible read from the database.

All names are invented. A fixed random seed means every run gives exactly the
same data, so screenshots and tests can be repeated.

What the data shows (27 pupils, 3 per group, 2 school weeks from 21/09/2026):
- every session status at least once (fixed cases below);
- one pupil moves group on the second Monday (objective 3);
- one part-time pupil with "not required" sessions (objective 11);
- one pupil who left after week 1 and is now inactive.
"""
import argparse
import random
import sys
from datetime import date, timedelta
from pathlib import Path

RANDOM_SEED = 2026                 # change it and the data changes; keep it fixed
FIRST_DAY = date(2026, 9, 21)      # Monday of the workbook week in the brief
NUMBER_OF_DAYS = 10                # two school weeks
PUPILS_PER_GROUP = 3

FIRST_NAMES = [
    "Ava", "Ben", "Cara", "Dev", "Ella", "Finn", "Gus", "Hana", "Isla",
    "Jay", "Kit", "Lola", "Milo", "Nia", "Ollie", "Pip", "Quinn", "Rio",
    "Sam", "Tia", "Umar", "Vik", "Wren", "Xander", "Yara", "Zac", "Remy",
]
LAST_NAMES = [   # invented surnames: check none match a real pupil
    "Ashgrove", "Brindlemoor", "Cobblewick", "Dunfeather", "Elmsworth",
    "Fernhollow", "Glimmerton", "Hazelbrook", "Ivyrock", "Juniperley",
    "Kettlemere", "Larkspurr", "Mossbank", "Nettlecombe", "Oakhurst-Vale",
    "Pebbleworth", "Quillfeather", "Rushmoorby", "Sorrelgate", "Thistlewood",
    "Umberfield", "Valewhistle", "Willowmead", "Yarrowby", "Zephyrwood",
    "Bramblecott", "Cloverdun",
]

# Which pupil (by position, 0-26) plays each special part.
MOVER, PART_TIMER, LEAVER = 0, 13, 26
MOVE_DAY, LEAVE_AFTER_DAY = 5, 4          # day indexes: 5 = Mon 28/09, 4 = Fri 25/09
PART_TIME_PERIODS = ("L4", "L5")         # the part-timer goes home after L3

# Fixed cases so every status appears: (pupil, day index, status, periods).
# periods None = the whole day.
FIXED_CASES = [
    (1, 0, "absent", None),            # like S3: absent all day -> no data
    (2, 1, "ap", None),                # like S19: AP all day -> full marks
    (3, 0, "dna", ("L5",)),            # like S2: one DNA
    (4, 2, "late", ("House Activity",)),
    (5, 3, "home", ("L3", "L4", "L5")),
    (6, 4, "appointment", ("L2",)),
    (7, 7, "rest_day", None),
]


def school_days(first_day, count):
    """The first `count` weekdays from first_day, as 'YYYY-MM-DD' strings."""
    days, d = [], first_day
    while len(days) < count:
        if d.weekday() < 5:                     # 0 = Monday ... 4 = Friday
            days.append(d.isoformat())
        d += timedelta(days=1)
    return days


def _read_reference(conn):
    """Criteria, periods and groups from the database, never hard-coded."""
    criteria = conn.execute(
        "SELECT criterion_id, max_score FROM behaviour_criteria"
        " WHERE is_active = 1 ORDER BY display_order").fetchall()
    periods = conn.execute(
        "SELECT period_id, name FROM periods WHERE is_active = 1 AND is_scored = 1"
        " ORDER BY display_order").fetchall()
    groups = [row[0] for row in conn.execute(
        "SELECT group_id FROM teaching_groups WHERE is_active = 1"
        " ORDER BY display_order")]
    return criteria, periods, groups


def _add_staff_user(conn):
    """The demo teacher who 'recorded' every session (recorded_by needs a user)."""
    cur = conn.execute("INSERT INTO users (username, role)"
                       " VALUES ('demo.teacher@beacon.test', 'staff')")
    conn.execute("INSERT INTO staff (user_id, first_name, last_name, job_title)"
                 " VALUES (?, 'Demo', 'Teacher', 'Teacher')", (cur.lastrowid,))
    return cur.lastrowid


def _add_pupils(conn, groups, days):
    """Insert pupils and memberships. Returns {pupil_id: [group_id or None per day]}."""
    pupil_groups = {}
    for i, (first, last) in enumerate(zip(FIRST_NAMES, LAST_NAMES)):
        pid = conn.execute("INSERT INTO pupils (first_name, last_name) VALUES (?, ?)",
                           (first, last)).lastrowid
        group = groups[i // PUPILS_PER_GROUP]
        by_day = [group] * len(days)
        if i == MOVER:                          # closed row + open row, as in move_pupil
            new_group = groups[(i // PUPILS_PER_GROUP) + 1]
            _membership(conn, pid, group, days[0], _day_before(days[MOVE_DAY]))
            _membership(conn, pid, new_group, days[MOVE_DAY], None)
            by_day[MOVE_DAY:] = [new_group] * (len(days) - MOVE_DAY)
        elif i == LEAVER:                       # left school after week 1
            _membership(conn, pid, group, days[0], days[LEAVE_AFTER_DAY])
            by_day[LEAVE_AFTER_DAY + 1:] = [None] * (len(days) - LEAVE_AFTER_DAY - 1)
            conn.execute("UPDATE pupils SET is_active = 0 WHERE pupil_id = ?", (pid,))
        else:
            _membership(conn, pid, group, days[0], None)
        pupil_groups[pid] = by_day
    return pupil_groups


def _membership(conn, pupil_id, group_id, start, end):
    conn.execute("INSERT INTO group_memberships (pupil_id, group_id, start_date, end_date)"
                 " VALUES (?, ?, ?, ?)", (pupil_id, group_id, start, end))


def _day_before(iso_day):
    return (date.fromisoformat(iso_day) - timedelta(days=1)).isoformat()


def _add_part_time_pattern(conn, pupil_id, periods):
    """The part-timer is 'not required' for the last sessions every weekday."""
    for day_of_week in range(1, 6):
        for period_id, name in periods:
            if name in PART_TIME_PERIODS:
                conn.execute(
                    "INSERT INTO part_time_patterns (pupil_id, day_of_week, period_id,"
                    " start_date) VALUES (?, ?, ?, ?)",
                    (pupil_id, day_of_week, period_id, FIRST_DAY.isoformat()))


def _status_for(pupil_index, day_index, period_name):
    """Which status a session gets: a fixed case, part-time, or 'scored'."""
    for who, day, status, which in FIXED_CASES:
        if who == pupil_index and day == day_index and (which is None or period_name in which):
            return status
    if pupil_index == PART_TIMER and period_name in PART_TIME_PERIODS:
        return "not_required"
    return "scored"


def _scores(rng, level, criteria):
    """Random scores near the pupil's usual level, each between 0 and max_score."""
    scores = []
    for criterion_id, max_score in criteria:
        value = round(max_score * rng.gauss(level, 0.25))
        scores.append((criterion_id, min(max(value, 0), max_score)))
    return scores


def _add_record(conn, rng, record, criteria, max_possible, level):
    """Insert one session record, plus criterion scores if it is scored."""
    pupil_id, day, period_id, group_id, status, user_id = record
    scores = _scores(rng, level, criteria) if status == "scored" else []
    total = sum(s for _, s in scores) if scores else None      # status-only -> NULL
    record_id = conn.execute(
        "INSERT INTO session_records (pupil_id, record_date, period_id, group_id,"
        " status_code, total, max_possible, recorded_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (pupil_id, day, period_id, group_id, status, total, max_possible, user_id),
    ).lastrowid
    conn.executemany("INSERT INTO criterion_scores (record_id, criterion_id, score)"
                     " VALUES (?, ?, ?)", [(record_id, c, s) for c, s in scores])


def seed_demo(conn):
    """Add all demo data to a database that already has the schema and reference data.

    Runs as one transaction ("with conn:"), so a failure leaves nothing half-added.
    """
    rng = random.Random(RANDOM_SEED)       # own generator: same numbers every run
    criteria, periods, groups = _read_reference(conn)
    max_possible = sum(max_score for _, max_score in criteria)   # 9 today, 3 if /3
    days = school_days(FIRST_DAY, NUMBER_OF_DAYS)
    with conn:
        user_id = _add_staff_user(conn)
        pupil_groups = _add_pupils(conn, groups, days)
        pupil_ids = list(pupil_groups)
        _add_part_time_pattern(conn, pupil_ids[PART_TIMER], periods)
        for index, pupil_id in enumerate(pupil_ids):
            level = rng.uniform(0.35, 0.95)     # each pupil's usual standard
            for d, day in enumerate(days):
                group_id = pupil_groups[pupil_id][d]
                if group_id is None:            # not in school (left) -> no records
                    continue
                for period_id, name in periods:
                    status = _status_for(index, d, name)
                    record = (pupil_id, day, period_id, group_id, status, user_id)
                    _add_record(conn, rng, record, criteria, max_possible, level)


def main(argv=None):
    """Command line: build a new database file with reference and demo data."""
    # Imported here so seed_demo() itself only needs a connection.
    # app.db is shared plumbing (open a connection, run the .sql files), not a repository.
    from app.db import get_connection, init_db

    parser = argparse.ArgumentParser(description="Create a Beacon demo database.")
    parser.add_argument("path", help="database file to create, e.g. beacon.db")
    parser.add_argument("--reset", action="store_true", help="delete the file first")
    args = parser.parse_args(argv)

    path = Path(args.path)
    if path.exists():
        if not args.reset:
            print(f"{path} already exists. Use --reset to delete it and start again.")
            return 1
        path.unlink()
    conn = get_connection(str(path))
    init_db(conn)
    seed_demo(conn)
    pupils = conn.execute("SELECT COUNT(*) FROM pupils").fetchone()[0]
    records = conn.execute("SELECT COUNT(*) FROM session_records").fetchone()[0]
    conn.close()
    print(f"Created {path}: {pupils} pupils, {records} session records.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
