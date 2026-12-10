"""Reference data: sessions (periods), behaviour criteria and session statuses.

Layer 2 (repository): SQL only. These functions fetch rows; they never decide
anything. For example, the service layer works out a session's max_possible by
adding up max_score from list_criteria(), so 3 and 9 are never hard-coded.

`active_only` filter: "(? = 0 OR is_active = 1)" is true for every row when
active_only is False (0), and only for active rows when it is True (1). One
query handles both cases, and the value still goes in as a parameter.
Heatmap bands and reward tiers will be added to this file later.
"""


def list_periods(conn, active_only=True):
    """The day's sessions (House Activity, L1 ...) in timetable order."""
    return conn.execute(
        "SELECT period_id, name, start_time, end_time, display_order, is_scored, is_active"
        " FROM periods WHERE (? = 0 OR is_active = 1)"
        " ORDER BY display_order",
        (int(active_only),),
    ).fetchall()


def list_criteria(conn, active_only=True):
    """The school's values (Stay Safe ...) with their max_score, in display order."""
    return conn.execute(
        "SELECT criterion_id, name, max_score, display_order, is_active"
        " FROM behaviour_criteria WHERE (? = 0 OR is_active = 1)"
        " ORDER BY display_order",
        (int(active_only),),
    ).fetchall()


def list_statuses(conn, active_only=True):
    """Every session status (Scored, DNA, Absent ...) with its flags, in display order."""
    return conn.execute(
        "SELECT code, label, counts_as_possible, awards_full_marks, needs_score,"
        " colour_hex, display_order, is_active"
        " FROM session_statuses WHERE (? = 0 OR is_active = 1)"
        " ORDER BY display_order",
        (int(active_only),),
    ).fetchall()


def get_status(conn, code):
    """One status by its code (e.g. 'ap'), or None if there is no such code."""
    return conn.execute(
        "SELECT code, label, counts_as_possible, awards_full_marks, needs_score,"
        " colour_hex, display_order, is_active"
        " FROM session_statuses WHERE code = ?",
        (code,),
    ).fetchone()
