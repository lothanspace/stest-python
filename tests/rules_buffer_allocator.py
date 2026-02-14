"""
Example: Rules and state for testing a buffer allocator.

This is the reusable part — rules define HOW to test.
Scenarios (in the test file) define WHAT combinations to test.
"""

from dataclasses import dataclass, field
from stest import Rule, Random


# ──────────────────────────────────────────────────────
# System under test
# ──────────────────────────────────────────────────────

class BufferAllocator:
    """Simple buffer allocator (the system under test)."""

    def __init__(self, capacity: int):
        self.capacity = capacity
        self._free: list[int] = list(range(capacity))
        self._allocated: list[int] = []

    def allocate(self) -> int | None:
        if not self._free:
            return None
        buf = self._free.pop(0)
        self._allocated.append(buf)
        return buf

    def deallocate(self, buf_id: int) -> bool:
        if buf_id not in self._allocated:
            return False
        self._allocated.remove(buf_id)
        self._free.append(buf_id)
        return True

    @property
    def num_allocated(self) -> int:
        return len(self._allocated)

    @property
    def num_free(self) -> int:
        return len(self._free)


# ──────────────────────────────────────────────────────
# Test state
# ──────────────────────────────────────────────────────

@dataclass
class AllocatorState:
    """Tracks expected state alongside the system under test."""
    allocator: BufferAllocator
    expected_allocated: int = 0
    expected_free: int = 0
    allocated_ids: list[int] = field(default_factory=list)

    @classmethod
    def create(cls, capacity: int = 10) -> "AllocatorState":
        alloc = BufferAllocator(capacity)
        return cls(allocator=alloc, expected_allocated=0,
                   expected_free=capacity, allocated_ids=[])


# ──────────────────────────────────────────────────────
# Rules
# ──────────────────────────────────────────────────────

class AllocateNominal(Rule[AllocatorState]):
    """Allocate a buffer when buffers are available."""

    def __init__(self):
        super().__init__("AllocateNominal")

    def precondition(self, state: AllocatorState) -> bool:
        return state.allocator.num_free > 0

    def action(self, state: AllocatorState) -> None:
        buf_id = state.allocator.allocate()
        assert buf_id is not None, "Expected successful allocation"
        state.expected_allocated += 1
        state.expected_free -= 1
        state.allocated_ids.append(buf_id)
        assert state.allocator.num_allocated == state.expected_allocated
        assert state.allocator.num_free == state.expected_free


class AllocateFull(Rule[AllocatorState]):
    """Try to allocate when no buffers are available (error path)."""

    def __init__(self):
        super().__init__("AllocateFull")

    def precondition(self, state: AllocatorState) -> bool:
        return state.allocator.num_free == 0

    def action(self, state: AllocatorState) -> None:
        buf_id = state.allocator.allocate()
        assert buf_id is None, "Expected allocation failure when full"
        assert state.allocator.num_allocated == state.expected_allocated


class DeallocateNominal(Rule[AllocatorState]):
    """Deallocate a buffer when buffers are allocated."""

    def __init__(self):
        super().__init__("DeallocateNominal")

    def precondition(self, state: AllocatorState) -> bool:
        return len(state.allocated_ids) > 0

    def action(self, state: AllocatorState) -> None:
        idx = Random.in_range(0, len(state.allocated_ids) - 1)
        buf_id = state.allocated_ids.pop(idx)
        result = state.allocator.deallocate(buf_id)
        assert result is True, f"Expected successful deallocation of {buf_id}"
        state.expected_allocated -= 1
        state.expected_free += 1
        assert state.allocator.num_allocated == state.expected_allocated
        assert state.allocator.num_free == state.expected_free


class DeallocateInvalid(Rule[AllocatorState]):
    """Try to deallocate an invalid buffer ID (error path)."""

    def __init__(self):
        super().__init__("DeallocateInvalid")

    def precondition(self, state: AllocatorState) -> bool:
        return True

    def action(self, state: AllocatorState) -> None:
        result = state.allocator.deallocate(9999)
        assert result is False, "Expected deallocation failure for invalid ID"
        assert state.allocator.num_allocated == state.expected_allocated
        assert state.allocator.num_free == state.expected_free


class CheckInvariant(Rule[AllocatorState]):
    """Verify allocator invariant: allocated + free == capacity."""

    def __init__(self):
        super().__init__("CheckInvariant")

    def precondition(self, state: AllocatorState) -> bool:
        return True

    def action(self, state: AllocatorState) -> None:
        total = state.allocator.num_allocated + state.allocator.num_free
        assert total == state.allocator.capacity, (
            f"Invariant violated: {state.allocator.num_allocated} + "
            f"{state.allocator.num_free} != {state.allocator.capacity}"
        )


def all_rules() -> list[Rule[AllocatorState]]:
    """Convenience: return all rules for this component."""
    return [
        AllocateNominal(),
        AllocateFull(),
        DeallocateNominal(),
        DeallocateInvalid(),
        CheckInvariant(),
    ]
