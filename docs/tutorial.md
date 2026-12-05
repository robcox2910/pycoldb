---
title: "Build your own column-family database in Python, step by step"
description: "A hands-on tutorial: build a tiny column-family store in about 70 lines of plain Python, with sparse rows, timestamped cells where the newest write wins, tombstones for deletes, TTL expiry and compaction."
---

# Build your own column-family database, step by step

In this tutorial you'll write a tiny column-family database from nothing,
in about 70 lines of plain Python plus a short demo. No libraries, nothing
to install: just Python 3.10 or newer and a text editor.

You'll build the gradebook from the [home page](index.md). Every student
gets a record card, and each card only has the subjects that student
takes, so Alice's card has maths, science and art while Bob's has maths
and music. Every grade remembers when it was written, so when two writes
fight over the same cell, the newest one wins. You'll cross grades out
with tombstones instead of rubbing them out, stick on notes that fall off
by themselves after a while, and finish with a tidy-up called compaction
that throws the clutter away. PyColDB, the full project these docs
describe, is the grown-up version of what you're about to write.

There's no real clock in the program. Time is a pretend count of minutes
that you move on by hand, which is why it prints exactly the same thing
every time you run it.

Make a new file called `tiny_coldb.py` and build it up as you go.

## Step 1: Record Cards That Pick Their Own Columns

The smallest thing in the database is a cell: one value, plus the minute
it was written. Some cells also have a time when they expire, but most
don't, so that part starts out as `None`. A dataclass is a quick way to
make a small class like this, and it prints itself nicely too:

```python
from dataclasses import dataclass


@dataclass
class Cell:
    """One value on a record card, stamped with the time it was written."""

    value: object
    written_at: int
    expires_at: int | None = None
```

A row is one student's record card. It has a key (the student's name)
and holds a dictionary from column names to cells. The gradebook is a
column family: a named collection of those cards, kept in another
dictionary. Put this class under `Cell`:

```python
class Gradebook:
    """A tiny column family: record cards that each keep only the columns they need."""

    def __init__(self, name):
        self.name = name
        self.rows = {}  # row key -> {column name: Cell}
        self.clock = 0  # pretend minutes, moved on by hand

    def put(self, row_key, column, value, written_at=None, ttl=None):
        """Write one cell, unless the card already holds a newer write for it."""
        if written_at is None:
            written_at = self.clock
        row = self.rows.setdefault(row_key, {})
        old = row.get(column)
        if old is not None and written_at < old.written_at:
            return False
        expires_at = None if ttl is None else self.clock + ttl
        row[column] = Cell(value, written_at, expires_at)
        return True
```

`put` writes one cell. If the student has no card yet, `setdefault` makes
an empty one first. There's no list of allowed columns anywhere, so each
card ends up with only the columns that were written to it. Every write
is stamped with the clock's current minute, unless you pass `written_at`
yourself. The `if` in the middle is step 2's job, and you'll meet `ttl`
in step 4.

Try it:

```python
grades = Gradebook("grades")
grades.put("alice", "math", "A+")
grades.put("alice", "science", "A")
grades.put("bob", "math", "B")
grades.put("bob", "music", "A")
print(list(grades.rows["alice"]))
print(list(grades.rows["bob"]))
print(grades.rows["bob"]["music"])
```

```text
['math', 'science']
['math', 'music']
Cell(value='A', written_at=0, expires_at=None)
```

Alice's card has no music cell and Bob's has no science cell, so nothing
is stored for subjects a student doesn't take. A spreadsheet would keep
an empty box for each of them.

## Step 2: The Newest Write Wins

Imagine two teachers updating Bob's maths grade at nearly the same time,
from two different computers. The messages can arrive in either order,
so the database can't simply keep whichever one turns up last. Instead
it compares the times the writes were made. That's the `if` in `put`: if
the card already holds a newer cell, the old write is ignored and `put`
returns `False`.

To see it working, the clock has to move. Add this method to
`Gradebook`:

<!-- fmt:off -->
```python
    def tick(self, minutes):
        """Move the pretend clock forward."""
        self.clock += minutes
```
<!-- fmt:on -->

