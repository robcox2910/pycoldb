---
title: "TTL -- Temporary Sticky Notes"
description: "TTL (time to live) makes a column expire after a number of seconds, like a sticky note that falls off."
---

# TTL -- Temporary Sticky Notes

## What Is TTL?

TTL stands for **Time To Live**. It's like putting a temporary sticky note on your locker that says "Remember: test on Friday!" After Friday, that note isn't useful anymore and should be removed.

With TTL, you can tell a column "expire after X seconds." Once the time is up, the column is considered gone.

## When Is TTL Useful?

- **Login sessions**: "This login token is valid for 30 minutes"
- **Cached data** (an answer kept so you don't have to work it out again): "Remember this calculation for 5 minutes"
- **Temporary messages**: "Show this announcement for 24 hours"

```python
from pycoldb import ColumnFamily, Column

cache = ColumnFamily(name="sessions")

# This session expires in 1800 seconds (30 minutes)
cache.put(
    "user123",
    Column(name="token", value="abc-xyz"),
    ttl_seconds=1800,
)

# Before 30 minutes: works fine
token = cache.get_column("user123", "token")

# After 30 minutes: raises RowNotFoundError!
# The sticky note has "fallen off", and it was the only column in the
# row, so the whole row now counts as gone.
```

If the row still has other live columns, reading the expired one raises `ColumnNotFoundError` instead.

## Try It Without Waiting 30 Minutes

A column family reads the time from a clock. You can hand it a pretend clock that you move forward yourself. Here the pretend time starts at 0 and jumps to 1800 seconds:

```python
from pycoldb import ColumnFamily, Column, ColumnNotFoundError
from pycoldb.ttl import TTLManager

pretend_time = [0.0]
cache = ColumnFamily(name="sessions", ttl_manager=TTLManager(clock=lambda: pretend_time[0]))
cache.put("user123", Column(name="token", value="abc-xyz"), ttl_seconds=1800)
cache.put("user123", Column(name="name", value="Sam"))  # no TTL: never expires

print(cache.get_column("user123", "token").value)  # abc-xyz

pretend_time[0] = 1800  # 30 minutes later
try:
    cache.get_column("user123", "token")
except ColumnNotFoundError:
    print("token has expired")  # token has expired

print(cache.get_row("user123").column_names())  # ['name']
```

## How Does It Work?

Under the hood, the TTL manager records when each column's TTL was set and how long it should live. Every write that sets a TTL starts the countdown again, and a write without a TTL takes the countdown away. Every time you try to read a column, it checks: "Has this column's time run out?" If yes, it acts as if the column doesn't exist.

The actual data isn't deleted right away -- it sticks around until [compaction](compaction.md) cleans it up. This is more efficient than constantly checking and deleting expired data.

## What's Next

Next, clean up expired and deleted data: [Compaction -- Cleaning Up](compaction.md).
