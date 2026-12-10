"""Pupils: create, read, update and deactivate (objective 16).

Layer 2 (repository): SQL only. There is no delete: session records refer to
pupils through foreign keys, so deleting a pupil would fail or wipe history.
"Deleting" a pupil means setting is_active = 0 (a soft delete).

Every value goes in as a ? parameter, never pasted into the SQL string, so a
name like O'Brien (or a deliberate SQL injection attempt) is stored as text.
"""

# One column list, so every read function returns the same shape of row.
_COLUMNS = ("pupil_id, user_id, first_name, last_name, preferred_name,"
            " date_of_birth, is_active")


def create_pupil(conn, first_name, last_name, preferred_name=None, date_of_birth=None):
    """Insert a pupil and return the new pupil_id.

    TODO Layer 3: names not blank, date_of_birth a real 'YYYY-MM-DD' in the past.
    """
    with conn:
        cur = conn.execute(
            "INSERT INTO pupils (first_name, last_name, preferred_name, date_of_birth)"
            " VALUES (?, ?, ?, ?)",
            (first_name, last_name, preferred_name, date_of_birth),
        )
    return cur.lastrowid


def get_pupil(conn, pupil_id):
    """One pupil by id (active or not), or None."""
    return conn.execute(
        f"SELECT {_COLUMNS} FROM pupils WHERE pupil_id = ?",
        (pupil_id,),
    ).fetchone()


def list_pupils(conn, active_only=True):
    """Pupils sorted by last name, then first name."""
    # _COLUMNS is a fixed string in this file, not user input, so the f-string
    # is safe; the user's values still go in as ? parameters.
    return conn.execute(
        f"SELECT {_COLUMNS} FROM pupils WHERE (? = 0 OR is_active = 1)"
        " ORDER BY last_name, first_name",
        (int(active_only),),
    ).fetchall()


def update_pupil(conn, pupil_id, first_name, last_name, preferred_name, date_of_birth):
    """Replace a pupil's details. Returns True if a pupil was updated.

    rowcount is the number of rows the UPDATE changed: 0 means no such pupil.
    TODO Layer 3: same validation as create_pupil.
    """
    with conn:
        cur = conn.execute(
            "UPDATE pupils SET first_name = ?, last_name = ?, preferred_name = ?,"
            " date_of_birth = ? WHERE pupil_id = ?",
            (first_name, last_name, preferred_name, date_of_birth, pupil_id),
        )
    return cur.rowcount == 1


def set_pupil_active(conn, pupil_id, is_active):
    """Deactivate (False) or reactivate (True) a pupil. True if a pupil was found.

    TODO Layer 3: decide whether deactivating also closes the current group
    membership and disables the pupil's login.
    """
    with conn:
        cur = conn.execute(
            "UPDATE pupils SET is_active = ? WHERE pupil_id = ?",
            (int(is_active), pupil_id),
        )
    return cur.rowcount == 1
