"""
Scenario-based tests for the BufferAllocator.

Run:
    pytest tests/ -v                          # normal run
    pytest tests/ -v --stest-show-rules       # trace every rule application
    pytest tests/ -v --stest-seed=12345       # replay with specific seed
    pytest tests/ -v --junitxml=results.xml   # CI with JUnit output

On failure, the output includes the exact replay command:
    pytest --stest-seed=<SEED> tests/test_buffer_allocator.py::test_random_stress
"""

import pytest
from stest import (
    RandomScenario,
    RuleSequenceScenario,
    SequenceScenario,
    RandomlyBoundedScenario,
    BoundedScenario,
)

from rules_buffer_allocator import (
    AllocatorState,
    AllocateNominal,
    AllocateFull,
    DeallocateNominal,
    CheckInvariant,
    all_rules,
)


# ──────────────────────────────────────────────────────
# Deterministic scenario tests
# ──────────────────────────────────────────────────────

class TestDeterministicScenarios:
    """Hand-written scenarios with fixed rule sequences."""

    def test_allocate_all_then_fail(self):
        """Allocate every buffer, then verify allocation fails."""
        state = AllocatorState.create(capacity=5)
        scenario = RuleSequenceScenario("alloc-to-full", [
            AllocateNominal(),
            AllocateNominal(),
            AllocateNominal(),
            AllocateNominal(),
            AllocateNominal(),
            AllocateFull(),
        ])
        scenario.run(state)
        assert state.allocator.num_free == 0

    def test_allocate_deallocate_cycle(self):
        """Allocate then deallocate — state should be restored."""
        state = AllocatorState.create(capacity=3)
        scenario = RuleSequenceScenario("alloc-dealloc-cycle", [
            AllocateNominal(),
            AllocateNominal(),
            DeallocateNominal(),
            DeallocateNominal(),
            CheckInvariant(),
        ])
        scenario.run(state)
        assert state.allocator.num_free == 3

    def test_setup_then_stress_then_check(self, show_rules):
        """Composed scenario: deterministic setup → random stress → final check."""
        state = AllocatorState.create(capacity=6)

        setup = RuleSequenceScenario("setup", [
            AllocateNominal(),
            AllocateNominal(),
            AllocateNominal(),
        ])
        stress = RandomScenario("stress", all_rules(), num_steps=200)
        check = RuleSequenceScenario("final-check", [CheckInvariant()])

        if show_rules:
            stress.set_show_rules(True)

        combined = SequenceScenario("full-pipeline", [setup, stress, check])
        combined.run(state)


# ──────────────────────────────────────────────────────
# Random scenario tests (the real power of STest)
# ──────────────────────────────────────────────────────

class TestRandomScenarios:
    """Auto-generated scenarios — high coverage with minimal code."""

    @pytest.mark.scenario(steps=1000)
    def test_random_stress(self, show_rules):
        """1000 random rule applications — exercises all state transitions."""
        state = AllocatorState.create(capacity=10)
        scenario = RandomScenario("random-stress", all_rules(), num_steps=1000)
        if show_rules:
            scenario.set_show_rules(True)
        scenario.run(state)

        # Final invariant
        total = state.allocator.num_allocated + state.allocator.num_free
        assert total == 10

    @pytest.mark.scenario(steps=5000)
    def test_long_random_stress(self):
        """Extended random stress — good for nightly CI."""
        state = AllocatorState.create(capacity=20)
        scenario = RandomScenario("long-stress", all_rules(), num_steps=5000)
        scenario.run(state)
        total = state.allocator.num_allocated + state.allocator.num_free
        assert total == 20

    def test_randomly_bounded(self):
        """Random steps with random bound — varies coverage each run."""
        state = AllocatorState.create(capacity=8)
        scenario = RandomlyBoundedScenario("fuzzy", all_rules(), low=500, high=2000)
        scenario.run(state)
        total = state.allocator.num_allocated + state.allocator.num_free
        assert total == 8


# ──────────────────────────────────────────────────────
# Parameterized scenario tests
# ──────────────────────────────────────────────────────

class TestParameterizedScenarios:
    """Same scenarios across different system configurations."""

    @pytest.mark.parametrize("capacity", [1, 5, 10, 50, 100])
    def test_random_with_varying_capacity(self, capacity):
        """Verify correctness across different pool sizes."""
        state = AllocatorState.create(capacity=capacity)
        scenario = RandomScenario(
            f"stress-cap-{capacity}", all_rules(), num_steps=500,
        )
        scenario.run(state)
        total = state.allocator.num_allocated + state.allocator.num_free
        assert total == capacity

    @pytest.mark.parametrize("steps", [10, 100, 1000])
    def test_bounded_scenarios(self, steps):
        """Verify correctness across different step counts."""
        state = AllocatorState.create(capacity=10)
        scenario = BoundedScenario(f"bounded-{steps}", all_rules(), bound=steps)
        scenario.run(state)
        total = state.allocator.num_allocated + state.allocator.num_free
        assert total == 10
