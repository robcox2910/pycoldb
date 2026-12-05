---
title: "Compaction -- Cleaning Up"
description: "Compaction tidies away expired columns and old tombstones, keeping each tombstone for a grace period first, without changing any answer."
---

# Compaction -- Cleaning Up

## What Is Compaction?

After a while, your data can get messy. You've got:
- **Tombstones** (crossed-out data waiting to be cleaned up)
- **Expired columns** (sticky notes whose time has run out)

**Compaction** is like going through your messy notebook and rewriting everything on a fresh page, leaving out all the crossed-out stuff and expired sticky notes.

## Why Compact?

1. **Save space** -- Tombstones and expired data take up room
2. **Speed up reads** -- Less clutter means faster lookups
3. **Keep things tidy** -- A clean database is a happy database

Compaction doesn't throw tombstones away the moment you ask, though. A
tombstone is what stops an old, late-arriving write from bringing a
deleted column back (see [Tombstones](tombstones.md)), so compaction keeps
each one for a **grace period** first: 10 days unless you choose another.
Only a tombstone that is at least that old is removed. Expired columns
have no such wait; compaction removes them straight away.

The grace period is counted on the column family's clock, the same clock
its [TTLs](ttl.md) use. Here a pretend clock (one that only moves when we
move it) lets us jump eleven days ahead without waiting:

```python
from pycoldb import Column, ColumnFamily, TTLManager
from pycoldb.compaction import compact_column_family

ONE_DAY = 24 * 60 * 60


class PretendClock:
    """A clock that only moves when we move it."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


clock = PretendClock()
grades = ColumnFamily(name="grades", ttl_manager=TTLManager(clock=clock))

# Add some data
grades.put("alice", Column(name="math", value="A+", timestamp=1000))
grades.put("alice", Column(name="science", value="A", timestamp=1000))
grades.put("bob", Column(name="math", value="B", timestamp=1000))

# Delete some data (creates tombstones)
grades.delete_column("alice", "science")
grades.delete_column("bob", "math")

# Compact straight away: the tombstones are too young to go
print(compact_column_family(grades))  # 0

# An old write turns up late. The tombstone is still there, so it's ignored
grades.put("bob", Column(name="math", value="zombie", timestamp=500))
print(grades.has_row("bob"))  # False

# Eleven days later the grace period is over, so compaction removes them
clock.now += 11 * ONE_DAY
print(compact_column_family(grades))  # 2

# You can choose a different grace period, in seconds
print(compact_column_family(grades, gc_grace_seconds=ONE_DAY))  # 0 (nothing left to clean)
```

## Compaction Never Changes an Answer

Compaction is tidying, not editing. Whatever a read returned just before
compaction, it returns just after. That's why a row whose grades have all
been deleted or have expired already counts as missing *before* compaction:
`get_row` raises `RowNotFoundError`, exactly as it will once compaction has
thrown the empty record card away.

## Why Wait Before Removing a Tombstone?

In a real database, your data is copied onto several computers. If one of
them was switched off when you deleted something, it still has the old
value, and when it comes back it may send that value to the others. As
long as the tombstone is there, the old value loses, because the delete is
newer. If the tombstone had already been thrown away, the old value would
be accepted and the deleted column would come back like a zombie.

Cassandra solves this with a setting called `gc_grace_seconds` (10 days
unless you change it): no tombstone is removed until it is at least that
old, which gives every computer time to hear about the delete. PyColDB
does the same. `compact_column_family` and `compact_all` both take a
`gc_grace_seconds` argument, and the default, `GC_GRACE_SECONDS`, is
10 days.

Once the grace period is over and compaction has removed a tombstone, the
protection is gone: an old write for that column will be accepted again.
That's the trade-off. A longer grace period keeps out late writes for
longer, and a shorter one frees space sooner.

## When Does Compaction Happen?

In real databases like Cassandra, compaction runs automatically in the background. In our educational version, you call it manually whenever you want to clean up. This lets you see exactly what's happening and learn how it works!

## What's Next

Next, keep your data when the program ends: [Saving Safely -- Never Half a File](saving-safely.md).
