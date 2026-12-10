"""Teaching groups and dated group memberships (objective 3).

Layer 2 (repository): SQL only. Checks such as "memberships must not overlap"
are rules, so they belong in the service layer (see the TODOs).

How memberships work (from schema.sql):
- each row covers start_date to end_date; end_date is INCLUSIVE (last day);
- the current group is the one row with end_date IS NULL;
- moving on date D closes the old row on D - 1 day and opens a new row on D,
  so old session records still show the group the pupil was in at the time.
"""


def list_groups(conn, active_only=True):
    """All teaching groups in display order."""
    return conn.execute(
        "SELECT group_id, name, display_order, is_active"
        " FROM teaching_groups WHERE (? = 0 OR is_active = 1)"
        " ORDER BY display_order",
        (int(active_only),),
    ).fetchall()


def get_group(conn, group_id):
    """One group by id, or None."""
    return conn.execute(
        "SELECT group_id, name, display_order, is_active"
        " FROM teaching_groups WHERE group_id = ?",
        (group_id,),
    ).fetchone()


def pupils_in_group_on(conn, group_id, on_date):
    """Pupils whose membership of the group covers on_date ('YYYY-MM-DD').

    Inactive pupils are included, with is_active, because history must stay
    true: a pupil who left in October was still in the group in September.
    The service layer decides whether to show them.
    ISO dates compare correctly as text: '2026-09-28' > '2026-09-27'.
    """
    return conn.execute(
        "SELECT p.pupil_id, p.first_name, p.last_name, p.preferred_name, p.is_active"
        " FROM group_memberships m"
        " JOIN pupils p ON p.pupil_id = m.pupil_id"
        " WHERE m.group_id = ?"
        "   AND m.start_date <= ?"
        "   AND (m.end_date IS NULL OR m.end_date >= ?)"
        " ORDER BY p.last_name, p.first_name",
        (group_id, on_date, on_date),
    ).fetchall()


def current_group(conn, pupil_id):
    """The pupil's open membership joined to its group, or None if they have none."""
    return conn.execute(
        "SELECT m.membership_id, m.group_id, g.name, m.start_date"
        " FROM group_memberships m"
        " JOIN teaching_groups g ON g.group_id = m.group_id"
        " WHERE m.pupil_id = ? AND m.end_date IS NULL",
        (pupil_id,),
    ).fetchone()


def list_memberships(conn, pupil_id):
    """A pupil's group history, oldest first (evidence for objective 3)."""
    return conn.execute(
        "SELECT m.membership_id, m.group_id, g.name, m.start_date, m.end_date"
        " FROM group_memberships m"
        " JOIN teaching_groups g ON g.group_id = m.group_id"
        " WHERE m.pupil_id = ?"
        " ORDER BY m.start_date",
        (pupil_id,),
    ).fetchall()


def move_pupil(conn, pupil_id, group_id, from_date):
    """Put a pupil in group_id from from_date; return the new membership_id.

    Two statements in ONE transaction: "with conn:" commits if both work and
    rolls back if either fails, so a pupil is never left with no group (old
    row closed, new row failed) or two groups. Also works for a pupil's first
    group: the UPDATE then changes no rows.

    TODO Layer 3 (services/groups) must check before calling this:
      - from_date is after the current start_date (else the end_date CHECK fails)
      - the new dates do not overlap any earlier membership
      - group_id is not the pupil's current group, and the group is active
      - what to do with session records already saved on or after from_date
    """
    with conn:
        conn.execute(
            "UPDATE group_memberships SET end_date = date(?, '-1 day')"
            " WHERE pupil_id = ? AND end_date IS NULL",
            (from_date, pupil_id),
        )
        cur = conn.execute(
            "INSERT INTO group_memberships (pupil_id, group_id, start_date)"
            " VALUES (?, ?, ?)",
            (pupil_id, group_id, from_date),
        )
    return cur.lastrowid
