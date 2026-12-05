---
title: "Saving Safely -- Never Half a File"
description: "Save a keyspace to a JSON file in a way that never leaves half a file behind, and refuse damaged files when loading."
---

# Saving Safely -- Never Half a File

PyColDB keeps everything in memory, so it's gone when your program ends.
To keep it, you save a keyspace to a file in JSON (a plain-text format for
storing data that you can open in any text editor), and load it back later:

```python
from pycoldb import Column, Keyspace, load_keyspace, save_keyspace

school = Keyspace(name="school")
school.create_column_family("grades")
school.put("grades", "alice", Column(name="math", value="A+"))

save_keyspace(school, "school.json")
restored = load_keyspace("school.json")
print(restored.get_column("grades", "alice", "math").value)  # A+
```

The simple way to save -- wipe the file, then write it out again -- has a
nasty problem: if the computer crashes halfway through, you're left with half
a file, and your data is gone.

So saving works like a careful student copying out their homework:

1. Write the new version on a **fresh sheet** -- a temporary file right next
   to the real one.
2. Make sure the **ink is dry** -- `fsync` pushes the bytes out of the
   computer's memory and onto the disk.
3. **Swap** the fresh sheet in for the old one in a single instant step.

At every moment there's a complete file: the old one or the new one, never
half of each. Lots of programs save whole files this way; Redis, for
example, writes its snapshot file to a temporary file and then swaps it in.
The code lives in `atomic.py`.

## What's Next

Next, see how PyColDB is tested with thousands of made-up gradebooks: [Property Testing -- Copying Out the Gradebook](../property-testing.md).
