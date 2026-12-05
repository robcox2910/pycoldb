"""Tests for the compaction process."""

import time

import pytest

from pycoldb.column import Column
from pycoldb.column_family import ColumnFamily
from pycoldb.compaction import GC_GRACE_SECONDS, compact_all, compact_column_family
from pycoldb.errors import ColumnNotFoundError
from pycoldb.ttl import TTLManager

TIMESTAMP_1000 = 1000.0
TIMESTAMP_500 = 500.0
TIMESTAMP_3000 = 3000.0
TINY_TTL = 0.01
TEN_DAYS = 10 * 24 * 60 * 60
ONE_HOUR = 60 * 60
CLOCK_START = 1_000_000.0


class PretendClock:
    """A clock that only moves when the test moves it."""

    def __init__(self) -> None:
        """Start the clock at ``CLOCK_START``."""
        self.now = CLOCK_START

    def __call__(self) -> float:
        """Tell the time, the same way ``time.time()`` does."""
        return self.now


def deleted_math(clock: PretendClock) -> ColumnFamily:
    """Return a column family where alice's math (written at 1000) has just been deleted."""
    cf = ColumnFamily(name="grades", ttl_manager=TTLManager(clock=clock))
    cf.put("alice", Column(name="math", value="A+", timestamp=TIMESTAMP_1000))
    cf.put("alice", Column(name="art", value="B", timestamp=TIMESTAMP_1000))
    cf.delete_column("alice", "math")
    return cf


class TestCompactColumnFamily:
    """Test compacting a single column family."""

    def test_compact_removes_tombstones(self) -> None:
        """Verify compaction removes tombstoned columns."""
        cf = ColumnFamily(name="grades")
        cf.put("alice", Column(name="math", value="A+", timestamp=TIMESTAMP_1000))
        cf.put("alice", Column(name="science", value="A", timestamp=TIMESTAMP_1000))
        cf.delete_column("alice", "math")
        removed = compact_column_family(cf, gc_grace_seconds=0)
        assert removed == 1
        assert "math" not in cf.rows["alice"].columns
        assert len(cf.rows["alice"].tombstones) == 0

    def test_compact_removes_expired_columns(self) -> None:
        """Verify compaction removes TTL-expired columns."""
        cf = ColumnFamily(name="cache")
        cf.put(
            "key1",
            Column(name="temp", value="data", timestamp=TIMESTAMP_1000),
            ttl_seconds=TINY_TTL,
        )
        cf.put("key1", Column(name="perm", value="keep", timestamp=TIMESTAMP_1000))
        time.sleep(TINY_TTL)
        removed = compact_column_family(cf)
        assert removed == 1
        assert "temp" not in cf.rows["key1"].columns
        assert "perm" in cf.rows["key1"].columns

    def test_compact_removes_empty_rows(self) -> None:
        """Verify compaction removes rows with no live columns."""
        cf = ColumnFamily(name="grades")
        cf.put("alice", Column(name="math", value="A+", timestamp=TIMESTAMP_1000))
        cf.delete_column("alice", "math")
        compact_column_family(cf, gc_grace_seconds=0)
        assert "alice" not in cf.rows

    def test_compact_no_op_on_clean_data(self) -> None:
        """Verify compaction returns 0 when nothing needs cleanup."""
        cf = ColumnFamily(name="grades")
        cf.put("alice", Column(name="math", value="A+", timestamp=TIMESTAMP_1000))
        removed = compact_column_family(cf)
        assert removed == 0

    def test_compact_multiple_tombstones(self) -> None:
        """Compact multiple tombstones in one row."""
        cf = ColumnFamily(name="grades")
        cf.put("alice", Column(name="math", value="A+", timestamp=TIMESTAMP_1000))
        cf.put("alice", Column(name="science", value="A", timestamp=TIMESTAMP_1000))
        cf.put("alice", Column(name="art", value="B", timestamp=TIMESTAMP_1000))
        cf.delete_column("alice", "math")
        cf.delete_column("alice", "science")
        expected_removed = 2
        removed = compact_column_family(cf, gc_grace_seconds=0)
        assert removed == expected_removed
        assert cf.has_row("alice")
        assert cf.rows["alice"].has_column("art")


