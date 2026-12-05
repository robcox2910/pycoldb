---
title: "Columns -- The Building Blocks"
description: "A column is one named value with a timestamp, the smallest piece of data in a column-family store. Learn how last write wins."
---

# Columns -- The Building Blocks

## What Is a Column?

A column is like a **single cell** in a spreadsheet, but smarter. Each column has three parts:

1. **Name** -- The column header (like "Maths Grade")
2. **Value** -- The actual data (like "A+" or 95)
3. **Timestamp** -- When this data was written (like a date stamp)

## Why Timestamps?

Imagine you and your friend both try to update Alice's maths grade at the same time. You write "A+" and your friend writes "A-". Which one wins?

The **timestamp** solves this! The write with the newest timestamp wins, even if it arrives first. (If two writes have exactly the same timestamp, the one that arrives last wins.) This rule is called "last write wins". It's like a "last edited" date on a Google Doc.

A timestamp here is a number of seconds since midnight on 1 January 1970, which is how computers often count time. If you don't give one, PyColDB uses the current time.

```python
from pycoldb import Column

# A grade recorded at time 1000
grade_v1 = Column(name="math", value="B", timestamp=1000)

# Updated later at time 2000
grade_v2 = Column(name="math", value="A+", timestamp=2000)

# The column with timestamp 2000 is the most recent
```

Here's "last write wins" in action. The newer grade is written first, then an older one turns up late and is ignored:

```python
from pycoldb import ColumnFamily, Column

grades = ColumnFamily(name="grades")
grades.put("alice", Column(name="math", value="A+", timestamp=2000))
grades.put("alice", Column(name="math", value="B", timestamp=1000))  # older: ignored

print(grades.get_column("alice", "math").value)  # A+
```

(A [column family](column_families.md) is a group of rows, like a gradebook. You'll meet it properly in a moment.)

## What Can Go in a Column?

Columns can hold different types of values:
- **Strings**: `"A+"`, `"present"`, `"blue"`
- **Numbers**: `95`, `3.14`
- **Booleans**: `True`, `False`
- **None**: For "no value" / "unknown"

## What's Next

Next, put several columns together on one record card: [Rows -- Student Records](rows.md).
