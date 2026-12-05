"""Compaction -- cleaning up deleted and expired data.

Imagine your notebook is full of crossed-out words (tombstones) and
expired sticky notes (TTL). Over time, all this clutter makes it harder
to find the real data. **Compaction** is like going through your notebook
with a fresh page and only copying over the stuff that's still valid.

In real databases like Cassandra, compaction happens in the background
to free up disk space and make reads faster. Our version does the same
thing: it removes expired columns straight away, and removes tombstones
once they are older than a grace period.

The grace period matters because a tombstone is what stops an old,
late-arriving write from bringing a deleted column back. Cassandra keeps
each tombstone for ``gc_grace_seconds`` (10 days unless you change it)
so every copy of the data has time to hear about the delete. PyColDB
does the same, measuring each tombstone's age on the column family's
clock.

Example:
    >>> from pycoldb.compaction import compact_column_family
    >>> from pycoldb.column_family import ColumnFamily
    >>> from pycoldb.column import Column
    >>> cf = ColumnFamily(name="test")
    >>> cf.put("row1", Column(name="a", value=1, timestamp=1000))
    >>> cf.delete_column("row1", "a")
    >>> compact_column_family(cf)  # the tombstone is brand new, so it stays
    0
    >>> compact_column_family(cf, gc_grace_seconds=0)  # no grace: it goes
    1

"""

from pycoldb.column_family import ColumnFamily

GC_GRACE_SECONDS = 10 * 24 * 60 * 60
"""How long a tombstone is kept before compaction may remove it: 10 days, like Cassandra."""


def _check_grace(gc_grace_seconds: float) -> None:
    """Refuse a grace period below zero.

    Args:
        gc_grace_seconds: The grace period to check.

    Raises:
        ValueError: If the grace period is negative.

    """
    if gc_grace_seconds < 0:
        msg = f"The tombstone grace period can't be negative (got {gc_grace_seconds})"
        raise ValueError(msg)


def compact_column_family(cf: ColumnFamily, *, gc_grace_seconds: float = GC_GRACE_SECONDS) -> int:
    """Remove old tombstones and expired columns from a column family.

    Walk through every row, remove tombstones that are at least
    ``gc_grace_seconds`` old and every TTL-expired column, and clean up
    empty rows. A younger tombstone stays, so it can still stop a late,
    older write from bringing its column back. Return how many entries
    were cleaned up.

    Args:
        cf: The column family to compact.
        gc_grace_seconds: How long (in seconds, on the column family's
            clock) a tombstone must have existed before it may be removed.
            Defaults to 10 days.

    Returns:
        The total number of entries (tombstones + expired columns)
        that were removed.

    Raises:
        ValueError: If ``gc_grace_seconds`` is negative.

    """
    _check_grace(gc_grace_seconds)
    now = cf.ttl_manager.now()
    removed_count = 0

    for row_key in list(cf.rows.keys()):
        row = cf.rows[row_key]

        # Remove tombstones that have waited out the grace period
        old_tombstones = [
            name
            for name, tombstone in row.tombstones.items()
            if now - tombstone.created_at >= gc_grace_seconds
        ]
        for col_name in old_tombstones:
            row.columns.pop(col_name, None)
            del row.tombstones[col_name]
            cf.ttl_manager.remove_ttl(row_key, col_name)
            removed_count += 1

        # Remove expired columns
        expired_names = cf.ttl_manager.get_expired_columns(row_key)
        for col_name in expired_names:
            row.columns.pop(col_name, None)
            cf.ttl_manager.remove_ttl(row_key, col_name)
            removed_count += 1

        # Remove entirely empty rows
        if not row.columns and not row.tombstones:
            del cf.rows[row_key]

    return removed_count


def compact_all(
    column_families: list[ColumnFamily], *, gc_grace_seconds: float = GC_GRACE_SECONDS
) -> int:
    """Compact multiple column families at once.

    Args:
        column_families: The list of column families to compact.
        gc_grace_seconds: How long a tombstone must have existed before
            it may be removed (see :func:`compact_column_family`).

    Returns:
        The total number of entries removed across all families.

    Raises:
        ValueError: If ``gc_grace_seconds`` is negative.

    """
    _check_grace(gc_grace_seconds)
    total = 0
    for cf in column_families:
        total += compact_column_family(cf, gc_grace_seconds=gc_grace_seconds)
    return total