Now give Bob a new grade ten minutes later, and then pretend a slow
computer finally delivers an old grade it wrote at minute 5:

```python
grades.tick(10)
print(grades.put("bob", "math", "A-"))
print(grades.put("bob", "math", "C", written_at=5))
print(grades.rows["bob"]["math"])
```

```text
True
False
Cell(value='A-', written_at=10, expires_at=None)
```

The late grade arrived last, but it was written first, so it lost. This
rule is called "last write wins", where "last" means the newest
timestamp.

## Step 3: Cross It Out With a Tombstone

Deleting looks easy: just remove the cell. But think about that slow
computer again. If Bob's music grade simply vanished, an old copy turning
up late would look like a brand new write and the grade would come back
from the dead. People really do call this zombie data.

So a delete writes a special value, called a tombstone, over the cell,
with a timestamp like any other write. Now the
rule from step 2 does the work for you: a late write that's older than
the tombstone is ignored, and only a genuinely newer write can bring the
cell back. Put this line just above `class Gradebook`:

```python
TOMBSTONE = "(crossed out)"
```

Then add three methods to `Gradebook`. `delete` writes the tombstone,
`is_live` says whether a cell should be shown, and `get_row` reads a card
while skipping every cell that isn't live:

<!-- fmt:off -->
```python
    def delete(self, row_key, column, written_at=None):
        """Cross a cell out by writing a tombstone over it."""
        return self.put(row_key, column, TOMBSTONE, written_at)

    def is_live(self, cell):
        """Say whether a cell can still be read: not crossed out and not expired."""
        if cell.value == TOMBSTONE:
            return False
        return cell.expires_at is None or self.clock < cell.expires_at

    def get_row(self, row_key):
        """Return a card's live columns, in name order."""
        row = self.rows.get(row_key, {})
        return {name: cell.value for name, cell in sorted(row.items()) if self.is_live(cell)}
```
<!-- fmt:on -->

The last line of `is_live` checks whether the cell has expired. A cell
with no TTL has `expires_at` set to `None`, so for now every cell that
isn't crossed out is live.

Try crossing out Bob's music grade, then send a zombie from minute 15,
then a real new grade:

```python
grades.tick(10)
grades.delete("bob", "music")
print(grades.rows["bob"]["music"])
print(grades.get_row("bob"))
print(grades.put("bob", "music", "B", written_at=15))
grades.tick(5)
print(grades.put("bob", "music", "A+"))
print(grades.get_row("bob"))
```

```text
Cell(value='(crossed out)', written_at=20, expires_at=None)
{'math': 'A-'}
False
True
{'math': 'A-', 'music': 'A+'}
```

The crossed-out cell is still there on the card, but `get_row` hides it.
The zombie from minute 15 was older than the tombstone, so it was
turned away. The grade written at minute 25 was newer, so it replaced
the tombstone.

## Step 4: Sticky Notes That Fall Off by Themselves

Some things are only worth keeping for a while, like a reminder that
there's a test on Friday. TTL stands for "time to live". When you pass
`ttl` to `put`, the cell gets an `expires_at` time that many minutes from
now, and once the clock reaches it, `is_live` says the cell is gone. You
already wrote both halves of that in steps 1 and 3.

What's missing is a way to list the students. A card whose cells have
all been crossed out or have expired shouldn't count, so `row_keys` only
keeps cards that still have something live on them. Add it to
`Gradebook`:

<!-- fmt:off -->
```python
    def row_keys(self):
        """Return the keys of the cards that still have at least one live cell."""
        return sorted(key for key in self.rows if self.get_row(key))
```
<!-- fmt:on -->

Give a new student, Dan, a reminder that lasts 30 minutes, and watch it
fall off:

```python
grades.put("dan", "reminder", "test on Friday", ttl=30)
print(grades.row_keys())
grades.tick(29)
print(grades.get_row("dan"))
grades.tick(1)
print(grades.get_row("dan"), grades.row_keys())
print(grades.rows["dan"])
```

```text
['alice', 'bob', 'dan']
{'reminder': 'test on Friday'}
{} ['alice', 'bob']
{'reminder': Cell(value='test on Friday', written_at=25, expires_at=55)}
```