class TestCompactAll:
    """Test compacting multiple column families."""

    def test_compact_multiple_families(self) -> None:
        """Compact multiple column families at once."""
        cf1 = ColumnFamily(name="grades")
        cf1.put("alice", Column(name="math", value="A+", timestamp=TIMESTAMP_1000))
        cf1.delete_column("alice", "math")

        cf2 = ColumnFamily(name="attendance")
        cf2.put("bob", Column(name="monday", value="present", timestamp=TIMESTAMP_1000))
        cf2.delete_column("bob", "monday")

        expected_total = 2
        total = compact_all([cf1, cf2], gc_grace_seconds=0)
        assert total == expected_total


class TestTombstoneGracePeriod:
    """Tombstones stay for a grace period, so a late old write can't bring a column back."""

    def test_default_grace_period_is_ten_days(self) -> None:
        """The default matches Cassandra's gc_grace_seconds: 10 days."""
        assert GC_GRACE_SECONDS == TEN_DAYS

    def test_compaction_keeps_a_young_tombstone(self) -> None:
        """A tombstone younger than the grace period survives compaction."""
        clock = PretendClock()
        cf = deleted_math(clock)
        clock.now += TEN_DAYS - ONE_HOUR
        assert compact_column_family(cf) == 0
        assert [t.column_name for t in cf.get_tombstones()] == ["math"]

    def test_late_old_write_within_grace_stays_deleted(self) -> None:
        """Within the grace period, an old write arriving after compaction is still ignored."""
        clock = PretendClock()
        cf = deleted_math(clock)
        clock.now += ONE_HOUR
        compact_column_family(cf)
        cf.put("alice", Column(name="math", value="zombie", timestamp=TIMESTAMP_500))
        with pytest.raises(ColumnNotFoundError):
            cf.get_column("alice", "math")

    def test_compaction_drops_a_tombstone_after_grace(self) -> None:
        """Once the grace period has passed, compaction may remove the tombstone."""
        clock = PretendClock()
        cf = deleted_math(clock)
        clock.now += TEN_DAYS
        assert compact_column_family(cf) == 1
        assert cf.get_tombstones() == []

    def test_grace_is_measured_from_the_delete_by_the_clock(self) -> None:
        """The grace period starts when the delete happens, not at the deleted write's timestamp."""
        clock = PretendClock()
        cf = deleted_math(clock)
        (tombstone,) = cf.get_tombstones()
        assert tombstone.created_at == CLOCK_START
        assert tombstone.deleted_at == TIMESTAMP_1000

    def test_grace_period_is_configurable(self) -> None:
        """A shorter grace period lets compaction drop the tombstone sooner."""
        clock = PretendClock()
        cf = deleted_math(clock)
        clock.now += ONE_HOUR
        assert compact_column_family(cf, gc_grace_seconds=ONE_HOUR) == 1

    def test_compact_all_passes_the_grace_period_on(self) -> None:
        """compact_all keeps young tombstones by default too."""
        clock = PretendClock()
        cf = deleted_math(clock)
        assert compact_all([cf]) == 0
        clock.now += TEN_DAYS
        assert compact_all([cf]) == 1

    def test_delete_row_stamps_tombstones_with_the_clock(self) -> None:
        """Deleting a whole row starts the grace period for every tombstone."""
        clock = PretendClock()
        cf = deleted_math(clock)
        clock.now += ONE_HOUR
        cf.delete_row("alice")
        assert sorted(t.created_at for t in cf.get_tombstones()) == [
            CLOCK_START,
            CLOCK_START + ONE_HOUR,
        ]

    def test_newer_write_still_wins_within_grace(self) -> None:
        """A write newer than the delete brings the column back, grace or not."""
        clock = PretendClock()
        cf = deleted_math(clock)
        cf.put("alice", Column(name="math", value="A", timestamp=TIMESTAMP_3000))
        assert cf.get_column("alice", "math").value == "A"

    def test_negative_grace_period_is_refused(self) -> None:
        """A grace period below zero makes no sense."""
        cf = deleted_math(PretendClock())
        with pytest.raises(ValueError, match="grace"):
            compact_column_family(cf, gc_grace_seconds=-1)
