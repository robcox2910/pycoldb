---
title: "Tombstones -- Crossing Out Instead of Erasing"
description: "A delete leaves a tombstone behind so an old, late write can't bring the data back, and compaction keeps it for a grace period."
---

# Tombstones -- Crossing Out Instead of Erasing

## What Is a Tombstone?

Imagine writing in a notebook with a pen (not a pencil!). When you make a mistake, you can't erase it. Instead, you draw a line through it. That crossed-out text is still visible, but everyone knows to ignore it.

A **tombstone** works the same way. When you delete a column, a special marker (the tombstone) is left behind saying "this column was deleted, and when." In PyColDB the old value itself goes straight away; it's the marker that stays until compaction cleans it up.

## Why Not Just Delete It?

In a real distributed database like Cassandra, your data lives on multiple computers. If you just delete data from one computer, the other computers still have it. They might think "Oh, this computer is missing data, let me send it back!" -- and your deleted data comes back like a zombie!

Tombstones prevent this. Every computer sees the tombstone and knows "this was intentionally deleted, don't bring it back."

```python
from pycoldb import ColumnFamily, Column

grades = ColumnFamily(name="grades")

# Add a grade
grades.put("alice", Column(name="math", value="A+"))

# Delete it (creates a tombstone)
grades.delete_column("alice", "math")

# The tombstone is there
tombstones = grades.get_tombstones()
print(len(tombstones))  # 1
print(tombstones[0].column_name)  # math
```

## Stopping the Zombies: Tombstones Have a Time

Every write has a timestamp, and the newest write wins ("last write wins").
A delete is just another kind of write, so a tombstone has a time too: by
default, the time of the value it crossed out (or a time you give it).

That's what stops zombie data. If an *old* write turns up late -- say a slow
computer finally sends its copy -- it is older than the tombstone, so it is
ignored. Only a write that is genuinely *newer* than the delete can bring the
column back. If the two are exactly the same time, the delete wins.

```python
grades.put("bob", Column(name="art", value="B", timestamp=2000))
grades.delete_column("bob", "art")                                # deleted at 2000
grades.put("bob", Column(name="art", value="old", timestamp=1000))  # too old: ignored
print(grades.has_row("bob"))                                      # False
grades.put("bob", Column(name="art", value="new", timestamp=3000))  # newer: it's back!
print(grades.get_column("bob", "art").value)                      # new
```

## Cleaning Up Tombstones

Tombstones take up space. Over time, you should clean them up using [compaction](compaction.md) -- that's like rewriting your notebook on a fresh page, leaving out all the crossed-out stuff.

Compaction doesn't remove a tombstone straight away. It waits until the tombstone is at least 10 days old (the **grace period**, which you can change), so a late, older write still can't bring the column back. To know how old a tombstone is, it notes the time on the column family's clock when it is made, as `created_at`. That's a different time from `deleted_at`, which is the delete's place in the "last write wins" order.

```python
from pycoldb import ColumnFamily, Column

grades = ColumnFamily(name="grades")
grades.put("alice", Column(name="math", value="A+", timestamp=1000))
grades.delete_column("alice", "math")
tombstone = grades.get_tombstones()[0]
print(tombstone.deleted_at)  # 1000 (the deleted write's time)
print(tombstone.created_at > tombstone.deleted_at)  # True (the clock's time when it was made)
```

## What's Next

Next, make data disappear on its own after a while: [TTL -- Temporary Sticky Notes](ttl.md).