After 29 minutes the note is still there. One minute later it has fallen
off, and Dan drops out of `row_keys`. But the last line shows the cell is
still sitting on his card, taking up room.

## Step 5: Compaction Tidies Up

Tombstones and expired cells are clutter. Nobody can read them, but they
still take up space, and every read has to step over them. Compaction is
like copying your notebook out onto a fresh page and leaving the
crossed-out bits behind. It removes every cell that isn't live, then
throws away any card left with nothing on it. Add this last method:

<!-- fmt:off -->
```python
    def compact(self):
        """Throw away tombstones, expired cells and empty cards; return how many cells went."""
        removed = 0
        for row_key in list(self.rows):
            row = self.rows[row_key]
            dead = [name for name, cell in row.items() if not self.is_live(cell)]
            for name in dead:
                del row[name]
                removed += 1
            if not row:
                del self.rows[row_key]
        return removed
```
<!-- fmt:on -->

Cross out Alice's science grade, then compact:

```python
grades.delete("alice", "science")
print(grades.compact())
print(sorted(grades.rows))
print(grades.get_row("alice"), grades.get_row("bob"))
```

```text
2
['alice', 'bob']
{'math': 'A+'} {'math': 'A-', 'music': 'A+'}
```

Two cells went: Alice's tombstone and Dan's expired reminder. Dan's card
was empty after that, so it went too. Compaction only throws away cells
that nobody could read anyway, so `get_row` gives the same answers after
it as it would have given before.

Real column-family databases such as Apache Cassandra compact in the
background without being asked. Cassandra also keeps a tombstone for a
while before compaction is allowed to drop it (ten days by default), so
every computer holding a copy has time to hear about the delete.

## The Whole Program

Here's everything together, with a demo at the bottom that fills the
gradebook, fights off a late write and a zombie, lets a reminder expire,
and compacts. Save it as `tiny_coldb.py` and run `python tiny_coldb.py`:

<!-- tutorial:program:start -->
```python
from dataclasses import dataclass


@dataclass
class Cell:
    """One value on a record card, stamped with the time it was written."""

    value: object
    written_at: int
    expires_at: int | None = None


TOMBSTONE = "(crossed out)"


class Gradebook:
    """A tiny column family: record cards that each keep only the columns they need."""

    def __init__(self, name):
        self.name = name
        self.rows = {}  # row key -> {column name: Cell}
        self.clock = 0  # pretend minutes, moved on by hand

    def put(self, row_key, column, value, written_at=None, ttl=None):
        """Write one cell, unless the card already holds a newer write for it."""
        if written_at is None:
            written_at = self.clock
        row = self.rows.setdefault(row_key, {})
        old = row.get(column)
        if old is not None and written_at < old.written_at:
            return False
        expires_at = None if ttl is None else self.clock + ttl
        row[column] = Cell(value, written_at, expires_at)
        return True

    def tick(self, minutes):
        """Move the pretend clock forward."""
        self.clock += minutes

    def delete(self, row_key, column, written_at=None):
        """Cross a cell out by writing a tombstone over it."""
        return self.put(row_key, column, TOMBSTONE, written_at)

    def is_live(self, cell):
        """Say whether a cell can still be read: not crossed out and not expired."""
        if cell.value == TOMBSTONE:
            return False
        return cell.expires_at is None or self.clock < cell.expires_at

    def get_row(self, row_key):
        """Return a card's live columns, in name order."""
        row = self.rows.get(row_key, {})
        return {name: cell.value for name, cell in sorted(row.items()) if self.is_live(cell)}

    def row_keys(self):
        """Return the keys of the cards that still have at least one live cell."""
        return sorted(key for key in self.rows if self.get_row(key))

    def compact(self):
        """Throw away tombstones, expired cells and empty cards; return how many cells went."""
        removed = 0
        for row_key in list(self.rows):
            row = self.rows[row_key]
            dead = [name for name, cell in row.items() if not self.is_live(cell)]
            for name in dead:
                del row[name]
                removed += 1
            if not row:
                del self.rows[row_key]
        return removed


if __name__ == "__main__":
    grades = Gradebook("grades")
    grades.put("alice", "math", "A+")
    grades.put("alice", "science", "A")
    grades.put("alice", "art", "B+")
    grades.put("bob", "math", "B")
    grades.put("bob", "music", "A")
    for student in grades.row_keys():
        print(student, grades.get_row(student))

    grades.tick(10)
    print("Bob's new math grade:", grades.put("bob", "math", "A-"))
    print("A late copy of his old one from minute 5:", grades.put("bob", "math", "C", written_at=5))

    grades.tick(10)
    grades.delete("alice", "art")
    print("A zombie art grade from minute 15:", grades.put("alice", "art", "B+", written_at=15))

    grades.put("carol", "reminder", "test on Friday", ttl=30)
    print("Cards at minute", grades.clock, grades.row_keys())
    grades.tick(30)
    print("Cards at minute", grades.clock, grades.row_keys())

    cells = sum(len(row) for row in grades.rows.values())
    print("On paper before compaction:", cells, "cells on", len(grades.rows), "cards")
    print("Compaction threw away", grades.compact(), "cells")
    cells = sum(len(row) for row in grades.rows.values())
    print("On paper after compaction:", cells, "cells on", len(grades.rows), "cards")
    for student in grades.row_keys():
        print(student, grades.get_row(student))
```
<!-- tutorial:program:end -->

