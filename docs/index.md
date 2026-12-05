---
title: "Build your own column-family database in Python"
---

# PyColDB: Build your own column-family database in Python

## The Spreadsheet That Breaks the Rules

You know how in a regular spreadsheet, every row has the exact same columns? If column A is "Name" and column B is "Age", then every single row must have a Name and an Age cell.

A **column-family store** is like a spreadsheet that breaks that rule. Each row gets to choose its own columns!

### The School Analogy

Imagine a school where every student has a record card. In a regular school database (like a spreadsheet), every student's card would look identical:

| Student | Math | Science | Art | Music |
|---------|------|---------|-----|-------|
| Alice   | A+   | A       | B+  | ---   |
| Bob     | B    | ---     | --- | A     |

See all those "---" empty spots? Every row has to have a place for every subject, even ones the student doesn't take. Alice doesn't take Music, and Bob doesn't take Science or Art.

In a column-family store, each student's card only has the columns they actually need:

**Alice's card:** `math: A+`, `science: A`, `art: B+`

**Bob's card:** `math: B`, `music: A`

No empty spots! Each row stores only what it needs.

## Key Concepts

### Column (A Single Cell)
The smallest piece of data. It has a **name** (like "math"), a **value** (like "A+"), and a **timestamp** (when it was written). The timestamp helps us know which data is newest.

### Row (A Student's Record)
A row has a unique **key** (like the student's name) and a collection of columns. Each row can have completely different columns.

### Column Family (A Gradebook)
A named group of rows. Think of it as one teacher's gradebook. The "grades" column family holds all students' grades. The "attendance" column family holds attendance records.

### Keyspace (The Whole School)
The top-level container that holds multiple column families. It's like the entire school containing all the gradebooks.

## Real-World Uses

Column-family stores like **Apache Cassandra** and **HBase** have been used by companies such as:
- **Netflix** -- tracking what millions of users are watching
- **Instagram** -- storing user feeds and messages
- **Spotify** -- managing playlists and listening history

They're great when:
- Different records need different fields
- You have LOTS of data (billions of rows)
- You need fast reads and writes

## Install

PyColDB needs Python 3.14 or newer. Install it with pip, Python's package installer:

```bash
pip install fromscratch-pycoldb
```

Or get the whole series at once with `pip install fromscratch-pystack`. To read the code or run the tests, clone it from [GitHub](https://github.com/robcox2910/pycoldb).

## Getting Started

```python
from pycoldb import Keyspace, Column

# Create a school (keyspace)
school = Keyspace(name="school")

# Create a gradebook (column family)
school.create_column_family("grades")

# Add grades for Alice (she takes math and science)
school.put("grades", "alice", Column(name="math", value="A+"))
school.put("grades", "alice", Column(name="science", value="A"))

# Add grades for Bob (he takes math and music)
school.put("grades", "bob", Column(name="math", value="B"))
school.put("grades", "bob", Column(name="music", value="A"))

# Read Alice's math grade
grade = school.get_column("grades", "alice", "math")
print(f"Alice's math grade: {grade.value}")  # A+
```

## Where to Start

Want to build one yourself first? The
[step-by-step tutorial](tutorial.md) has you write a tiny column-family
store, with timestamps, tombstones, TTL (time to live) and compaction, in
about 70 lines of plain Python.

Then read the concept pages in order, starting with
[Columns](concepts/columns.md), the smallest piece of data, and working up
to rows, column families and keyspaces.