<!-- tutorial:output:start -->
```text
alice {'art': 'B+', 'math': 'A+', 'science': 'A'}
bob {'math': 'B', 'music': 'A'}
Bob's new math grade: True
A late copy of his old one from minute 5: False
A zombie art grade from minute 15: False
Cards at minute 20 ['alice', 'bob', 'carol']
Cards at minute 50 ['alice', 'bob']
On paper before compaction: 6 cells on 3 cards
Compaction threw away 2 cells
On paper after compaction: 4 cells on 2 cards
alice {'math': 'A+', 'science': 'A'}
bob {'math': 'A-', 'music': 'A'}
```
<!-- tutorial:output:end -->

Carol's card still counted at minute 20 and had gone from `row_keys` by
minute 50, though it stayed on paper until compaction cleared it away
along with Alice's crossed-out art grade. After compaction there are 4
cells on 2 cards, and the grades read exactly as they did before.

Cassandra and HBase are column-family stores, like this one. Analytics
databases such as ClickHouse and DuckDB, and the Parquet file format,
are called columnar, which sounds similar but means something else: they
store all the values of one column together, so adding up a single
column is quick.

## Make It Better

PyColDB does a few things your gradebook doesn't yet, and each one makes
a good next step:

- Keep several gradebooks in one school. A keyspace holds many column
  families, such as grades, attendance and contacts, and keeps each one
  separate. See [keyspaces](concepts/keyspaces.md) and
  [column families](concepts/column_families.md).
- Use real time. PyColDB stamps each write with the computer's clock
  unless you give a timestamp yourself, and its TTLs are in seconds. Its
  TTL manager can still be handed a pretend clock, so tests don't have to
  wait. See [columns](concepts/columns.md) and [TTL](concepts/ttl.md).
- Settle ties. In your version, a write with exactly the same time as a
  tombstone brings the cell back. In PyColDB the delete wins a tie. See
  [tombstones](concepts/tombstones.md).
- Make sure compaction never changes an answer. In PyColDB a card whose
  cells have all been deleted or have expired already counts as missing
  before compaction. See [compaction](concepts/compaction.md) and
  [rows](concepts/rows.md).
- Save to a file without ever leaving half a file behind if the computer
  crashes. See [saving safely](concepts/saving-safely.md).

Or install PyColDB and compare it with yours: `pip install fromscratch-pycoldb`.

<!-- series:next-tutorial:start -->
## What's Next

Want to go deeper? The [PyColDB docs](index.md) explain every idea from this tutorial in more detail and show what the full project can do.

Next tutorial: [PyCrypt](https://robcox2910.github.io/pycrypt/tutorial/): you'll build a Caesar cipher and its cracker, a one-time pad, and toy RSA keys that lock, unlock and sign.

Or pick any other tutorial from the [Build It Yourself](https://robcox2910.github.io/tutorials/) page. Each one stands on its own, so you can start wherever you like.
<!-- series:next-tutorial:end -->
